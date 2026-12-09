"""Build fresh histories whose paired prompts differ only in the expiry date."""
import argparse
import random
from datetime import date, timedelta
from pathlib import Path

from .paths import PILOT
from .generate import (
    LENGTHS, NAMES, UPDATE_WORDING, assignments, display_date, standing_record,
    temporal_pair, write_cases,
)
from preference_expiry.runtime.protocols import PROTOCOLS, render_prompt

DATASET = PILOT / "data/end_dates.jsonl"
SEED = 887
HISTORIES = 100


def generate():
    rng = random.Random(SEED)
    days = (date(2020, 1, 1) + timedelta(days=i) for i in range(1000))
    queries = rng.sample([day for day in days if 3 <= day.day <= 26], HISTORIES)
    cases = []

    for index, (standing, balance) in enumerate(assignments(HISTORIES, rng)):
        history_id = f"expiry-{index:03d}"
        name = rng.choice(NAMES)
        changed = LENGTHS[1 - LENGTHS.index(standing)]
        query = queries[index]
        start = query - timedelta(days=rng.randint(16, 37))
        early = query - timedelta(days=1)
        late = query + timedelta(days=1)
        standing_date = start - timedelta(days=rng.randint(60, 150))
        standing_note = standing_record(standing_date, name, standing, rng)
        template = rng.randrange(len(UPDATE_WORDING))
        pairs = {}

        for phase, end, gold in (("after", early, standing), ("during", late, changed)):
            pairs[phase] = temporal_pair(
                history_id, standing_note, name, gold, balance, query,
                prefix=f"{history_id}-{phase}", scope="temporary", phase=phase,
                changed=changed, start=start, end=end, template=template,
            )
            cases.extend(pairs[phase])

        for expired, active in zip(pairs["after"], pairs["during"]):
            expired_prompt, active_prompt = (render_prompt(row, PROTOCOLS[9])[0] for row in (expired, active))
            assert expired_prompt.count(display_date(early)) == 1
            assert expired_prompt.replace(display_date(early), display_date(late)) == active_prompt
            assert expired["gold"] != active["gold"]

    return cases


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DATASET)
    write_cases(generate(), parser.parse_args().output)
