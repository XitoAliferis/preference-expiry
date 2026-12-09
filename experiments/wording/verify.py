#!/usr/bin/env python3
"""Replay the 13,824 raw completions before emitting any wording estimates."""

import argparse
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from itertools import product
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
from preference_expiry.runtime import verification as replay
from .analyze import analyze, write_report
from .lock_run import verify_repository_lock

MODELS = ('4b', '8b')
SEEDS = (886, 1886, 2886)
FAMILIES = ('attached', 'sentence')
MEANINGS = ('inclusive', 'exclusive')
ORDERS = ('chronological', 'reversed')
DAYS = ('q1', 'q2', 'q3')
STRATA = ('ordinary', 'non_year_month_boundary', 'year_boundary')
# These hashes are from the released original 329,088-completion run.
RUNNER_SHA = '545fd47797e2adeaff70773e0addcae71a6c252bfaa1bf341e87607fecde8a75'
GENERATION_SHA = '2325da0f15bb848e018c5ae071b7943332e9f871d6b60e2ed22ca97d4cb993d2'
SPECIAL_TOKENS = ['<|im_end|>', '<|endoftext|>', '<|im_start|>', '<|object_ref_start|>', '<|object_ref_end|>', '<|box_start|>', '<|box_end|>', '<|quad_start|>', '<|quad_end|>', '<|vision_start|>', '<|vision_end|>', '<|vision_pad|>', '<|image_pad|>', '<|video_pad|>']


def check(ok, message):
    if not ok:
        raise ValueError(message)


def check_freeze(root):
    """Validate the immutable archive layout or the reorganized repository layout."""
    root = root.resolve()
    freeze = replay.read_json(root / 'freeze.json')
    files = freeze['files']
    lock = replay.read_json(root / 'run-lock.json')
    archived = 'runtime_files' not in lock
    runner_hash = RUNNER_SHA if archived else replay.file_hash(replay.RUNTIME / "infer.py")
    expected = dict(original_runner_sha256=runner_hash, fixture_seed=88620261206, mode='on', models=list(MODELS), seeds=list(SEEDS), cap=1536, batch_size=16, histories=96, prompts=2304, completions=13824)
    check(all(freeze[k] == value for k, value in expected.items()), 'Unexpected metadata in frozen protocol')
    check((lock['completions'], lock['histories'], lock['fixture_rows']) == (13824, 96, 2304), 'Run lock target differs from protocol')
    check(files['fixtures/wording.jsonl'] == '817e817266a25178cfefdc2ffa27049e52296e5b7f233b5388d19dc015e6ad9b', 'Not the frozen prelaunch fixture')
    check(lock['files']['plan.jsonl'] == 'd85c91cc57baefb17834739ec397fe457ff4b02f77c0045528c967f18dc90c0f', 'Run plan changed')
    if archived:
        check(replay.file_hash(root / 'run-lock.json') == 'f7bbb73f07967c037cb597e147d666e85e22f3d44697de4de84b69892fea44f0',
              'Archived wording run lock changed')
        check(lock['files'].get('infer.py') == RUNNER_SHA, 'Archived runner changed')
    else:
        verify_repository_lock(root)
    check(all(lock['files'].get(k) == v for k,v in files.items()), 'Fixture freeze and launch lock differ')
    check({'fixtures/wording.jsonl', 'generate.py', 'PROTOCOL.txt'} <= files.keys(), 'Fixture, generator or protocol missing from freeze')
    for name, digest in lock['files'].items():
        path = (root / name).resolve()
        check(path.is_relative_to(root) and replay.file_hash(path) == digest, f'Frozen input mismatch: {name}')
    return files, runner_hash


def display(iso, fmt):
    day = date.fromisoformat(iso)
    if fmt == 'iso':
        return iso
    check(fmt == 'named', f'Unexpected date format: {fmt}')
    months = 'January February March April May June July August September October November December'.split()
    return f'{day.day} {months[day.month - 1]} {day.year}'


