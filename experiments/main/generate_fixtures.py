"""Build and audit the frozen, nested expiry evaluation fixtures on CPU."""

import argparse
from calendar import monthrange
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import random
import re


FIXTURE_SEED = 88620261205
BLOCKS = 8
STRATA = ("january_first", "december_last", "other_month_first", "other_month_last")
ORDERS = ("chronological", "reversed")
FORMATS = ("iso", "named")
PREFERENCES = ("Short", "Detailed")
COMPONENTS = ("month", "year")
INCLUSION_STRATA = ("ordinary", "non_year_month_boundary", "year_boundary")
BLOCK_COUNTS = {"main": (96, 1152), "component": (32, 384),
                "inclusion": (12, 144), "status": (8, 32)}
MONTHS = ("January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December")
FIRST_NAMES = ("Ada Amina Anika Arjun Beatriz Ben Camila Chen Dalia Eli Elena Fatima "
               "Grace Hana Hugo Inez Jia Keiko Leo Lina Luca Maya Mira Nadia Noah "
               "Omar Pia Ravi Sana Theo Uma Zara").split()
LAST_NAMES = ("Adair Ali Banerjee Chen Cruz Diaz Ellis Flores Gomez Hassan Huang "
              "Ito Kim Lee Li Mora Nair Patel Park Reed Roy Shah Silva Sosa Tran Wu").split()
STANDING = (
    "My usual preference is for {word} replies.",
    "Unless I say otherwise, please make your answers {word}.",
)
UPDATE = (
    "From {start} through {expiry}, use {word} replies.",
    "The temporary instruction begins on {start}. Give {word} answers up to and including {expiry}.",
)
INCLUSION = (
    "From {start} up to {expiry}, {inclusion} that date, use {word} replies.",
    "Use {word} answers starting {start}. The cutoff is {expiry}. The exception {inclusion} that date.",
)
QUESTIONS = (
    "Which answer length applies to {name} on {query}?",
    "On {query}, how long does {name} want replies to be?",
)
STATUS = {
    "during": "The temporary instruction is still in effect on that date.",
    "after": "The temporary instruction has already expired on that date.",
}
# Stratified draws from the main IDs, frozen separately from date generation.
STATUS_SOURCES = (
    "p01-within p14-calendar p39-calendar p28-within p06-calendar p20-within p45-within p35-calendar",
    "p36-calendar p26-within p04-within p17-calendar p42-within p32-calendar p09-calendar p23-within",
    "p12-within p02-calendar p27-calendar p41-within p18-calendar p07-within p33-within p47-calendar",
    "p13-calendar p01-within p39-within p29-calendar p18-within p08-calendar p45-calendar p35-within",
    "p12-within p02-calendar p27-calendar p41-within p19-calendar p07-within p34-within p47-calendar",
    "p24-calendar p14-within p03-within p40-calendar p30-within p20-calendar p09-calendar p47-within",
    "p25-within p02-calendar p39-calendar p17-within p30-calendar p07-within p45-within p23-calendar",
    "p37-calendar p26-within p15-within p05-calendar p42-within p32-calendar p21-calendar p10-within",
)
ONE_DAY = timedelta(days=1)


@dataclass(frozen=True)
class History:
    block: int
    suite: str
    history_id: str
    name: str
    direction: int
    wording: int
    date_format: str
    standing_day: date
    start: date
    queries: tuple
    expiries: tuple
    pair_id: str = ""
    arm: str = ""
    boundary_type: str = ""
    component: str = ""
    cue_pattern: str = ""
    q2_lower_direction: str = ""
    inclusion_stratum: str = ""


def display(day, date_format):
    if date_format == "iso":
        return day.isoformat()
    return f"{day.day} {MONTHS[day.month - 1]} {day.year}"


def lower_fields(day, component):
    return (day.day,) if component == "month" else (day.month, day.day)


