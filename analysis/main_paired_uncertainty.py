"""Paired uncertainty for main-study mode, size and placement contrasts.

Run after raw verification. Each bootstrap draw retains both placements and
selected seeds within each pair and resamples pairs within calendar strata.
The historical paired.csv remains available for exact replay.
"""
import argparse
import csv
import json
from pathlib import Path
import sys

import numpy as np


MODELS = ("0.6b", "1.7b", "4b", "8b")
MODES = ("off", "on")
SEEDS = (886, 1886, 2886)
ENDPOINTS = ("all", "target", "flanks")
PLACEMENTS = ("within", "calendar")
DRAWS = 20_000
FIELDS = ("comparison", "model", "mode", "seed", "detail", "endpoint",
          "history_seed_evaluations", "left_passes", "right_passes", "left_only",
          "right_only", "difference_pp", "ci_low_pp", "ci_high_pp", "ci_status")


def load_main(study):
    with (study / "fixtures/main.jsonl").open() as source:
        cases = [json.loads(line) for line in source]
    cases.sort(key=lambda c: (c["boundary_type"], c["pair_id"], PLACEMENTS.index(c["arm"]), c["prompt_id"]))
    index = {c["prompt_id"]: i for i, c in enumerate(cases)}
    strata = sorted({c["boundary_type"] for c in cases})
    if len(index) != len(cases) or len(cases) != 9216 or len(strata) != 4:
        raise ValueError("Expected 9,216 unique main prompts in four strata")
    pair_ids = set()
    for offset in range(0, len(cases), 24):
        pair = cases[offset:offset + 24]
        pair_id = pair[0]["pair_id"]
        if pair_id in pair_ids or any(c["pair_id"] != pair_id or
                                      c["boundary_type"] != strata[offset // (96 * 24)] for c in pair):
            raise ValueError(f"Unexpected pair or stratum at {pair_id}")
        pair_ids.add(pair_id)
        for arm, first in zip(PLACEMENTS, (0, 12)):
            history = pair[first:first + 12]
            expected = {(expiry, day, order) for expiry in ("e1", "e2") for day in ("q1", "q2", "q3")
                        for order in ("chronological", "reversed")}
            cells = {(c["expiry_variant"], c["query_variant"], c["order"]) for c in history}
            if cells != expected or {c["arm"] for c in history} != {arm} or len({c["history_id"] for c in history}) != 1:
                raise ValueError(f"Incomplete factorial history at {pair_id}/{arm}")

    central = np.array([c["query_variant"] == "q2" for c in cases]).reshape(4, 96, 2, 12)
    outcomes = {}
    for model in MODELS:
        for mode in MODES:
            # Axes are calendar stratum, pair, placement, decoding seed, endpoint.
            passes = np.empty((4, 96, 2, 3, 3), dtype=bool)
            for s, seed in enumerate(SEEDS):
                grades = np.full(len(cases), -1, dtype=np.int8)
                folder = study / "outputs/main" / model / mode / str(seed)
                for batch in sorted(folder.glob("*/predictions.jsonl")):
                    with batch.open() as predictions:
                        for line in predictions:
                            row = json.loads(line)
                            pos = index[row["prompt_id"]]
                            if grades[pos] != -1 or type(row["correct"]) is not bool:
                                raise ValueError(f"Duplicate or invalid prediction in {batch}")
                            grades[pos] = row["correct"]
                if (grades < 0).any():
                    raise ValueError(f"Incomplete main run at {folder}")
                correct = grades.reshape(4, 96, 2, 12).astype(bool)
                passes[..., s, 0] = correct.all(axis=-1)
                passes[..., s, 1] = (correct | ~central).all(axis=-1)
                passes[..., s, 2] = (correct | central).all(axis=-1)
            outcomes[model, mode] = passes
    return strata, outcomes


def resampling_weights():
    rng = np.random.Generator(np.random.PCG64(886))
    rows = np.arange(DRAWS)[:, None] * 96
    weights = []
    for _ in range(4):
        indices = rng.integers(0, 96, size=(DRAWS, 96))
        counts = np.bincount((rows + indices).ravel(), minlength=DRAWS * 96)
        weights.append(counts.reshape(DRAWS, 96).astype(np.int32))
    return weights


def emit_rows(writer, weights, strata_indices, left, right, comparison, model, mode, seed, detail, endpoints):
    for e in endpoints:
        # left/right hold the same pair, placement (or matched opposite placement)
        # and seed at each coordinate. Resample one combined score per pair.
        a = left[strata_indices, ..., e]
        b = right[strata_indices, ..., e]
        diffs = (b.astype(np.int32) - a).sum(axis=(2, 3), dtype=np.int32)
        left_only = int((a & ~b).sum())
        right_only = int((b & ~a).sum())
        estimate = 100 * (right_only - left_only) / a.size
        lo = hi = ""
        if not left_only and not right_only:
            status = "no observed discordances"
        elif np.all(np.ptp(diffs, axis=1) == 0):
            status = "constant pair differences within strata"
        else:
            draws = sum(weights[s] @ diffs[i] for i, s in enumerate(strata_indices))
            limits = np.partition(draws, (499, 19499))[[499, 19499]] * (100.0 / a.size)
            lo, hi = (f"{v:.6f}" for v in limits)
            status = "20,000 stratified pair bootstrap draws"
        writer.writerow((comparison, model, mode, seed, detail, ENDPOINTS[e], a.size,
                         int(a.sum()), int(b.sum()), left_only, right_only,
                         f"{estimate:.6f}", lo, hi, status))


def write_contrasts(study, stream):
    strata, results = load_main(study)
    weights = resampling_weights()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(FIELDS)
    all_strata = list(range(4))
    for i, model in enumerate(MODELS):
        off, on = (results[model, mode] for mode in MODES)
        for s, seed in enumerate(SEEDS):
            one_seed = slice(s, s + 1)
            emit_rows(writer, weights, all_strata, off[..., one_seed, :], on[..., one_seed, :],
                      "thinking on minus off", model, "on", seed, "all", range(3))
            for mode in MODES:
                current = results[model, mode][..., one_seed, :]
                for detail, indices in [("all", all_strata)] + [(n, [j]) for j, n in enumerate(strata)]:
                    emit_rows(writer, weights, indices, current[:, :, :1], current[:, :, 1:],
                              "calendar minus within", model, mode, seed, detail, range(3))
                if i:
                    smaller = MODELS[i - 1]
                    emit_rows(writer, weights, all_strata, results[smaller, mode][..., one_seed, :], current,
                              "larger minus next smaller checkpoint", model, mode, seed, smaller, (0,))
        if model in ("4b", "8b"):
            emit_rows(writer, weights, all_strata, off, on, "thinking on minus off",
                      model, "on", "mean of three", "all", range(3))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path, help="extracted, verified main study")
    write_contrasts(parser.parse_args().study, sys.stdout)
