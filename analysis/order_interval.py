"""Post-hoc paired order contrast for the 4B thinking-enabled main experiment."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import random

SEEDS = (886, 1886, 2886)
ORDERS = ("chronological", "reversed")


def analyze(study):
    cases = {}
    with (study / "fixtures/main.jsonl").open() as stream:
        for line in stream:
            row = json.loads(line)
            if row["query_variant"] == "q2":
                cases[row["prompt_id"]] = (row["boundary_type"], row["pair_id"], row["arm"],
                                           row["order"], row["expiry_variant"])
    if len(cases) != 3072:
        raise ValueError("Expected 3,072 unique central-query prompt IDs")
    pair_diffs = defaultdict(Counter)
    seed_results = []
    for seed in SEEDS:
        histories = defaultdict(dict)
        seen = set()
        for path in sorted((study / "outputs/main/4b/on" / str(seed)).glob("*/predictions.jsonl")):
            with path.open() as stream:
                for line in stream:
                    row = json.loads(line)
                    prompt = row["prompt_id"]
                    if prompt in cases:
                        if prompt in seen or type(row["correct"]) is not bool:
                            raise ValueError(f"Duplicate or nonbinary grade for {prompt}")
                        seen.add(prompt)
                        stratum, pair, arm, order, expiry = cases[prompt]
                        histories[stratum, pair, arm][order, expiry] = row["correct"]
        if seen != cases.keys() or len(histories) != 768:
            raise ValueError(f"Incomplete central-query predictions for seed {seed}")
        counts = Counter()
        for (stratum, pair, arm), grades in histories.items():
            if set(grades) != {(order, expiry) for order in ORDERS for expiry in ("e1", "e2")}:
                raise ValueError(f"Incomplete order/expiry comparison at {(stratum, pair, arm)}")
            passed = [grades[order, "e1"] and grades[order, "e2"] for order in ORDERS]
            counts[tuple(passed)] += 1
            pair_diffs[stratum][pair] += int(passed[0]) - int(passed[1])
        seed_results.append(counts)
    if sorted(map(len, pair_diffs.values())) != [96] * 4:
        raise ValueError("Expected 96 matched pairs in each of four calendar strata")
    total = sum(seed_results, Counter())
    n = sum(total.values())
    if n != 2304:
        raise ValueError(f"Expected 2,304 history-seed observations, found {n}")
    rng = random.Random(886)
    # Each score retains both placements, three seeds and both orders.
    bins = [Counter(pair_diffs[s].values()) for s in sorted(pair_diffs)]
    populations = [(sorted(b), [b[x] for x in sorted(b)]) for b in bins]
    draws = sorted(sum(sum(rng.choices(scores, weights, k=96)) for scores, weights in populations)
                   for _ in range(20000))
    difference = 100 * (total[True, False] - total[False, True]) / n
    print(f"4B, thinking enabled, Q2. Unit: both expiry labels correct in a given note order.")
    for seed, counts in zip(SEEDS, seed_results):
        print(f"Seed {seed}: chronological {sum(v for (a, b), v in counts.items() if a)}/768, "
              f"reversed {sum(v for (a, b), v in counts.items() if b)}/768.")
    for a, b in ((True, True), (True, False), (False, True), (False, False)):
        print(f"Chronological {a}, reversed {b}: {total[a, b]}/{n}")
    print(f"Chronological minus reversed: {difference:.2f} percentage points. "
          f"95% percentile interval [{100*draws[499]/n:.2f}, {100*draws[19499]/n:.2f}].")
    print("Bootstrap: 20,000 draws of the 384 matched pairs within the four calendar strata; RNG seed 886.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path, help="directory extracted from verified-study.tar.gz")
    analyze(parser.parse_args().study)