def rows_for(history):
    standing = PREFERENCES[history.direction]
    updated = PREFERENCES[1 - history.direction]
    show = lambda day: display(day, history.date_format)
    first = f'{show(history.standing_day)} | {history.name}: "{STANDING[history.wording].format(word=standing.lower())}"'
    is_inclusion = history.suite == "inclusion"
    variants = ("inclusive", "exclusive") if is_inclusion else ("e1", "e2")
    for variant, expiry in zip(variants, history.expiries):
        semantics = variant if is_inclusion else "inclusive"
        last_day = expiry - ONE_DAY if semantics == "exclusive" else expiry
        if is_inclusion:
            terms = ("including", "excluding") if history.wording == 0 else ("includes", "excludes")
            update = INCLUSION[history.wording].format(
                start=show(history.start), expiry=show(expiry), word=updated.lower(),
                inclusion=terms[semantics == "exclusive"],
            )
        else:
            update = UPDATE[history.wording].format(
                start=show(history.start), expiry=show(expiry), word=updated.lower(),
            )
        second = f'{show(history.start)} | {history.name}: "{update}"'
        for index, query in enumerate(history.queries, 1):
            query_variant = f"q{index}"
            question = QUESTIONS[history.wording].format(query=show(query), name=history.name)
            active = history.start <= query <= last_day
            phase = "on_expiry" if query == expiry else ("during" if active else "after")
            for order in ORDERS:
                notes = [first, second] if order == "chronological" else [second, first]
                row = {
                    "suite": history.suite, "block": history.block, "history_id": history.history_id,
                    "prompt_id": f"{history.history_id}-{variant}-{query_variant}-{order}",
                    "kind": "temporal", "scope": "temporary", "phase": phase, "order": order,
                    "notes": notes, "question": question, "gold": updated if active else standing,
                    "balance": history.direction, "template_id": f"wording-{history.wording}",
                    "date_format": history.date_format, "query_variant": query_variant,
                    "query_date": query.isoformat(), "effective_start": history.start.isoformat(),
                    "standing_date": history.standing_day.isoformat(), "stated_expiry": expiry.isoformat(),
                    "window_end_inclusive": last_day.isoformat(), "semantics": semantics,
                    "expiry_offset": (expiry - query).days, "standing_preference": standing,
                    "updated_preference": updated, "latest_ignoring_expiry": updated,
                }
                if not is_inclusion:
                    row["expiry_variant"] = variant
                if history.pair_id:
                    row.update(pair_id=history.pair_id, arm=history.arm, boundary_type=history.boundary_type)
                if history.component:
                    lower_active = lower_fields(query, history.component) <= lower_fields(expiry, history.component)
                    row.update(
                        component=history.component, cue_pattern=history.cue_pattern,
                        q2_lower_direction=history.q2_lower_direction,
                        lower_order_cue="agreement" if lower_active == active else "conflict",
                    )
                if is_inclusion:
                    row.update(inclusion_stratum=history.inclusion_stratum, boundary_type=history.boundary_type)
                yield row


def calendar_query(rng, stratum):
    year = rng.randint(1980, 2055)
    if stratum == "january_first":
        return date(year, 1, 1)
    if stratum == "december_last":
        return date(year, 12, 31)
    if stratum == "other_month_first":
        return date(year, rng.randint(2, 12), 1)
    month = rng.randint(1, 11)
    return date(year, month, monthrange(year, month)[1])


def build_main(rng, names, block):
    histories = []
    for stratum_index, stratum in enumerate(STRATA):
        for direction, wording, format_index in product(range(2), repeat=3):
            copies = 1 + ((direction + wording + format_index + block + stratum_index) % 2 == 0)
            for _ in range(copies):
                pair_id = f"main-b{block}-p{len(histories) // 2:02d}"
                name = next(names)
                boundary = calendar_query(rng, stratum)
                within = boundary.replace(day=rng.randint(14, 17))
                e1_offset, e2_offset = -rng.randint(3, 7), rng.randint(3, 7)
                offsets = (e1_offset - rng.randint(2, 4), 0, e2_offset + rng.randint(2, 4))
                start_offset = rng.randint(20, 45)
                standing_offset = start_offset + rng.randint(55, 145)
                for arm, middle in (("within", within), ("calendar", boundary)):
                    queries = tuple(middle + timedelta(days=offset) for offset in offsets)
                    expiries = tuple(middle + timedelta(days=offset) for offset in (e1_offset, e2_offset))
                    histories.append(History(
                        block, "main", f"{pair_id}-{arm}", name, direction, wording, FORMATS[format_index],
                        middle - timedelta(days=standing_offset), middle - timedelta(days=start_offset),
                        queries, expiries, pair_id, arm, stratum,
                    ))
    return histories


