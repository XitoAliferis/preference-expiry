"""Build, audit and freeze the fresh paired cutoff-wording experiment."""
import argparse
from collections import Counter, defaultdict
from datetime import date, timedelta
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import random

ROOT = Path(__file__).resolve().parent
MAIN = ROOT.parent / "main"
from preference_expiry.runtime import infer
from experiments.main.generate_fixtures import (FIRST_NAMES, LAST_NAMES, FORMATS, ORDERS, PREFERENCES,
                               QUESTIONS, STANDING, calendar_query, display)

SEED = 88620261206
STRATA = ("ordinary", "non_year_month_boundary", "year_boundary")
PHRASINGS = ("attached", "sentence")
MEANINGS = ("inclusive", "exclusive")
OFFSETS = (-1, 0, 1)
DAY = timedelta(days=1)
SUFFIX = {
    ("attached", "inclusive"): ", including that date.",
    ("attached", "exclusive"): ", excluding that date.",
    ("sentence", "inclusive"): ". The exception includes that date.",
    ("sentence", "exclusive"): ". The exception excludes that date.",
}


def prior_contexts():
    used_names, used_triples = set(), set()
    for suite in ("main", "component", "inclusion", "legacy", "status"):
        with (MAIN / "fixtures" / f"{suite}.jsonl").open() as handle:
            for line in handle:
                row = json.loads(line)
                first = row["notes"][0 if row["order"] == "chronological" else 1]
                stamp, note = first.split(" | ", 1)
                used_names.add(note.split(": ", 1)[0])
                used_triples.add((row.get("standing_date", stamp), row["effective_start"],
                                  row.get("stated_expiry", row["window_end_inclusive"])))
    return used_names, used_triples


def build():
    rng = random.Random(SEED)
    used_names, prior_triples = prior_contexts()
    used_triples = set(prior_triples)
    names = [f"{a} {b}" for a, b in product(FIRST_NAMES, LAST_NAMES)
             if f"{a} {b}" not in used_names]
    rng.shuffle(names)
    assert len(names) >= 96
    cells = list(product(STRATA, range(2), range(2), FORMATS, range(4)))
    rng.shuffle(cells)
    rows = []
    for i, (stratum, bg, direction, fmt, rep) in enumerate(cells):
        name = names[i]
        history_id = f"wording-h{i:03d}"
        if stratum == "ordinary":
            boundary = "ordinary"
        elif stratum == "year_boundary":
            boundary = ("january_first", "december_last")[rep % 2]
        else:
            boundary = ("other_month_first", "other_month_last")[rep % 2]
        while True:
            cutoff = (date(rng.randint(1980, 2055), rng.randint(1, 12), rng.randint(5, 24))
                      if boundary == "ordinary" else calendar_query(rng, boundary))
            start = cutoff - rng.randint(15, 40) * DAY
            standing = start - rng.randint(55, 145) * DAY
            key = tuple(x.isoformat() for x in (standing, start, cutoff))
            if key not in used_triples:
                used_triples.add(key)
                break
        standing_pref, updated = PREFERENCES[direction], PREFERENCES[1 - direction]
        first_note = (
            f'{display(standing, fmt)} | {name}: "'
            + STANDING[bg].format(word=standing_pref.lower()) + '"'
        )
        prefix = (f'{display(start, fmt)} | {name}: "Use {updated.lower()} answers starting '
                  f'{display(start, fmt)}. The cutoff is {display(cutoff, fmt)}')
        positions = list(product(MEANINGS, OFFSETS, ORDERS))
        rng.shuffle(positions)
        first_attached = [True, False] * 6
        rng.shuffle(first_attached)
        for attached_first, (meaning, offset, order) in zip(first_attached, positions):
            q = cutoff + offset * DAY
            last = cutoff if meaning == "inclusive" else cutoff - DAY
            for phrasing in PHRASINGS if attached_first else PHRASINGS[::-1]:
                second_note = prefix + SUFFIX[phrasing, meaning] + '"'
                variant = f"q{offset + 2}"
                rows.append({
                    "suite": "wording", "history_id": history_id,
                    "prompt_id": f"{history_id}-{phrasing}-{meaning}-{variant}-{order}",
                    "kind": "temporal", "scope": "temporary",
                    "phase": ("on_expiry" if q == cutoff else "during" if q < cutoff else "after"),
                    "order": order,
                    "notes": ([first_note, second_note] if order == "chronological"
                              else [second_note, first_note]),
                    "question": QUESTIONS[bg].format(query=display(q, fmt), name=name),
                    "gold": updated if q <= last else standing_pref,
                    "balance": direction, "background": bg, "template_id": f"wording-{bg}",
                    "phrasing": phrasing, "semantics": meaning, "date_format": fmt,
                    "query_variant": variant, "query_date": q.isoformat(),
                    "effective_start": start.isoformat(), "standing_date": standing.isoformat(),
                    "stated_expiry": cutoff.isoformat(), "window_end_inclusive": last.isoformat(),
                    "expiry_offset": -offset, "standing_preference": standing_pref,
                    "updated_preference": updated, "latest_ignoring_expiry": updated,
                    "inclusion_stratum": stratum, "boundary_type": boundary,
                })
    return rows


