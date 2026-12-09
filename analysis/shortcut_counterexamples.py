"""Score post-hoc counterexamples on the frozen preference-expiry prompts.

Run with python3 shortcut_counterexamples.py STUDY_DIR --wording-dir WORDING_DIR. Only note and question text are
used to predict. The reference answer and history ID are used for scoring.
"""
import argparse
from collections import defaultdict
from datetime import date, datetime
from hashlib import sha256
import json
from pathlib import Path
import re


DATE = re.compile(r"\b(?:\d{4}-\d{2}-\d{2}|\d{1,2} [A-Z][a-z]+ \d{4})\b")
TEMPORARY = re.compile(r"\b(?:through|up to|cutoff)\b", re.IGNORECASE)
PREFERENCE = re.compile(r"\b(short|detailed)\b", re.IGNORECASE)


def parse_date(text):
    if "-" in text:
        return date.fromisoformat(text)
    return datetime.strptime(text, "%d %B %Y").date()


def predict(row, rule):
    """Apply a rule to the visible notes and query without access to the gold label."""
    standing, update = sorted(row["notes"], key=lambda note: bool(TEMPORARY.search(note)))
    if TEMPORARY.search(standing) or not TEMPORARY.search(update):
        raise ValueError(f"Cannot identify one temporary note in {row['prompt_id']}")
    expiry = parse_date(DATE.findall(update)[-1])
    query = parse_date(DATE.search(row["question"])[0])
    if rule == "month_equality_only":
        active = query.day <= expiry.day if query.month == expiry.month else query.day > expiry.day
    elif rule == "ignore_month":
        active = (query.year, query.day) <= (expiry.year, expiry.day)
    elif rule == "rotate_day_numbers":
        active = (query.day - 15) % 31 <= (expiry.day - 15) % 31
    elif rule == "ignore_start":
        exclusive = bool(re.search(r"\b(?:excludes|excluding)\b", update))
        active = query < expiry or (query == expiry and not exclusive)
    else:
        raise ValueError(rule)
    return PREFERENCE.search(update if active else standing)[1].title()


def score(cases, rule):
    histories = defaultdict(list)
    for row in cases:
        histories[row["history_id"]].append(predict(row, rule) == row["gold"])
    return {"histories_passed": sum(all(x) for x in histories.values()),
            "histories": len(histories), "prompts_correct": sum(map(sum, histories.values())),
            "prompts": sum(map(len, histories.values()))}


def read_fixture(root, suite):
    hashes = json.loads((root / "freeze.json").read_text())["files"]
    name = f"fixtures/{suite}.jsonl"
    raw = (root / name).read_bytes()
    if sha256(raw).hexdigest() != hashes[name]:
        raise ValueError(f"Frozen fixture changed: {root / name}")
    return [json.loads(line) for line in raw.splitlines()]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study_dir", type=Path, help="Original study directory")
    parser.add_argument("--wording-dir", type=Path, help="Include fresh wording histories in the onset check")
    args = parser.parse_args()
    results = {}
    for suite in ("main", "component", "inclusion", "status"):
        cases = read_fixture(args.study_dir, suite)
        results[f"ignore_start/{suite}"] = score(cases, "ignore_start")
        if suite == "main":
            for arm in ("within", "calendar"):
                subset = [case for case in cases if case["arm"] == arm]
                for rule in ("month_equality_only", "rotate_day_numbers"):
                    results[f"{rule}/{arm}"] = score(subset, rule)
        if suite == "component":
            for field in ("month", "year"):
                subset = [case for case in cases if case["component"] == field]
                results[f"month_equality_only/{field}"] = score(subset, "month_equality_only")
        if suite == "inclusion":
            results["month_equality_only/inclusion"] = score(cases, "month_equality_only")
    if args.wording_dir:
        results["ignore_start/wording"] = score(read_fixture(args.wording_dir, "wording"), "ignore_start")
    onset = [value for key, value in results.items() if key.startswith("ignore_start/")]
    results["ignore_start/total_prompts"] = {
        key: sum(value[key] for value in onset) for key in ("prompts_correct", "prompts")
    }
    print(json.dumps(results, indent=2))
