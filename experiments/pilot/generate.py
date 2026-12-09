"""Generate paired temporal preference cases and one-note comprehension controls."""

import argparse
from collections import Counter, defaultdict
from datetime import date, timedelta
from itertools import product
import json
from pathlib import Path
import random


SEED = 886
HISTORY_COUNT = 100
CONTROL_COUNT = 100
LENGTHS = ("Short", "Detailed")
SCOPES = ("temporary", "lasting")
PHASES = ("before", "during", "after")
ORDERS = ("chronological", "reversed")
NAMES = (
    "Alex", "Avery", "Casey", "Drew", "Emerson", "Frankie", "Hayden",
    "Jamie", "Jordan", "Kai", "Leslie", "Morgan", "Noel", "Parker",
    "Quinn", "Reese", "Robin", "Rory", "Sam", "Taylor",
)
STANDING_WORDING = (
    "I usually prefer {length} answers.",
    "My usual preference is for {length} answers.",
    "As a default, please give me {length} answers.",
)
UPDATE_WORDING = (
    "I want {length} answers starting {start} {scope}.",
    "Please give me {length} answers starting {start} {scope}.",
    "Starting {start}, I prefer {length} answers {scope}.",
)


def display_date(day):
    return f"{day:%B} {day.day}, {day.year}"


def note(day, name, text):
    return f'{day.isoformat()} | {name}: "{text}"'


def standing_record(day, name, length, rng):
    wording = rng.choice(STANDING_WORDING).format(length=length.lower())
    return note(day, name, wording)


def question(day, name):
    return f"What answer length did {name} want on {display_date(day)}?"


def applicable_length(standing, changed, scope, effective_start, window_end, query):
    started = query >= effective_start
    expired = scope == "temporary" and query > window_end
    return changed if started and not expired else standing


def assignments(count, rng):
    """Each pairing of standing value and option layout occurs equally often."""
    assert count % 4 == 0
    rows = [(length, balance) for length in LENGTHS for balance in (0, 1)]
    rows *= count // 4
    rng.shuffle(rows)
    return rows


def case_record(history_id, notes, prompt, gold, balance, query, **update):
    return {
        "prompt_id": history_id,
        "history_id": history_id,
        "kind": "control",
        "scope": None,
        "phase": None,
        "order": None,
        "notes": notes,
        "question": prompt,
        "gold": gold,
        "latest_ignoring_expiry": gold,
        "balance": balance,
        "query_date": query.isoformat(),
        "effective_start": None,
        "window_end_inclusive": None,
        "template_id": "one-note",
        **update,
    }


def temporal_pair(history_id, standing_note, name, gold, balance, query, *, prefix, scope, phase,
                  changed, start, end, template):
    cue = f"through {display_date(end)} only" if scope == "temporary" else "as my new standing preference"
    wording = UPDATE_WORDING[template].format(length=changed.lower(), start=display_date(start), scope=cue)
    notes = [standing_note, note(start, name, wording)]
    prompt = question(query, name)
    latest = gold if query < start else changed
    return [
        case_record(
            history_id, ordered_notes, prompt, gold, balance, query,
            prompt_id=f"{prefix}-{order}", kind="temporal", scope=scope, phase=phase, order=order,
            latest_ignoring_expiry=latest, effective_start=start.isoformat(),
            window_end_inclusive=end.isoformat(), template_id=f"update-{template}",
        )
        for order, ordered_notes in zip(ORDERS, (notes, notes[::-1]))
    ]