def audit(rows):
    assert len(rows) == 2304 == len({r["prompt_id"] for r in rows})
    assert len({(tuple(r["notes"]), r["question"]) for r in rows}) == len(rows)
    histories = defaultdict(list)
    for row in rows:
        histories[row["history_id"]].append(row)
    assert len(histories) == 96
    cell_counts = Counter()
    for records in histories.values():
        example = records[0]
        cell_counts[tuple(example[k] for k in ("inclusion_stratum","background","balance","date_format"))] += 1
        cells = {(r["phrasing"],r["semantics"],r["query_variant"],r["order"]): r for r in records}
        assert set(cells) == set(product(PHRASINGS, MEANINGS, ("q1","q2","q3"), ORDERS))
        assert len(records) == 24
        assert sum(r["phrasing"] == "attached" for r in records[::2]) == 6
        days = {date.fromisoformat(r["query_date"]) for r in records}
        assert (len({(d.month, d.year) for d in days}), len({d.year for d in days})) == {
            "ordinary": (1,1), "non_year_month_boundary": (2,1), "year_boundary": (2,2)
        }[example["inclusion_stratum"]]
        for (phrasing, meaning, query, order), row in cells.items():
            other = cells[PHRASINGS[1 - PHRASINGS.index(phrasing)], meaning, query, order]
            reverse = cells[phrasing, meaning, query, ORDERS[1 - ORDERS.index(order)]]
            assert reverse["notes"] == row["notes"][::-1]
            assert row["question"] == other["question"] == reverse["question"]
            idx = 1 if order == "chronological" else 0
            assert row["notes"][1 - idx] == other["notes"][1 - idx]
            ending = SUFFIX[phrasing, meaning] + '"'
            assert row["notes"][idx].endswith(ending)
            assert row["notes"][idx][:-len(ending)] + SUFFIX[other["phrasing"], meaning] + '"' == other["notes"][idx]
            # Verify the date-based generator against the categorical gold independently.
            expected = row["updated_preference"] if query == "q1" or (query == "q2" and meaning == "inclusive") else row["standing_preference"]
            assert row["gold"] == other["gold"] == reverse["gold"] == expected
    assert len(cell_counts) == 24 and set(cell_counts.values()) == {4}
    for a, b in zip(rows[::2], rows[1::2]):
        assert all(a[key] == b[key] for key in ("history_id","query_variant","order","semantics"))
        assert a["phrasing"] != b["phrasing"]


def store(path, data, verify):
    if verify or path.exists():
        if path.read_bytes() != data:
            raise ValueError(f"{path} differs from the deterministic frozen study")
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    rows = build()
    audit(rows)
    fixture = ROOT / "fixtures/wording.jsonl"
    data = "".join(json.dumps(row, separators=(",", ":")) + "\n" for row in rows).encode()
    store(fixture, data, args.verify)
    files = {str(path.relative_to(ROOT)): sha256(path.read_bytes()).hexdigest()
             for path in (Path(__file__).resolve(), ROOT / "PROTOCOL.txt", fixture)}
    manifest = {
        "fixture_seed": SEED, "histories": 96, "prompts": len(rows), "models": ["4b", "8b"],
        "mode": "on", "cap": 1536, "batch_size": 16, "seeds": [886, 1886, 2886],
        "completions": len(rows) * 6, "files": files,
        "original_generator_sha256": sha256((MAIN / "generate_fixtures.py").read_bytes()).hexdigest(),
        "original_runner_sha256": sha256(Path(infer.__file__).read_bytes()).hexdigest(),
    }
    metadata = (json.dumps(manifest, sort_keys=True, indent=2) + "\n").encode()
    store(ROOT / "freeze.json", metadata, args.verify)
    print(metadata.decode(), end="")


if __name__ == "__main__":
    main()