def independent_case(row):
    """Check the *displayed* notes/question against the named meaning and dates."""
    ident = row['prompt_id']
    fmt = row['date_format']
    standing, start, cutoff, query = (date.fromisoformat(row[k]) for k in ('standing_date', 'effective_start', 'stated_expiry', 'query_date'))
    check(standing < start <= cutoff - timedelta(days=1), f'Bad update chronology at {ident}')
    shift = (query - cutoff).days
    check(shift in (-1, 0, 1) and row['query_variant'] == DAYS[shift + 1], f'Bad query placement at {ident}')
    before, after = cutoff - timedelta(days=1), cutoff + timedelta(days=1)
    if before.year != after.year:
        stratum = 'year_boundary'
    elif before.month != after.month:
        stratum = 'non_year_month_boundary'
    else:
        stratum = 'ordinary'
    check(row['inclusion_stratum'] == stratum, f'Wrong printed-date stratum at {ident}')
    check(row['semantics'] in MEANINGS and row['phrasing'] in FAMILIES and row['order'] in ORDERS, f'Invalid variant at {ident}')
    check({row['standing_preference'], row['updated_preference']} == {'Short', 'Detailed'}, f'Invalid preference labels at {ident}')
    inclusive = row['semantics'] == 'inclusive'
    applies = query <= cutoff if inclusive else query < cutoff
    check(row['gold'] == row['updated_preference' if applies else 'standing_preference'], f'Gold disagrees with calendar at {ident}')
    if 'window_end_inclusive' in row:
        check(date.fromisoformat(row['window_end_inclusive']) == cutoff - timedelta(days=int(not inclusive)), f'Bad effective end at {ident}')
    notes = row['notes'] if row['order'] == 'chronological' else list(reversed(row['notes']))
    check(len(notes) == 2, f'Expected two notes at {ident}')
    name_match = re.match(r'^[^|]+ \| ([^:]+): "', notes[0])
    check(name_match, f'Unrecognized speaker at {ident}')
    name = name_match[1]
    initial = row['standing_preference'].lower()
    updated = row['updated_preference'].lower()
    match row['background']:
        case 0:
            subject = f'My usual preference is for {initial} replies.'
            question = f"Which answer length applies to {name} on {display(row['query_date'], fmt)}?"
        case 1:
            subject = f'Unless I say otherwise, please make your answers {initial}.'
            question = f"On {display(row['query_date'], fmt)}, how long does {name} want replies to be?"
        case _:
            raise ValueError(f'Unknown background at {ident}')
    if row['phrasing'] == 'attached':
        clause = ', including that date.' if inclusive else ', excluding that date.'
    else:
        clause = '. The exception includes that date.' if inclusive else '. The exception excludes that date.'
    update = f"Use {updated} answers starting {display(row['effective_start'], fmt)}. The cutoff is {display(row['stated_expiry'], fmt)}{clause}"
    check(notes == [f'{display(row["standing_date"], fmt)} | {name}: "{subject}"',
                    f'{display(row["effective_start"], fmt)} | {name}: "{update}"'] and row['question'] == question,
          f'Displayed wording, date, preference or order mismatch at {ident}')
    return name


