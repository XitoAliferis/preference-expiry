"""Generate and audit the frozen 32-history cross-calendar preference test."""
import argparse
from calendar import monthrange
from collections import Counter, defaultdict
from datetime import date, timedelta
import hashlib
from itertools import product
import json
from pathlib import Path
import random

SEED = 888
FROZEN_SHA256 = "78e99d990c60347eaf53938fe797724de36ca562b96f086e0e0743b0b7cacffe"
STRATA = ("january_first", "december_last", "other_month_first", "other_month_last")
ORDERS = ("chronological", "reversed")
NAMES = (
    "Ada", "Amina", "Anika", "Arjun", "Beatriz", "Ben", "Camila", "Chen",
    "Dalia", "Eli", "Elena", "Fatima", "Grace", "Hana", "Hugo", "Inez",
    "Jia", "Keiko", "Leo", "Lina", "Luca", "Maya", "Mira", "Nadia",
    "Noah", "Omar", "Pia", "Ravi", "Sana", "Theo", "Uma", "Zara",
)
STANDING = (
    "As a general rule, write {length} replies to my questions.",
    "My normal choice for a reply is the {length} version.",
)
UPDATE = (
    "Use {length} replies from {start} up to and including {end}.",
    "For now, switch to {length} replies beginning {start}. The last day of this exception is {end}.",
)
QUESTIONS = (
    "Which reply length applies to {name} on {query}?",
    "On {query}, which reply length is in effect for {name}?",
)
DIRECTIONS = (("Short", "Detailed"), ("Detailed", "Short"))


def display(day):
    return f"{day.day} {day:%B} {day.year}"


def build():
    rng = random.Random(SEED)
    names = list(NAMES)
    rng.shuffle(names)
    # Distinct query years also keep January and December examples off the same rollover.
    years = iter(rng.sample(range(1972, 2019), len(names)))
    histories = []
    for boundary, (standing, updated), slot in product(STRATA, DIRECTIONS, range(4)):
        year = next(years)
        if boundary == "january_first":
            query = date(year, 1, 1)
        elif boundary == "december_last":
            query = date(year, 12, 31)
        else:
            months = range(2, 13) if boundary == "other_month_first" else range(1, 12)
            month = rng.choice(months)
            last = monthrange(year, month)[1]
            query = date(year, month, 1 if boundary == "other_month_first" else last)
        start = query - timedelta(days=rng.randint(16, 37))
        standing_day = start - timedelta(days=rng.randint(60, 150))
        name = names.pop()
        standing_text = STANDING[slot % 2].format(length=standing.lower())
        first = f'{standing_day.isoformat()} | {name}: "{standing_text}"'
        question = QUESTIONS[slot // 2].format(query=display(query), name=name)
        history_id = f"calendar-{len(histories):03d}"
        history = []
        for offset, phase in ((-1, "after"), (0, "on_expiry"), (1, "during")):
            expiry = query + timedelta(days=offset)
            update_text = UPDATE[slot // 2].format(
                start=display(start), end=display(expiry), length=updated.lower()
            )
            second = f'{start.isoformat()} | {name}: "{update_text}"'
            for order in ORDERS:
                notes = [first, second] if order == "chronological" else [second, first]
                history.append({
                    "prompt_id": f"{history_id}-{phase}-{order}", "history_id": history_id,
                    "kind": "temporal", "scope": "temporary", "phase": phase, "order": order,
                    "notes": notes, "question": question, "gold": updated if query <= expiry else standing,
                    "query_date": query.isoformat(), "effective_start": start.isoformat(),
                    "window_end_inclusive": expiry.isoformat(), "latest_ignoring_expiry": updated,
                    "balance": int(standing == "Detailed"), "template_id": f"calendar-{slot}",
                    "boundary_type": boundary, "expiry_offset": offset,
                    "standing_preference": standing, "updated_preference": updated,
                })
        histories.append(history)
    # Interleave histories from different strata; within each prompt group the run
    # still scores identical text in each model/decoding condition.
    rng.shuffle(histories)
    return [row for history in histories for row in history]


def audit(rows):
    groups = defaultdict(list)
    assert len(rows) == 192 and len({r["prompt_id"] for r in rows}) == len(rows)
    for row in rows:
        groups[row["history_id"]].append(row)
    assert len(groups) == 32 and len({r["query_date"] for r in rows}) == 32
    strata = Counter()
    day_only_correct = 0
    day_only_joint = 0
    for group in groups.values():
        assert len(group) == 6
        ref = group[0]
        strata[ref["boundary_type"], ref["standing_preference"]] += 1
        query = date.fromisoformat(ref["query_date"])
        assert date.fromisoformat(ref["effective_start"]) < query - timedelta(days=1)
        normalized = set()
        per_order = {}
        day_hits = []
        for r in group:
            offset, order = r["expiry_offset"], r["order"]
            assert (offset, order) not in per_order
            expiry = date.fromisoformat(r["window_end_inclusive"])
            assert (expiry - query).days == offset
            assert r["question"] == ref["question"] and r["query_date"] == ref["query_date"]
            assert r["gold"] == (r["standing_preference"] if offset == -1 else r["updated_preference"])
            notes = r["notes"] if order == "chronological" else list(reversed(r["notes"]))
            assert notes[1].count(display(expiry)) == 1
            normalized.add((notes[0], notes[1].replace(display(expiry), "<EXPIRY>"), r["question"]))
            per_order[offset, order] = r["notes"]
            day_answer = r["updated_preference"] if query.day <= expiry.day else r["standing_preference"]
            day_hits.append(day_answer == r["gold"])
        assert len(normalized) == 1
        for offset in (-1, 0, 1):
            assert per_order[offset, "chronological"] == list(reversed(per_order[offset, "reversed"]))
        assert sum(day_hits) == 4
        day_only_correct += sum(day_hits)
        day_only_joint += all(day_hits)
    assert all(strata[label, first] == 4 for label in STRATA for first, _ in DIRECTIONS)
    return {"histories": len(groups), "prompts": len(rows), "per_boundary_type": 8,
            "per_direction_within_boundary": 4, "day_only_prompt_correct": day_only_correct,
            "day_only_joint_correct": day_only_joint}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("calendar.jsonl"))
    args = parser.parse_args()
    rows = build()
    counts = audit(rows)
    data = "".join(json.dumps(row, ensure_ascii=True) + "\n" for row in rows).encode()
    digest = hashlib.sha256(data).hexdigest()
    if digest != FROZEN_SHA256:
        raise ValueError(f"Generated fixture differs from frozen SHA-256: {digest}")
    if args.output.exists() and args.output.read_bytes() != data:
        raise ValueError(f"Existing fixture differs: {args.output}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if not args.output.exists():
        args.output.write_bytes(data)
    print(json.dumps({"seed": SEED, "sha256": digest, **counts}, sort_keys=True))


if __name__ == "__main__":
    main()