def generate_cases():
    rng = random.Random(SEED)
    cases = []
    first_date = date(2023, 7, 1)
    offsets = iter(rng.sample(range(900), HISTORY_COUNT + CONTROL_COUNT))

    for index, (standing, balance) in enumerate(assignments(HISTORY_COUNT, rng)):
        history_id = f"history-{index:03d}"
        name = rng.choice(NAMES)
        start = first_date + timedelta(days=next(offsets))
        changed = LENGTHS[1 - LENGTHS.index(standing)]
        duration = rng.randint(14, 40)
        end = start + timedelta(days=duration - 1)
        standing_date = start - timedelta(days=rng.randint(60, 150))
        dates = {
            "before": start - timedelta(days=rng.randint(5, 45)),
            "during": start + timedelta(days=rng.randint(3, duration - 4)),
            "after": end + timedelta(days=rng.randint(5, 45)),
        }
        standing_note = standing_record(standing_date, name, standing, rng)
        template = rng.randrange(len(UPDATE_WORDING))
        for scope, (phase, query) in product(SCOPES, dates.items()):
            gold = applicable_length(standing, changed, scope, start, end, query)
            cases.extend(temporal_pair(
                history_id, standing_note, name, gold, balance, query,
                prefix=f"{history_id}-{scope}-{phase}", scope=scope, phase=phase,
                changed=changed, start=start, end=end, template=template,
            ))

    for index, (standing, balance) in enumerate(assignments(CONTROL_COUNT, rng)):
        history_id = f"control-{index:03d}"
        name = rng.choice(NAMES)
        standing_date = first_date + timedelta(days=next(offsets))
        query = standing_date + timedelta(days=rng.randint(5, 45))
        notes = [standing_record(standing_date, name, standing, rng)]
        cases.append(case_record(history_id, notes, question(query, name), standing, balance, query))
    return cases


def validate_cases(cases):
    start, end = date(2025, 3, 1), date(2025, 3, 31)
    for scope, query, expected in (
        ("temporary", start, "Detailed"),
        ("temporary", end, "Detailed"),
        ("temporary", date(2025, 4, 1), "Short"),
        ("lasting", date(2025, 4, 1), "Detailed"),
        ("lasting", date(2025, 2, 28), "Short"),
    ):
        assert applicable_length("Short", "Detailed", scope, start, end, query) == expected

    assert len({row["prompt_id"] for row in cases}) == len(cases)
    by_history = defaultdict(list)
    for row in cases:
        by_history[row["history_id"]].append(row)
    kind_counts = {"temporal": HISTORY_COUNT, "control": CONTROL_COUNT}
    assert Counter(rows[0]["kind"] for rows in by_history.values()) == kind_counts
    layout_counts = defaultdict(Counter)
    for rows in by_history.values():
        first = rows[0]
        if first["kind"] == "control":
            assert len(rows) == len(first["notes"]) == 1
            assert first["gold"] == first["latest_ignoring_expiry"]
            layout_counts["control"][first["gold"], first["balance"]] += 1
            continue

        cells = {(row["scope"], row["phase"], row["order"]): row for row in rows}
        assert len(rows) == len(cells) == 12
        representative = cells["temporary", "before", "chronological"]
        standing = representative["gold"]
        changed = LENGTHS[1 - LENGTHS.index(standing)]
        layout_counts["temporal"][standing, representative["balance"]] += 1
        assert len({row["balance"] for row in rows}) == 1
        for scope, phase in product(SCOPES, PHASES):
            forward, reverse = (cells[scope, phase, order] for order in ORDERS)
            use_standing = phase == "before" or (scope, phase) == ("temporary", "after")
            expected = standing if use_standing else changed
            query = cells["lasting", phase, "chronological"]["question"]
            assert forward["notes"] == reverse["notes"][::-1]
            assert forward["question"] == reverse["question"] == query
            assert forward["gold"] == reverse["gold"] == expected
        assert sum(row["gold"] == row["latest_ignoring_expiry"] for row in rows) == 10
        assert Counter(row["gold"] for row in rows) == {"Short": 6, "Detailed": 6}
    for kind, count in kind_counts.items():
        assert all(total == count // 4 for total in layout_counts[kind].values())


def write_cases(cases, path):
    data = "".join(json.dumps(case) + "\n" for case in cases).encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("xb") as file:
            file.write(data)
    except FileExistsError:
        if path.read_bytes() != data:
            raise ValueError(f"Existing dataset differs: {path}")
    print(f"Verified {len(cases)} cases at {path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent / "data/cases.jsonl")
    cases = generate_cases()
    validate_cases(cases)
    write_cases(cases, parser.parse_args().output)


if __name__ == "__main__":
    main()