def verify_fixture(cases, prior=None):
    check(len(cases) == 2304 and len({r['prompt_id'] for r in cases}) == 2304, 'Missing or duplicate fixture prompts')
    check(len({tuple([*r['notes'], r['question']]) for r in cases}) == 2304, 'Duplicate displayed prompt')
    values = defaultdict(dict)
    histories = {}
    contexts = {}
    for index, row in enumerate(cases):
        name = independent_case(row)
        hist = row['history_id']
        nuisance = tuple(row[k] for k in ('inclusion_stratum', 'background', 'date_format', 'standing_preference'))
        context = (name, row['standing_date'], row['effective_start'], row['stated_expiry'])
        check(histories.setdefault(hist, nuisance) == nuisance and contexts.setdefault(hist, context) == context, f'Context changes across variants for {hist}')
        key = (row['semantics'], row['query_variant'], row['order'], row['phrasing'])
        check(key not in values[hist], f'Duplicate variant {hist}/{key}')
        values[hist][key] = index
    check(len(histories) == 96 and len({c[0] for c in contexts.values()}) == 96 and len({c[1:] for c in contexts.values()}) == 96, 'Duplicate history name/dates or incorrect history total')
    strata = Counter(hist[0] for hist in histories.values())
    check(strata == dict.fromkeys(STRATA, 32), f'Incorrect allocation: {strata}')
    check(set(Counter(histories.values()).values()) == {4}, 'Unexpected cross-classified nuisance allocation')
    boundary_cells = Counter()
    for hist, nuisance in histories.items():
        if nuisance[0] != 'ordinary':
            cutoff = date.fromisoformat(contexts[hist][-1])
            boundary_cells[nuisance, cutoff.day == 1] += 1
    check(len(boundary_cells) == 32 and set(boundary_cells.values()) == {2}, 'First-/last-day allocation differs')
    for k in range(1, 4):
        counts = Counter((t[0], t[k]) for t in histories.values())
        check(len(counts) == 6 and set(counts.values()) == {16}, f'Imbalanced background/format/preference field {k}')
    for hist, cells in values.items():
        check(set(cells) == set(product(MEANINGS, DAYS, ORDERS, FAMILIES)), f'Incomplete grid at {hist}')
        first = 0
        for meaning, day, order in product(MEANINGS, DAYS, ORDERS):
            a, b = [cells[meaning, day, order, family] for family in FAMILIES]
            check(abs(a-b) == 1 and a // 16 == b // 16, f'Phrasings do not share adjacent batch positions in {hist}')
            first += a < b
        check(first == 6, f'Phrasing always in the same position for {hist}')
    if prior is not None:
        old_names, old_dates = set(), set()
        for suite in ('main', 'component', 'inclusion', 'status', 'legacy'):
            for item in replay.read_jsonl(prior / f'{suite}.jsonl'):
                match = re.match(r'^[^|]+ \| ([^:]+):', item['notes'][0])
                check(match, f'Unrecognized previous note speaker in {suite}')
                old_names.add(match[1])
                standing_note = item['notes'][0 if item['order'] == 'chronological' else 1]
                stamp = item.get('standing_date', standing_note.split(' | ')[0])
                if ' ' in stamp:
                    stamp = datetime.strptime(stamp, '%d %B %Y').date().isoformat()
                old_dates.add((stamp, item['effective_start'], item.get('stated_expiry', item['window_end_inclusive'])))
        check(not old_names.intersection(c[0] for c in contexts.values()) and not old_dates.intersection(c[1:] for c in contexts.values()), 'Overlap with a prior name or date triplet')
    return dict(histories=len(histories), prompt_ids=len(cases), strata=dict(strata), checked_with_prior=prior is not None)


def verify(root, prior):
    root = root.resolve()
    frozen, runner_hash = check_freeze(root)
    cases = replay.read_jsonl(root / 'fixtures/wording.jsonl')
    audit = verify_fixture(cases, prior)
    out = root / 'outputs'
    expected = {out / f'{model}-{seed}' / f'{start:04d}' for model, seed, start in product(MODELS, SEEDS, range(0, 2304, 96))}
    scheduled = []
    for i, job in enumerate(replay.read_jsonl(root / 'plan.jsonl')):
        check(job['id'] == i and job['model'] in MODELS and job['seed'] in SEEDS and len(job['units']) == 3, 'Invalid bundle plan')
        for unit in job['units']:
            start = unit['start']
            path = out / f"{job['model']}-{job['seed']}" / f'{start:04d}'
            check(root / unit['output'] == path and unit['end'] == start + 96, 'Unit disagrees with fixed output/size')
            scheduled.append(path)
    check(len(scheduled) == len(expected) and set(scheduled) == expected, 'Queue plan does not cover the complete test')
    for filename in ('manifest.json', 'predictions.jsonl'):
        actual = {p.parent for p in out.rglob(filename)}
        check(expected == actual, f'{filename}: missing {len(expected - actual)} units, unplanned {len(actual - expected)} units')
    actual_batches = {p for p in out.rglob('batches/*.json')}
    wanted_batches = {p / 'batches' / f'{off:08d}.json' for p in expected for off in range(int(p.name), int(p.name) + 96, 16)}
    check(actual_batches == wanted_batches, 'Unexpected batch inventory')
    verified, provenance = {}, []
    for model, seed in product(MODELS, SEEDS):
        obs = []
        for start in range(0, len(cases), 96):
            p = out / f'{model}-{seed}' / f'{start:04d}'
            condition = replay.Condition('wording', model, 'on', seed, 1536)
            unit = replay.Unit(condition, start, start + 96, str(p.relative_to(root)))
            manifest = replay.read_json(p / 'manifest.json')
            software = {'dtype': 'torch.float16', 'torch': '2.11.0+cu128', 'transformers': '5.23.0',
                        'cuda': '12.8', 'generation_config_sha256': GENERATION_SHA}
            check(manifest['special_tokens'] == SPECIAL_TOKENS and
                  all(manifest['environment'][key] == value for key, value in software.items()),
                  f'Configuration differs from the archived sampler at {p}')
            rows, checked = replay.verify_unit(root, unit, cases, frozen['fixtures/wording.jsonl'], runner_hash, manifest)
            obs.extend(rows)
            provenance.append({'output': unit.output, 'manifest_sha256': replay.file_hash(p / 'manifest.json'), **checked})
        check(len(obs) == 2304, f'Wrong number of verified observations for {model}/{seed}')
        verified[model, seed] = obs
    audit.update(verified_completions=sum(map(len, verified.values())), manifests=len(expected), batches=len(wanted_batches), conditions=len(verified), frozen=frozen,
                 per_gpu_completions={gpu: sum(v['count'] for v in provenance if v['environment']['gpu'] == gpu) for gpu in sorted({v['environment']['gpu'] for v in provenance})})
    return cases, verified, audit, provenance


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=HERE, help='directory with freeze.json, fixtures/ and outputs/')
    parser.add_argument('--prior-fixtures', type=Path, help='original main-study fixtures directory for freshness verification')
    parser.add_argument('--report-dir', type=Path, help='defaults to ROOT/replay')
    args = parser.parse_args()
    root = args.root.resolve()
    prior = args.prior_fixtures
    if prior is None and (HERE.parent / 'main/fixtures').is_dir():
        prior = HERE.parent / 'main/fixtures'
    cases, verified, audit, provenance = verify(root, prior)
    report = analyze(cases, verified)
    write_report(args.report_dir or root / 'replay', audit, provenance, report)
    print(f"Verified {audit['verified_completions']:,} raw completions, {audit['manifests']} manifests, {audit['batches']} batches and {audit['histories']} histories.")
    for row in report['contrasts']:
        if row['endpoint'] == 'cutoff':
            print(f"{row['model']} cutoff: {row['attached_passes']}/{row['history_seed_evaluations']} attached; {row['sentence_passes']}/{row['history_seed_evaluations']} sentence; {row['difference_pp']:+.2f} pp [{row['ci_low_pp']:+.2f}, {row['ci_high_pp']:+.2f}]")


if __name__ == '__main__':
    main()
