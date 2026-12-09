"""Generate or score the frozen expiry month-only and year-only component probe."""
import argparse
from collections import Counter, defaultdict
from datetime import date, timedelta
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import random

from ..generate import ORDERS, STANDING_WORDING, display_date as display, note, question
from .run import verify_cell


HERE = Path(__file__).resolve().parent
FROZEN_SHA256 = "9407aa6da241f6464fbcd7086f1e1ba9a2db5953eb8bbfaaec34932f96b7c854"
NAMES = ("Anya", "Bryn", "Celia", "Diego", "Enid", "Finn", "Greta", "Hadi",
         "Iris", "Jon", "Kofi", "Luz", "Mabel", "Nico", "Oona", "Petra")
PARTS = ("month", "year")


def build():
    rng = random.Random(889)
    years = rng.sample(range(1990, 2018), 16)
    names = list(NAMES)
    rng.shuffle(names)
    groups = []
    for i, part in enumerate(PARTS):
        # Cross update direction, query's position and template within each edit type.
        for j, (standing, late_query, wording) in enumerate(product(("Short", "Detailed"), (False, True), (0, 1))):
            name, year = names[8*i + j], years[8*i + j]
            updated = "Detailed" if standing == "Short" else "Short"
            month = rng.randrange(1, 12)
            day = rng.randrange(7, 22)
            early = date(year, month, day)
            late = date(year, month + 1, day) if part == "month" else date(year + 1, month, day)
            q = (late - timedelta(days=rng.randint(1, 4)) if late_query
                 else early + timedelta(days=rng.randint(1, 4)))
            start = early - timedelta(days=rng.randint(14, 34))
            first_date = start - timedelta(days=rng.randint(70, 120))
            first = note(first_date, name, STANDING_WORDING[wording].format(length=standing.lower()))
            request = "Please give me" if wording == 0 else "I want"
            prompt = question(q, name)
            hid = f"component-{part}-{j:02d}"
            group = []
            for phase, end in (("expired", early), ("active", late)):
                change = f"{request} {updated.lower()} answers starting {display(start)} through {display(end)} only."
                second = note(start, name, change)
                for order in ORDERS:
                    notes = [first, second] if order == "chronological" else [second, first]
                    group.append(dict(prompt_id=f"{hid}-{phase}-{order}", history_id=hid, note_component=part,
                                      phase=phase, order=order, notes=notes, scope="temporary", kind="temporal",
                                      question=prompt,
                                      standing_preference=standing, updated_preference=updated,
                                      query_date=q.isoformat(), effective_start=start.isoformat(),
                                      window_end_inclusive=end.isoformat(), balance=int(standing=="Detailed"),
                                      gold=updated if start <= q <= end else standing))
            groups.append(group)
    rng.shuffle(groups)
    return [r for g in groups for r in g]


def audit(rows):
    if len(rows) != 64 or len({r["prompt_id"] for r in rows}) != 64:
        raise ValueError("Expected 64 distinct prompts.")
    histories = defaultdict(dict)
    for r in rows:
        histories[r["history_id"]][r["phase"], r["order"]] = r
    balanced = Counter()
    for variants in histories.values():
        if set(variants) != set(product(("expired", "active"), ORDERS)):
            raise ValueError("Incomplete four-variant history.")
        r = variants["active", "chronological"]
        part = r["note_component"]
        balanced[part, r["standing_preference"]] += 1
        q = date.fromisoformat(r["query_date"])
        for order in ORDERS:
            left, right = (variants[phase, order] for phase in ("expired", "active"))
            e1, e2 = (date.fromisoformat(row["window_end_inclusive"]) for row in (left, right))
            start = date.fromisoformat(r["effective_start"])
            if not start < e1 < q < e2 or e1.day != e2.day or q.day == e1.day:
                raise ValueError("Invalid ordering or day-number confound.")
            if part == "month":
                exact_part = e1.year == e2.year and e1.month != e2.month
            elif part == "year":
                exact_part = e1.month == e2.month and e1.year != e2.year
            else:
                raise ValueError(f"Unexpected part: {part}")
            if not exact_part or left["gold"] != r["standing_preference"] or right["gold"] != r["updated_preference"]:
                raise ValueError("Invalid single-component intervention or gold.")
            before = "\n".join([*left["notes"], left["question"]])
            after = "\n".join([*right["notes"], right["question"]])
            # Anchor substitution to the expiry date in the update note; the year
            # or month word can also legitimately occur in other dates.
            a, b = "through " + display(e1) + " only.", "through " + display(e2) + " only."
            if before.count(a) != 1 or before.replace(a,b) != after:
                raise ValueError("Pair differs beyond the single printed expiry component.")
        for phase in ("expired","active"):
            c, v = (variants[phase, order] for order in ORDERS)
            if c["notes"] != v["notes"][::-1] or c["question"] != v["question"]:
                raise ValueError("Order edit changed prompt content.")
    if len(histories) != 16 or any(balanced[part,word] != 4 for part in PARTS for word in ("Short","Detailed")):
        raise ValueError("Unbalanced component probe.")