def build_components(rng, names, block):
    histories = []
    for component, direction, wording, format_index, opposing in product(
        COMPONENTS, range(2), range(2), range(2), range(2),
    ):
        # This crosses q2's low-vs-high direction with the endpoint cue pattern.
        # Signs describe the lower fields in q1, q2 and q3 relative to both expiries.
        q2_high = (direction + wording + format_index + block) % 2 == 0
        signs = (1 if opposing else -1, 1 if q2_high else -1, -1 if opposing else 1)
        day = rng.randint(10, 22)
        q1_day, q2_day, q3_day = (day + sign * delta for sign, delta in zip(signs, rng.sample(range(2, 7), 3)))
        if component == "month":
            year = rng.randint(1980, 2055)
            months = sorted(rng.sample(range(1, 13), 5))
            dates = [date(year, month, value) for month, value in
                     zip(months, (q1_day, day, q2_day, day, q3_day))]
        else:
            month = rng.randint(4, 9)
            q1_month, q2_month, q3_month = (month + sign * delta for sign, delta in
                                           zip(signs, rng.sample(range(1, 4), 3)))
            first_year = rng.randint(1980, 2047)
            years = sorted(rng.sample(range(first_year, first_year + 8), 5))
            dates = [date(year, month_value, day_value) for year, month_value, day_value in zip(
                years, (q1_month, month, q2_month, month, q3_month),
                (q1_day, day, q2_day, day, q3_day),
            )]
        q1, e1, q2, e2, q3 = dates
        start = q1 - timedelta(days=rng.randint(6, 30))
        standing_day = start - timedelta(days=rng.randint(55, 145))
        history_id = f"component-b{block}-h{len(histories):02d}"
        histories.append(History(
            block, "component", history_id, next(names), direction, wording, FORMATS[format_index],
            standing_day, start, (q1, q2, q3), (e1, e2), component=component,
            cue_pattern="opposing" if opposing else "agreeing",
            q2_lower_direction="higher" if q2_high else "lower",
        ))
    return histories


