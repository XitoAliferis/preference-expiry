"""Score the frozen calendar-boundary test across checkpoints, modes and decoding seeds."""
import argparse
from collections import Counter, defaultdict
from datetime import date
import hashlib
from itertools import product
import json
from math import sqrt
from pathlib import Path
from statistics import median, NormalDist

from .generate import FROZEN_SHA256, audit
from .run import verify_cell


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_rows(path):
    rows = {}
    for line in path.read_text().splitlines():
        row = json.loads(line)
        key = row["prompt_id"]
        if key in rows:
            raise ValueError(f"{path}: repeated prompt {key}")
        rows[key] = row
    return rows


def wilson95(k, n):
    z = NormalDist().inv_cdf(0.975)
    center = k + z*z / 2
    radius = z * sqrt(k * (n - k) / n + z*z / 4)
    denom = n + z*z
    return [max(0.0, (center - radius) / denom), min(1.0, (center + radius) / denom)]


def score(cases, correct):
    """The unit of joint success is a history, including all six prompts."""
    if cases.keys() != correct.keys():
        raise ValueError("Prompt IDs differ from the fixture.")
    by_history = defaultdict(list)
    phase_errors = Counter()
    for key, row in cases.items():
        outcome = correct[key]
        by_history[row["history_id"]].append((row["expiry_offset"], outcome))
        phase_errors[row["phase"]] += int(not outcome)

    passed = {history for history, prompts in by_history.items()
              if all(hit for _, hit in prompts)}
    # These secondary endpoints distinguish a mistake on the last valid day
    # from failing the two surrounding dates in either presentation order.
    flank_pass = sum(all(hit for offset, hit in prompts if offset != 0)
                     for prompts in by_history.values())
    tie_pass = sum(all(hit for offset, hit in prompts if offset == 0)
                   for prompts in by_history.values())
    result = {
        "prompt_correct": sum(correct.values()), "prompts": len(cases),
        "phase_errors": dict(phase_errors),
        "all_six": len(passed), "histories": len(by_history),
        "all_four_flanks": flank_pass, "both_on_expiry": tie_pass,
        "wilson95_all_six": wilson95(len(passed), len(by_history)),
    }
    return result, passed


def baselines(cases):
    inclusive, day_only, exclusive, adjacent_days = {}, {}, {}, {}
    for key, row in cases.items():
        q = date.fromisoformat(row["query_date"])
        end = date.fromisoformat(row["window_end_inclusive"])
        # This exploratory rule uses only the two day numbers and the test's
        # design constraint that expiry is at most one day from the query.
        wrap_to_first = end.day == 1 and q.day >= 28
        adjacent_active = end.day in (q.day, q.day + 1) or wrap_to_first
        for buffer, active in ((inclusive, q <= end), (day_only, q.day <= end.day),
                               (exclusive, q < end), (adjacent_days, adjacent_active)):
            word = row["updated_preference"] if active else row["standing_preference"]
            buffer[key] = word == row["gold"]
    results = {name: score(cases, answers)[0] for name, answers in
               (("inclusive_date", inclusive), ("day_number_only", day_only),
                ("exclusive_date", exclusive), ("adjacent_day_numbers", adjacent_days))}
    adjacent = results["adjacent_day_numbers"]
    if (adjacent["prompt_correct"], adjacent["all_six"]) != (192, 32):
        raise ValueError("The adjacent-day rule should pass all 192 prompts in all 32 frozen histories.")
    return results


def score_run(manifest_path, meta, cases, fixture_hash):
    if meta["fixture_sha256"] != fixture_hash:
        raise ValueError(f"Fixture hash differs: {manifest_path}")
    predictions_path = manifest_path.parent / meta["predictions_file"]
    if sha256(predictions_path) != meta["predictions_sha256"]:
        raise ValueError(f"Prediction hash differs: {predictions_path}")
    predictions = read_rows(predictions_path)
    if predictions.keys() != cases.keys() or meta["count"] != len(predictions):
        raise ValueError(f"Incomplete or mismatched run: {manifest_path}")
    correct = {}
    for key, row in predictions.items():
        if row["status"] == "valid" and row["prediction"] not in {"Short", "Detailed"}:
            raise ValueError(f"Invalid preference marked valid: {key}")
        correct[key] = row["status"] == "valid" and row["prediction"] == cases[key]["gold"]
        if correct[key] != row["correct"]:
            raise ValueError(f"Recorded correctness disagrees for {key} in {manifest_path}")
    result, passed = score(cases, correct)
    generous = {key: correct[key] or row["status"] != "valid" for key, row in predictions.items()}
    result["all_six_if_invalid_credited"] = score(cases, generous)[0]["all_six"]
    result.update(status_counts=dict(Counter(r["status"] for r in predictions.values())),
                  reached_token_limit=sum(bool(r["limit"]) for r in predictions.values()),
                  median_generated_tokens=median(r["generated_tokens"] for r in predictions.values()),
                  model_id=meta["model_id"], model_revision=meta["model_revision"])
    return result, passed


