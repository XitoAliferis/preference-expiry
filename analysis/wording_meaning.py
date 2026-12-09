"""Exploratory cutoff-day wording effects by meaning. Pass an extracted wording study."""
import argparse
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

from experiments.wording.analyze import paired_interval
from experiments.wording.verify import FAMILIES, MEANINGS, MODELS, ORDERS, SEEDS, verify


def cutoff_observations(cases, verified, model):
    """Group both verified note orders at the cutoff by history, seed, form and meaning."""
    cells = defaultdict(dict)
    for seed in SEEDS:
        for row, answer in zip(cases, verified[model, seed], strict=True):
            if row["query_variant"] != "q2":
                continue
            orders = cells[row["history_id"], seed, row["phrasing"], row["semantics"]]
            order = row["order"]
            if order in orders:
                raise ValueError(f"Duplicate cutoff note order for {model}/{seed}/{row['history_id']}")
            orders[order] = answer
    histories = {row["history_id"] for row in cases}
    expected = len(histories) * len(SEEDS) * len(FAMILIES) * len(MEANINGS)
    expected_orders = set(ORDERS)
    if len(cells) != expected or any(orders.keys() != expected_orders for orders in cells.values()):
        raise ValueError("Incomplete cutoff meaning/order grid")
    return {key: tuple(orders.values()) for key, orders in cells.items()}


def cutoff_passes(cells, histories, meanings):
    """Count complete passes for each form and their paired difference within each history."""
    counts = Counter()
    differences = Counter()
    for history, seed in product(histories, SEEDS):
        passes = {form: all(answer.correct for meaning in meanings
                            for answer in cells[history, seed, form, meaning]) for form in FAMILIES}
        counts.update(passes)
        differences[history] += passes["attached"] - passes["sentence"]
    return counts, differences


def paired_effect(strata, differences):
    groups = defaultdict(list)
    for history, difference in differences.items():
        groups[strata[history]].append(difference)
    n = len(strata) * len(SEEDS)
    return 100 * sum(differences.values()) / n, paired_interval(groups)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path)
    args = parser.parse_args()
    study = args.study.resolve()
    cases, verified, _, _ = verify(study, prior=None)
    strata = {row["history_id"]: row["inclusion_stratum"] for row in cases}
    print("Exploratory cutoff-day success, both note orders correct.")
    print("model meaning attached/n sentence/n delta_pp CI95_low CI95_high")
    n = len(strata) * len(SEEDS)
    for model in MODELS:
        cells = cutoff_observations(cases, verified, model)
        for meaning in MEANINGS:
            counts, delta = cutoff_passes(cells, strata, (meaning,))
            estimate, (lower, upper) = paired_effect(strata, delta)
            a, b = counts["attached"], counts["sentence"]
            print(f"{model} {meaning} {a}/{n} {b}/{n} {estimate:+.2f} {lower:+.2f} {upper:+.2f}")


if __name__ == "__main__":
    main()
