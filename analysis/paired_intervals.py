#!/usr/bin/env python3
"""Recompute seed-mean main contrasts from the verified CS 886 release."""

import argparse
from collections import Counter, defaultdict
import json
import random
import tarfile


MODELS = ("4b", "8b")
SEEDS = ("886", "1886", "2886")
ENDPOINTS = ("full", "Q2", "flanks")
DRAWS = 20000
BOOTSTRAP_SEED = 886


def read_main(path):
    cases = {}
    histories = {}
    predictions = defaultdict(dict)
    with tarfile.open(path, "r|gz") as archive:
        for member in archive:
            if member.name == "fixtures/main.jsonl":
                for line in archive.extractfile(member):
                    row = json.loads(line)
                    cases[row["prompt_id"]] = row["history_id"], row["query_variant"]
                    histories[row["history_id"]] = row["boundary_type"], row["pair_id"], row["arm"]
            parts = member.name.split("/")
            if len(parts) != 7 or parts[:2] != ["outputs", "main"] or parts[-1] != "predictions.jsonl":
                continue
            _, _, model, mode, seed, _, _ = parts
            if model not in MODELS or mode != "on" or seed not in SEEDS:
                continue
            condition = predictions[model, seed]
            for line in archive.extractfile(member):
                row = json.loads(line)
                prompt = row["prompt_id"]
                if prompt in condition or type(row["correct"]) is not bool:
                    raise ValueError(f"Duplicate prediction or nonbinary grade for {prompt}")
                condition[prompt] = row["correct"]
    if len(cases) != 9216 or len(histories) != 768 or len(predictions) != 6:
        raise ValueError("Unexpected main fixture or condition count")

    outcomes = {}
    for (model, seed), condition in predictions.items():
        if condition.keys() != cases.keys():
            raise ValueError(f"Incomplete predictions for {model}, seed {seed}")
        joint = {endpoint: dict.fromkeys(histories, True) for endpoint in ENDPOINTS}
        for prompt, correct in condition.items():
            history, query = cases[prompt]
            for endpoint in ("full", "Q2" if query == "q2" else "flanks"):
                joint[endpoint][history] &= correct
        outcomes[model, seed] = joint

    pairs = defaultdict(dict)
    for history, (stratum, pair, arm) in histories.items():
        pairs[stratum].setdefault(pair, {})[arm] = history
    sizes = sorted(len(group) for group in pairs.values())
    if sizes != [96] * 4 or any(set(arms) != {"within", "calendar"}
                                 for group in pairs.values() for arms in group.values()):
        raise ValueError("Unexpected matched arm or stratum count")
    return outcomes, pairs


def compare(outcomes, pairs, endpoint, left, right):
    left_total = right_total = 0
    score_bins = []
    if len(left) != len(right):
        raise ValueError("Contrast arms have different weights")
    for group in pairs.values():
        differences = Counter()
        for pair in group.values():
            a, b = (sum(outcomes[model, seed][endpoint][pair[arm]]
                        for model, arm in selection for seed in SEEDS) for selection in (left, right))
            differences[b - a] += 1
            left_total += a
            right_total += b
        scores = tuple(sorted(differences))
        score_bins.append((scores, tuple(differences[score] for score in scores), len(group)))
    denominator = len(left) * len(SEEDS) * sum(size for _, _, size in score_bins)
    rng = random.Random(BOOTSTRAP_SEED)
    draws = sorted(sum(sum(rng.choices(scores, weights, k=size)) for scores, weights, size in score_bins)
                   for _ in range(DRAWS))
    low, high = (100 * draws[int(DRAWS * q) - 1] / denominator for q in (0.025, 0.975))
    means = tuple(100 * points / denominator for points in (left_total, right_total, right_total - left_total))
    return (*means, low, high)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", help="Path to verified-study.tar.gz")
    args = parser.parse_args()
    outcomes, pairs = read_main(args.archive)
    comparisons = [
        (f"{model.upper()} calendar minus ordinary", ((model, "within"),), ((model, "calendar"),))
        for model in MODELS
    ]
    comparisons.append(("8B minus 4B, both placements", tuple(("4b", a) for a in ("within", "calendar")),
                        tuple(("8b", a) for a in ("within", "calendar"))))
    print(f"Thinking enabled, 384 matched pairs, four strata of 96, seeds {', '.join(SEEDS)}.")
    print(f"{DRAWS:,} stratified matched-pair percentile bootstrap draws, RNG seed {BOOTSTRAP_SEED}.")
    print("Comparison\tEndpoint\tLeft %\tRight %\tDifference pp\t95% interval pp")
    for label, left, right in comparisons:
        for endpoint in ENDPOINTS:
            a, b, gap, low, high = compare(outcomes, pairs, endpoint, left, right)
            print(f"{label}\t{endpoint}\t{a:.2f}\t{b:.2f}\t{gap:+.2f}\t[{low:+.2f}, {high:+.2f}]")


if __name__ == "__main__":
    main()