def analyze_runs(runs_dir, checkpoints, seeds, cases, digest, fixture, expected_gpu):
    modes = ("off", "on")
    expected = set(product(checkpoints, modes, seeds))
    by_condition = {}
    for path in sorted(runs_dir.rglob("manifest.json")):
        meta = json.loads(path.read_text())
        if "checkpoint" not in meta or "mode" not in meta:
            continue
        key = (meta["checkpoint"], meta["mode"], int(meta["seed"]))
        if key not in expected:
            continue
        if key in by_condition:
            raise ValueError(f"Duplicate condition {key}: {path}")
        if meta.get("gpu") != expected_gpu:
            raise ValueError(f"Expected {expected_gpu} at {path}, found {meta.get('gpu')}")
        verify_cell(fixture, key[0], key[1], key[2], path.parent)
        by_condition[key] = score_run(path, meta, cases, digest)
    missing = sorted(expected - by_condition.keys())
    if missing:
        raise ValueError(f"Missing requested conditions: {missing}")

    n = len({case["history_id"] for case in cases.values()})
    per_seed = []
    across_seeds = []
    paired_modes = []
    for checkpoint in checkpoints:
        paired = {}
        for mode in modes:
            results = []
            for seed in seeds:
                result, passed = by_condition[checkpoint, mode, seed]
                per_seed.append(dict(checkpoint=checkpoint, mode=mode, seed=seed, **result))
                results.append(passed)
            repeated_pass = set.intersection(*results)
            paired[mode] = repeated_pass
            across_seeds.append(dict(checkpoint=checkpoint, mode=mode, seeds=seeds,
                                     all_six_on_every_seed=len(repeated_pass), histories=n,
                                     wilson95_across_histories=wilson95(len(repeated_pass), n)))
        off, on = paired["off"], paired["on"]
        paired_modes.append(dict(checkpoint=checkpoint, seeds=seeds,
                                 on_only=len(on - off), off_only=len(off - on),
                                 both=len(off & on), neither=n - len(off | on)))
    return dict(per_seed=per_seed, across_seeds=across_seeds,
                paired_modes_across_seeds=paired_modes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture", type=Path)
    parser.add_argument("runs", type=Path, nargs="?")
    parser.add_argument("--seeds", type=int, nargs="+")
    parser.add_argument("--checkpoints", nargs="+", default=["1.7b", "4b"])
    parser.add_argument("--expected-gpu", default="NVIDIA RTX 6000 Ada Generation",
                        help="GPU model required for every reported condition")
    parser.add_argument("--baselines-only", action="store_true")
    parser.add_argument("--json", type=Path, help="Optional machine-readable output file")
    args = parser.parse_args()
    digest = sha256(args.fixture)
    if digest != FROZEN_SHA256:
        parser.error("Fixture differs from the frozen generator hash.")
    cases = read_rows(args.fixture)
    report = dict(fixture_sha256=digest, design=audit(cases.values()),
                  baselines=baselines(cases))
    if not args.baselines_only:
        if args.runs is None or not args.seeds:
            parser.error("Supply the runs directory and the complete planned --seeds list.")
        if len(set(args.seeds)) != len(args.seeds) or len(set(args.checkpoints)) != len(args.checkpoints):
            parser.error("Repeated seed or checkpoint in the requested design.")
        report.update(analyze_runs(args.runs, args.checkpoints, args.seeds, cases, digest,
                                   args.fixture, args.expected_gpu))

    for name, result in report["baselines"].items():
        print(name, "prompts", result["prompt_correct"], "/", result["prompts"],
              "histories", result["all_six"], "/", result["histories"])
    for row in report.get("per_seed", []):
        print(row["checkpoint"], row["mode"], row["seed"], "all-six", row["all_six"], "/", row["histories"],
              "prompt correct", row["prompt_correct"], "/", row["prompts"], "phase errors", row["phase_errors"])
    for row in report.get("across_seeds", []):
        lo, hi = row["wilson95_across_histories"]
        print(row["checkpoint"], row["mode"], "all six on every seed", row["all_six_on_every_seed"],
              "/", row["histories"], f"(95% Wilson {100*lo:.1f}–{100*hi:.1f}%)")
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