def encoded(rows):
    return "".join(json.dumps(r, ensure_ascii=True) + "\n" for r in rows).encode()


def write_fixture(path):
    rows = build()
    audit(rows)
    data = encoded(rows)
    digest = sha256(data).hexdigest()
    if FROZEN_SHA256 and digest != FROZEN_SHA256:
        raise ValueError("Generator differs from frozen digest.")
    if path.exists() and path.read_bytes() != data:
        raise ValueError(f"Existing fixture differs: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_bytes(data)
    print(f"64 prompts, 16 histories; fixture SHA-256 {digest}")


def summarize(rows, words):
    if set(words) != {r["prompt_id"] for r in rows}:
        raise ValueError("Prediction IDs must exactly match the probe.")
    by_part = defaultdict(lambda: defaultdict(list))
    for r in rows:
        ok = words[r["prompt_id"]] == r["gold"]
        by_part[r["note_component"]][r["history_id"]].append(ok)
        by_part["all"][r["history_id"]].append(ok)
    return {part: dict(correct_prompts=sum(sum(g) for g in groups.values()),
                       prompts=sum(len(g) for g in groups.values()),
                       all_four=sum(all(g) for g in groups.values()), histories=len(groups))
            for part, groups in by_part.items()}


def baselines(rows):
    rules = {"day_number_only": {}, "month_day_only": {}, "full_inclusive_date": {}}
    for r in rows:
        q = date.fromisoformat(r["query_date"])
        e = date.fromisoformat(r["window_end_inclusive"])
        for name, active in (("day_number_only", q.day <= e.day),
                             ("month_day_only", (q.month, q.day) <= (e.month, e.day)),
                             ("full_inclusive_date", q <= e)):
            rules[name][r["prompt_id"]] = r["updated_preference"] if active else r["standing_preference"]
    results = {name: summarize(rows, words) for name, words in rules.items()}
    if results["day_number_only"]["all"]["all_four"] != 0 or results["month_day_only"]["year"]["all_four"] != 0:
        raise ValueError("A component-blind rule unexpectedly passed a complete pair.")
    if results["full_inclusive_date"]["all"]["all_four"] != 16:
        raise ValueError("Full calendar comparison did not pass all histories.")
    return results


def replay(fixture, runs):
    fixture_bytes = fixture.read_bytes()
    rows = build()
    audit(rows)
    if sha256(fixture_bytes).hexdigest() != FROZEN_SHA256 or fixture_bytes != encoded(rows):
        raise ValueError("Replay fixture differs from the frozen, reproducible probe.")
    report = dict(fixture_sha256=FROZEN_SHA256, seed=886, checkpoint="4b", baselines=baselines(rows), models={})
    for mode in ("off", "on"):
        output = runs / f"4b-{mode}-886"
        # Verification regrades the stored final answers, checks all settings,
        # source and prediction hashes and fixture order, without model inference.
        verify_cell(fixture, "4b", mode, 886, output)
        words = {}
        for line in (output / "predictions.jsonl").read_text().splitlines():
            row = json.loads(line)
            words[row["prompt_id"]] = row["prediction"] if row["status"] == "valid" else None
        report["models"][mode] = summarize(rows, words)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--generate", action="store_true")
    action.add_argument("--replay", metavar="RUNS", type=Path)
    parser.add_argument("--fixture", type=Path, default=HERE / "component.jsonl")
    parser.add_argument("--json", type=Path, help="Save replay summary")
    args = parser.parse_args()
    if args.generate:
        write_fixture(args.fixture)
        print(json.dumps(baselines(build()), sort_keys=True))
    else:
        report = replay(args.fixture, args.replay)
        serialized = json.dumps(report, indent=2, sort_keys=True) + "\n"
        print(serialized, end="")
        if args.json:
            args.json.parent.mkdir(parents=True, exist_ok=True)
            args.json.write_text(serialized)


if __name__ == "__main__":
    main()
