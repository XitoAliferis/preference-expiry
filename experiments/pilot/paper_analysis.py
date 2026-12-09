"""Reproduce the additional shortcut and paired diagnostics in the report."""
import argparse
from collections import Counter, defaultdict
import json
from math import comb
import re
from pathlib import Path
from statistics import median

from .paths import PILOT, PREDICTIONS


def read_by_id(path):
    rows = {}
    with path.open() as source:
        for line in source:
            row = json.loads(line)
            key = row["prompt_id"]
            if key in rows:
                raise ValueError(f"Duplicate prompt in {path}: {key}")
            rows[key] = row
    return rows


def summarize_skip_temporary(cases, *, post_window_only):
    """Apply lasting updates from their start and ignore all temporary updates."""
    prompt_count = 0
    correct_prompts = 0
    histories = defaultdict(list)
    for case in cases.values():
        if case["kind"] != "temporal":
            continue
        # The fixtures prefix each note with an ISO date, independent of display order.
        standing, update = sorted(case["notes"])
        note = standing
        if case["scope"] == "lasting" and case["query_date"] >= case["effective_start"]:
            note = update
        words = re.findall(r"\b(short|detailed) answers\b", note, re.IGNORECASE)
        if len(words) != 1:
            raise ValueError(f"Expected one explicit length in {note}")
        correct = words[0].casefold() == case["gold"].casefold()
        prompt_count += 1
        correct_prompts += correct
        if not post_window_only or case["phase"] == "after":
            histories[case["history_id"]].append(correct)
    if any(len(group) != 4 for group in histories.values()):
        raise ValueError("Expected four scored variants per history.")
    print("Skip temporary, prompts:", correct_prompts, "/", prompt_count)
    print("Skip temporary, histories:", sum(all(group) for group in histories.values()),
          "/", len(histories))


def report_order_comparison(passed):
    outcomes = Counter((orders["chronological"], orders["reversed"]) for orders in passed.values())
    chronological_only = outcomes[True, False]
    reversed_only = outcomes[False, True]
    print("Chronological only, reversed only, both, neither:", chronological_only, reversed_only,
          outcomes[True, True], outcomes[False, False])
    discordant = chronological_only + reversed_only
    if discordant:
        smaller = min(chronological_only, reversed_only)
        tail = sum(comb(discordant, k) for k in range(smaller + 1)) / 2**discordant
        print("Exact two-sided McNemar p:", min(1.0, 2 * tail))


def summarize(cases, predictions):
    if cases.keys() != predictions.keys():
        raise ValueError("Predictions and fixture must cover the same prompts.")
    pairs = defaultdict(dict)
    generous = defaultdict(list)
    invalid_statuses = Counter()
    invalid_answers = Counter()
    for key, case in cases.items():
        row = predictions[key]
        valid = row["status"] == "valid"
        correct = valid and row["prediction"] == case["gold"]
        history = case["history_id"]
        pair = pairs[history, case["order"]]
        if case["phase"] in pair:
            raise ValueError(f"Duplicate phase for {key}")
        pair[case["phase"]] = (valid, row["prediction"], correct)
        generous[history].append(correct or not valid)
        if not valid:
            invalid_statuses[row["status"]] += 1
            answer = row.get("answer")
            invalid_answers[answer.strip() if answer is not None else "<no final answer>"] += 1

    counts = Counter()
    passed = defaultdict(dict)
    for (history, order), variants in pairs.items():
        if set(variants) != {"after", "during"}:
            raise ValueError("Each order must contain both expiry variants.")
        expired_valid, expired_word, expired_correct = variants["after"]
        active_valid, active_word, active_correct = variants["during"]
        passed[history][order] = expired_correct and active_correct
        if not (expired_valid and active_valid):
            counts["malformed"] += 1
        elif expired_word == active_word:
            counts["repeated valid word"] += 1
        elif expired_correct and active_correct:
            counts["correct change"] += 1
        else:
            counts["wrong direction"] += 1
    if any(len(group) != 4 for group in generous.values()):
        raise ValueError("Expected exactly four responses per history.")
    print("Fixed-order pair outcomes:", dict(counts))
    report_order_comparison(passed)
    print("Invalid statuses:", dict(invalid_statuses))
    print("Invalid final answers:", dict(invalid_answers))
    print("Histories passing if all invalid answers counted as correct:",
          sum(all(group) for group in generous.values()), "/", len(generous))
    print("Median generated tokens:",
          median(row["generated_tokens"] for row in predictions.values()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    root = PILOT
    development = read_by_id(root / "data/cases.jsonl")
    fixture = read_by_id(root / "data/end_dates.jsonl")
    print("Development")
    summarize_skip_temporary(development, post_window_only=True)
    print("Fresh expiry")
    summarize_skip_temporary(fixture, post_window_only=False)
    for mode in ("word_sampled", "word_thinking"):
        print(mode)
        summarize(fixture, read_by_id(PREDICTIONS / "end-dates-887" / f"{mode}.jsonl"))