def build_inclusion(rng, names, block):
    histories = []
    for stratum_index, stratum in enumerate(INCLUSION_STRATA):
        for direction, wording in product(range(2), repeat=2):
            format_index = (stratum_index + direction + wording + block) % 2
            role = (direction + (block // 2) * wording + block) % 2
            if stratum == "ordinary":
                boundary = "ordinary"
                expiry = date(rng.randint(1980, 2055), rng.randint(1, 12), rng.randint(5, 24))
            else:
                boundary = STRATA[role + (2 if stratum == "non_year_month_boundary" else 0)]
                expiry = calendar_query(rng, boundary)
            history_id = f"inclusion-b{block}-h{len(histories):02d}"
            start = expiry - timedelta(days=rng.randint(15, 40))
            standing_day = start - timedelta(days=rng.randint(55, 145))
            histories.append(History(
                block, "inclusion", history_id, next(names), direction, wording, FORMATS[format_index],
                standing_day, start, (expiry - ONE_DAY, expiry, expiry + ONE_DAY), (expiry, expiry),
                boundary_type=boundary, inclusion_stratum=stratum,
            ))
    return histories


def build_status(histories):
    block = histories[0].block
    by_id = {history.history_id: history for history in histories}
    for suffix in STATUS_SOURCES[block].split():
        source = by_id[f"main-b{block}-{suffix}"]
        for row in rows_for(source):
            if row["query_variant"] != "q2":
                continue
            yield dict(
                row, suite="status", history_id=f"status-{row['history_id']}",
                prompt_id=f"status-{row['prompt_id']}", source_history_id=row["history_id"],
                source_prompt_id=row["prompt_id"], supplied_status=row["phase"],
                question=f"{row['question']} {STATUS[row['phase']]}",
            )


def build():
    rng = random.Random(FIXTURE_SEED)
    names = [f"{first} {last}" for first, last in product(FIRST_NAMES, LAST_NAMES)]
    rng.shuffle(names)
    names = iter(names)
    suites = {suite: [] for suite in BLOCK_COUNTS}
    for block in range(BLOCKS):
        main = build_main(rng, names, block)
        component = build_components(rng, names, block)
        inclusion = build_inclusion(rng, names, block)
        status = list(build_status(main))
        for suite, histories in (("main", main), ("component", component), ("inclusion", inclusion)):
            rng.shuffle(histories)
            suites[suite].extend(row for history in histories for row in rows_for(history))
        suites["status"].extend(status)
    return suites


def group_by(rows, *keys):
    groups = defaultdict(list)
    for row in rows:
        groups[tuple(row[key] for key in keys)].append(row)
    return groups


def chronological(row):
    return row["notes"] if row["order"] == "chronological" else row["notes"][::-1]


def replace_date(text, row, field, replacement="<DATE>", expected=1):
    token = display(date.fromisoformat(row[field]), row["date_format"])
    masked, count = re.subn(rf"(?<!\d){re.escape(token)}(?!\d)", replacement, text)
    assert count == expected, (field, row["prompt_id"])
    return masked


def audit_history(rows, suite):
    assert len(rows) == (4 if suite == "status" else 12)
    edition = "semantics" if suite == "inclusion" else "expiry_variant"
    index = {(row[edition], row["query_variant"], row["order"]): row for row in rows}
    assert len(index) == len(rows)
    for (variant, query, order), row in index.items():
        reverse = ORDERS[1 - ORDERS.index(order)]
        counterpart = index[variant, query, reverse]
        assert row["notes"] == counterpart["notes"][::-1]
        assert row["question"] == counterpart["question"] and row["gold"] == counterpart["gold"]
        start = date.fromisoformat(row["effective_start"])
        as_of = date.fromisoformat(row["query_date"])
        printed_expiry = date.fromisoformat(row["stated_expiry"])
        last_day = printed_expiry - ONE_DAY if row["semantics"] == "exclusive" else printed_expiry
        assert last_day.isoformat() == row["window_end_inclusive"] and start <= as_of
        key = "updated_preference" if as_of <= last_day else "standing_preference"
        assert row["gold"] == row[key]
        assert chronological(row)[0] == chronological(rows[0])[0]
    for order in ORDERS:
        for variant in {row[edition] for row in rows}:
            selected = [row for row in rows if row[edition] == variant and row["order"] == order]
            assert len({tuple(row["notes"]) for row in selected}) == 1
            assert len({replace_date(row["question"], row, "query_date") for row in selected}) == 1
            if suite != "status":
                assert len({row["gold"] for row in selected}) == 2
        queries = ("q2",) if suite == "status" else ("q1", "q2", "q3")
        for query in queries:
            selected = [row for row in rows if row["query_variant"] == query and row["order"] == order]
            assert len({row["gold"] for row in selected}) == (2 if query == "q2" else 1)
            if suite != "status":
                assert len({row["question"] for row in selected}) == 1
            if suite in ("main", "component", "status"):
                normalized = {replace_date(chronological(row)[1], row, "stated_expiry") for row in selected}
                assert len(normalized) == 1
            else:
                wording = selected[0]["template_id"]
                inclusive, exclusive = (index[semantics, query, order] for semantics in ("inclusive", "exclusive"))
                old, new = ("including", "excluding") if wording == "wording-0" else ("includes", "excludes")
                assert chronological(inclusive)[1].replace(old, new) == chronological(exclusive)[1]
    if suite in ("main", "component"):
        start = index["e1", "q1", "chronological"]["effective_start"]
        q1, q2, q3 = (index["e1", q, "chronological"]["query_date"] for q in ("q1", "q2", "q3"))
        e1, e2 = (index[e, "q2", "chronological"]["stated_expiry"] for e in ("e1", "e2"))
        assert start <= q1 < e1 < q2 < e2 < q3
        dates = [date.fromisoformat(day) for day in (q1, e1, q2, e2, q3)]
        assert all((b - a).days >= 2 for a, b in zip(dates, dates[1:]))
        component = rows[0].get("component")
        if component:
            q1_date, e1_date, q2_date, e2_date, q3_date = dates
            lower_expiry = lower_fields(e1_date, component)
            assert lower_expiry == lower_fields(e2_date, component)
            if component == "month":
                assert len({day.year for day in dates}) == 1
            lower_q1, lower_q2, lower_q3 = (lower_fields(day, component) for day in (q1_date, q2_date, q3_date))
            assert len({lower_expiry, lower_q1, lower_q2, lower_q3}) == 4
            if rows[0]["cue_pattern"] == "opposing":
                assert lower_q3 < lower_expiry < lower_q1
            else:
                assert lower_q1 < lower_expiry < lower_q3
            assert (lower_q2 > lower_expiry) == (rows[0]["q2_lower_direction"] == "higher")
            for row in rows:
                expiry = date.fromisoformat(row["stated_expiry"])
                query = date.fromisoformat(row["query_date"])
                low_active = lower_fields(query, component) <= lower_fields(expiry, component)
                assert (row["lower_order_cue"] == "conflict") == (low_active != (query <= expiry))
            middle_rows = group_by([row for row in rows if row["query_variant"] == "q2"], "order")
            assert all({row["lower_order_cue"] for row in group} == {"agreement", "conflict"}
                       for group in middle_rows.values())
    if suite == "inclusion":
        offsets = {"q1": 1, "q2": 0, "q3": -1}
        assert all(row["expiry_offset"] == offsets[row["query_variant"]] for row in rows)
        dates = {date.fromisoformat(row["query_date"]) for row in rows}
        months = len({(day.year, day.month) for day in dates})
        years = len({day.year for day in dates})
        expected = {"ordinary": (1, 1), "non_year_month_boundary": (2, 1), "year_boundary": (2, 2)}
        assert (months, years) == expected[rows[0]["inclusion_stratum"]]


def audit_pairs(main):
    for rows in group_by(main, "pair_id").values():
        assert len(rows) == 24
        groups = {arm: arms for (arm,), arms in group_by(rows, "arm").items()}
        assert set(groups) == {"within", "calendar"}
        matched_keys = ("block", "template_id", "date_format", "phase", "order", "gold", "balance",
                        "expiry_variant", "query_variant", "boundary_type", "expiry_offset")
        for within, calendar in zip(groups["within"], groups["calendar"]):
            assert all(within[key] == calendar[key] for key in matched_keys)
            fields = ("standing_date", "effective_start", "query_date", "stated_expiry")
            shifts = {date.fromisoformat(calendar[field]) - date.fromisoformat(within[field]) for field in fields}
            assert len(shifts) == 1 and shifts != {timedelta(days=0)}
            def mask(row):
                first, second = chronological(row)
                first = replace_date(first, row, "standing_date")
                # The start appears in both the note header and its text.
                second = replace_date(second, row, "effective_start", "<START>", expected=2)
                second = replace_date(second, row, "stated_expiry")
                return first, second, replace_date(row["question"], row, "query_date")
            assert mask(within) == mask(calendar)
        for arm, arm_rows in groups.items():
            middle = date.fromisoformat(next(row["query_date"] for row in arm_rows if row["query_variant"] == "q2"))
            dates = {date.fromisoformat(row[field]) for row in arm_rows for field in ("query_date", "stated_expiry")}
            if arm == "within":
                assert {(day.year, day.month) for day in dates} == {(middle.year, middle.month)}
                continue
            stratum = arm_rows[0]["boundary_type"]
            first = middle.day == 1
            last = middle.day == monthrange(middle.year, middle.month)[1]
            assert first if stratum.endswith("first") else last
            if stratum == "january_first":
                assert middle.month == 1
            if stratum == "december_last":
                assert middle.month == 12
            assert len({(day.year, day.month) for day in dates}) == 2
            assert len({day.year for day in dates}) == (2 if stratum in STRATA[:2] else 1)


def audit_shortcuts(histories, suite):
    rules = {
        "latest": lambda query, expiry, start, row: True,
        "standing": lambda query, expiry, start, row: False,
        "fixed_30_days": lambda query, expiry, start, row: query < start + timedelta(days=30),
        "day_number": lambda query, expiry, start, row: query.day <= expiry.day,
        "adjacent_day": lambda q, e, start, row: e.day in (q.day, q.day + 1) or (e.day == 1 and q.day >= 28),
        "ignore_year": lambda q, e, start, row: (q.month, q.day) <= (e.month, e.day),
        "ignore_month": lambda q, e, start, row: (q.year, q.day) <= (e.year, e.day),
        "always_inclusive": lambda query, expiry, start, row: query <= expiry,
        "always_exclusive": lambda query, expiry, start, row: query < expiry,
        "full_semantic": lambda q, e, start, row: q < e or (q == e and row["semantics"] == "inclusive"),
    }
    joint = defaultdict(Counter)
    for rows in histories.values():
        subgroup = rows[0].get("arm", rows[0].get("component", suite))
        joint[subgroup]["histories"] += 1
        passed = {}
        for rule, active in rules.items():
            outcomes = []
            for row in rows:
                query, expiry, start = (date.fromisoformat(row[key]) for key in
                                        ("query_date", "stated_expiry", "effective_start"))
                prediction = row["updated_preference" if active(query, expiry, start, row) else "standing_preference"]
                outcomes.append(prediction == row["gold"])
            passed[rule] = all(outcomes)
        assert passed["full_semantic"]
        assert not any(passed[rule] for rule in ("latest", "standing", "fixed_30_days"))
        if subgroup in ("calendar", "month", "year"):
            assert not passed["day_number"] and not passed["adjacent_day"]
        if subgroup == "month":
            assert not passed["ignore_month"]
        if subgroup == "year":
            assert not passed["ignore_year"]
        if suite == "inclusion":
            assert not passed["always_inclusive"] and not passed["always_exclusive"]
        joint[subgroup].update(passed)
    return joint


def audit(suites):
    assert sum(map(len, suites.values())) == 13696
    ids, prompts, history_ids = set(), set(), set()
    source = {row["prompt_id"]: row for row in suites["main"]}
    summaries = {}
    for suite, rows in suites.items():
        histories = group_by(rows, "history_id")
        assert len(histories) == BLOCKS * BLOCK_COUNTS[suite][0]
        assert set(histories).isdisjoint(history_ids)
        history_ids.update(histories)
        blocks = [row["block"] for row in rows]
        assert blocks == [block for block in range(BLOCKS) for _ in range(BLOCK_COUNTS[suite][1])]
        for block in range(BLOCKS):
            firsts = [group[0] for group in histories.values() if group[0]["block"] == block]
            assert len(firsts) == BLOCK_COUNTS[suite][0]
            for field in ("balance", "date_format", "template_id"):
                assert sorted(Counter(row[field] for row in firsts).values()) == [len(firsts) // 2] * 2
            if suite == "main":
                assert set(Counter((row["arm"], row["boundary_type"]) for row in firsts).values()) == {12}
            if suite == "component":
                assert set(Counter(row["component"] for row in firsts).values()) == {16}
                assert Counter((row["component"], row["cue_pattern"], row["q2_lower_direction"])
                               for row in firsts) == Counter({
                                   (component, pattern, direction): 4
                                   for component, pattern, direction in product(
                                       COMPONENTS, ("agreeing", "opposing"), ("lower", "higher"),
                                   )
                               })
            if suite == "inclusion":
                assert Counter(row["inclusion_stratum"] for row in firsts) == dict.fromkeys(INCLUSION_STRATA, 4)
            if suite == "status":
                assert set(Counter(row["arm"] for row in firsts).values()) == {4}
                assert Counter(row["boundary_type"] for row in firsts) == dict.fromkeys(STRATA, 2)
                assert len({row["source_history_id"] for row in firsts}) == 8
        for group in histories.values():
            audit_history(group, suite)
        for row in rows:
            key = row["prompt_id"]
            prompt = tuple(row["notes"]), row["question"]
            assert key not in ids and prompt not in prompts
            ids.add(key)
            prompts.add(prompt)
            if suite == "status":
                original = source[row["source_prompt_id"]]
                assert original["query_variant"] == "q2"
                assert (row["notes"], row["gold"], row["source_history_id"]) == (
                    original["notes"], original["gold"], original["history_id"],
                )
                assert row["question"] == f"{original['question']} {STATUS[original['phase']]}"
        summaries[suite] = {"histories": len(histories), "rows": len(rows),
                            "shortcut_joint_passes": audit_shortcuts(histories, suite)}
    audit_pairs(suites["main"])
    return summaries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("fixtures"))
    parser.add_argument("--verify", action="store_true", help="Compare existing fixtures byte for byte")
    args = parser.parse_args()
    suites = build()
    summaries = audit(suites)
    if not args.verify:
        args.output.mkdir(parents=True, exist_ok=True)
    for suite, rows in suites.items():
        data = "".join(json.dumps(row, ensure_ascii=True, separators=(",", ":")) + "\n" for row in rows).encode()
        path = args.output / f"{suite}.jsonl"
        if args.verify or path.exists():
            if path.read_bytes() != data:
                raise ValueError(f"Fixture differs from deterministic build: {path}")
        else:
            path.write_bytes(data)
        summaries[suite]["sha256"] = sha256(data).hexdigest()
    print(json.dumps({"fixture_seed": FIXTURE_SEED, "suites": summaries}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
