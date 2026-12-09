"""Summarize correct prompt counts and contrast success in the verified main suite."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
from datetime import date, timedelta


def json_rows(path):
    with path.open() as stream:
        yield from map(json.loads, stream)


def fixture_index(study):
    rows = list(json_rows(study / "fixtures/main.jsonl"))
    by_prompt = {r["prompt_id"]: (r["history_id"], r["query_variant"], r["expiry_variant"], r["order"], r["gold"]) for r in rows}
    assert len(rows) == len(by_prompt) == 9216
    return by_prompt


def evaluate_seed(folder, index):
    histories = defaultdict(dict)
    alias_errors = defaultdict(set)
    seen = set()
    for path in sorted(folder.glob("*/predictions.jsonl")):
        for row in json_rows(path):
            prompt = row["prompt_id"]
            history, query, expiry, order, gold = index[prompt]
            assert prompt not in seen and row["gold"] == gold
            assert row["correct"] == (row["prediction"] == gold and row["status"] == "valid")
            seen.add(prompt)
            variant = (query, expiry, order)
            histories[history][variant] = (row["correct"], row["status"])
            if not row["correct"]:
                answer = (row["answer"] or "").strip().casefold()
                credited_alias = row["status"] == "malformed_answer" and gold == "Detailed" and answer in {"long", "detail"}
                if not credited_alias:
                    alias_errors[history].add(variant)
    assert seen == index.keys() and len(histories) == 768
    counts = Counter()
    bins = Counter()
    for history, cells in histories.items():
        assert len(cells) == 12
        correct = sum(result for result, _ in cells.values())
        bins[correct] += 1
        counts["correct"] += correct
        by_order = {order: all(cells["q2", expiry, order][0] for expiry in ("e1", "e2"))
                    for order in ("chronological", "reversed")}
        switch = all(by_order.values())
        counts["switch"] += switch
        errors = alias_errors[history]
        counts["alias_full"] += not errors
        counts["alias_switch"] += not any(q == "q2" for q, _, _ in errors)
        counts["flanks"] += all(result for (q, _, _), (result, _) in cells.items() if q != "q2")
        counts["11_fails_switch"] += correct == 11 and not switch
        if correct == 11:
            error_type = next(status for result, status in cells.values() if not result)
            counts["only_error_" + error_type] += 1
        for order, made_switch in by_order.items():
            counts["switch_one_order"] += made_switch
            counts["switch_" + order] += made_switch
    return {"bins":[bins[n] for n in range(13)], **dict(counts)}


def shortcut_histograms(study):
    suites = {}
    for suite in ("main", "inclusion"):
        correct = defaultdict(Counter)
        for row in json_rows(study / "fixtures" / f"{suite}.jsonl"):
            query, expiry, start = (date.fromisoformat(row[k]) for k in
                                    ("query_date", "stated_expiry", "effective_start"))
            active_by_rule = {
                "fixed_30_days": query < start + timedelta(days=30),
                "always_inclusive": query <= expiry,
                "month_equality_day_comparison": (query.day <= expiry.day if query.month == expiry.month
                                                  else query.day > expiry.day),
            }
            for rule, active in active_by_rule.items():
                chosen = row["updated_preference"] if active else row["standing_preference"]
                correct[rule][row["history_id"]] += chosen == row["gold"]
        suites[suite] = {rule: dict(sorted(Counter(counts.values()).items())) for rule, counts in correct.items()}
    return suites


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path)
    args = parser.parse_args()
    index = fixture_index(args.study)
    out = {}
    for model in ("0.6b", "1.7b", "4b", "8b"):
        for mode in ("off", "on"):
            conditions = [evaluate_seed(args.study/"outputs/main"/model/mode/str(s), index) for s in (886, 1886, 2886)]
            total = 768 * len(conditions)
            bins = [sum(s["bins"][n] for s in conditions) for n in range(13)]
            def pct(count): return round(100 * count / total, 4)
            out[f"{model}-{mode}"] = {"seeds": conditions, "num_history_seed_observations": total,
                "histogram": bins,
                "prompt_pct": pct(sum(s["correct"] for s in conditions)/12),
                "switch_one_order_pct": pct(sum(s["switch_one_order"] for s in conditions)/2),
                "switch_four_pct": pct(sum(s["switch"] for s in conditions)),
                "flanks_eight_pct": pct(sum(s["flanks"] for s in conditions)),
                "ge10_pct": pct(sum(bins[10:])), "ge11_pct": pct(sum(bins[11:])), "twelve_pct": pct(bins[12])}
    print(json.dumps({"models": out, "rules": shortcut_histograms(args.study)}, indent=2))


if __name__ == "__main__":
    main()
