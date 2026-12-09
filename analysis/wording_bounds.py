"""Bound the paired 4/4 cutoff difference when truncated or all invalid answers could be correct."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path

from .independent_stats import FAMILIES, HISTORIES, MODELS, OBSERVATIONS, SEEDS, emit, raw_outcomes, read_fixture, require


def cutoff_bounds(study):
    prompts = read_fixture(study)
    results = []
    for model in MODELS:
        by_history = defaultdict(Counter)
        for seed in SEEDS:
            for prompt, prediction, truncated in raw_outcomes(study, model, seed, prompts):
                if prompt.day_offset != 0:
                    continue
                if prediction == prompt.gold:
                    outcome = "correct"
                elif prediction is not None:
                    outcome = "wrong_label"
                elif truncated:
                    outcome = "truncated"
                else:
                    outcome = "other_invalid"
                by_history[seed, prompt.history, prompt.family][outcome] += 1
        require(len(by_history) == len(SEEDS) * HISTORIES * len(FAMILIES), "Incomplete cutoff histories")
        passes = defaultdict(Counter)
        for (_, _, family), counts in by_history.items():
            require(sum(counts.values()) == 4, "Expected both meanings and both note orders")
            passes[family]["observed"] += counts["correct"] == 4
            passes[family]["truncated only"] += counts["correct"] + counts["truncated"] == 4
            passes[family]["all invalid"] += counts["wrong_label"] == 0
        attached, sentence = (passes[family] for family in FAMILIES)
        for scenario in ("truncated only", "all invalid"):
            # The lower bound credits eligible sentence errors and leaves attached observed.
            # The upper bound reverses this assignment. These bounds concern the saved outputs.
            lower = attached["observed"] - sentence[scenario]
            upper = attached[scenario] - sentence["observed"]
            results.append(dict(
                model=model, possible_credit=scenario, history_seed_evaluations=OBSERVATIONS,
                attached_observed=attached["observed"], attached_ceiling=attached[scenario],
                sentence_observed=sentence["observed"], sentence_ceiling=sentence[scenario],
                difference_min_pp=100 * lower / OBSERVATIONS, difference_max_pp=100 * upper / OBSERVATIONS,
            ))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path, help="extracted wording study containing fixtures/ and outputs/")
    parser.add_argument("--write", type=Path, help="also save the JSON proof to this file")
    args = parser.parse_args()
    emit(cutoff_bounds(args.study), args.write)


if __name__ == "__main__":
    main()
