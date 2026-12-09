"""History-level paired estimates for the frozen wording crossover (stdlib only)."""

from collections import Counter, defaultdict
from itertools import product
import json
from pathlib import Path
import random
from statistics import median
from tempfile import NamedTemporaryFile


FAMILIES = ('attached', 'sentence')
ENDPOINTS = {'cutoff': 4, 'flanks': 8, 'full': 12}
SEEDS = (886, 1886, 2886)


def paired_interval(groups):
    """Inputs are per-history sums of the three *paired* pass differences, by stratum."""
    rng = random.Random(886)
    n = sum(len(values) for values in groups.values()) * len(SEEDS)
    # Sampling one of the history scores with equal probability is exactly a
    # history bootstrap for this mean. All three decoding seeds travel together.
    choices = []
    for _, scores in sorted(groups.items()):
        frequencies = Counter(scores)
        keys = sorted(frequencies)
        choices.append((keys, [frequencies[k] for k in keys], len(scores)))
    samples = []
    for _ in range(20000):
        score = sum(sum(rng.choices(keys, weights, k=size)) for keys, weights, size in choices)
        samples.append(score)
    samples.sort()
    return [100 * samples[index] / n for index in (499, 19499)]


def paired_counts(joint, denominator=None):
    """Count passes for each phrasing and joint outcomes on the same histories."""
    both = joint[True, True]
    attached_only = joint[True, False]
    sentence_only = joint[False, True]
    counts = {}
    for form, passes in (('attached', both + attached_only), ('sentence', both + sentence_only)):
        counts[f'{form}_passes'] = passes
        if denominator is not None:
            counts[f'{form}_percent'] = 100 * passes / denominator
    return dict(counts, both=both, attached_only=attached_only, sentence_only=sentence_only, neither=joint[False, False])


def estimate(endpoints, strata, model, endpoint):
    per_seed = []
    differences = Counter()
    combined = Counter()
    for seed in SEEDS:
        joint = Counter()
        for history in sorted(strata):
            a, b = [endpoints[model, seed, history, phrasing, endpoint] for phrasing in FAMILIES]
            joint[a, b] += 1
            differences[history] += int(a) - int(b)
        combined.update(joint)
        per_seed.append(dict(seed=seed, histories=len(strata), **paired_counts(joint)))
    groups = defaultdict(list)
    for history, delta in sorted(differences.items()):
        groups[strata[history]].append(delta)
    low, high = paired_interval(groups)
    n = len(strata) * len(SEEDS)
    by_stratum = {name: dict(histories=len(values), difference_pp=100 * sum(values) / (len(values) * len(SEEDS))) for name, values in sorted(groups.items())}
    counts = paired_counts(combined, n)
    gap = counts['attached_passes'] - counts['sentence_passes']
    return dict(model=model, endpoint=endpoint, required_correct=ENDPOINTS[endpoint], histories=len(strata), history_seed_evaluations=n,
                **counts, difference_pp=100*gap/n, ci_low_pp=low, ci_high_pp=high, by_seed=per_seed, by_stratum=by_stratum)


def error_counts(observations):
    status = Counter(item.status for item in observations)
    return dict(total=len(observations), correct=sum(item.correct for item in observations),
                wrong_label=sum(not item.correct and item.status == 'valid' for item in observations),
                malformed=status['malformed_answer'], empty=status['empty_answer'], missing_end=status['missing_thinking_end'],
                truncated=status['thinking_truncated'], reached_cap=sum(item.limit for item in observations),
                median_tokens=median(item.tokens for item in observations))


def analyze(cases, verified):
    endpoints = {}
    strata = {row['history_id']: row['inclusion_stratum'] for row in cases}
    failures = defaultdict(list)
    joint_meaning = defaultdict(list)
    for (model, seed), observations in sorted(verified.items()):
        groups = defaultdict(list)
        by_meaning = defaultdict(list)
        for row, obs in zip(cases, observations, strict=True):
            h, f, d = row['history_id'], row['phrasing'], row['query_variant']
            which = 'cutoff' if d == 'q2' else 'flanks'
            groups[h, f, which].append(obs.correct)
            groups[h, f, 'full'].append(obs.correct)
            failures[model, f, 'all', 'all'].append(obs)
            failures[model, f, row['semantics'], d].append(obs)
            if d == 'q2':
                by_meaning[h, f, row['semantics']].append(obs.correct)
        for (h, f, ep), correct in groups.items():
            if len(correct) != ENDPOINTS[ep]:
                raise ValueError(f'Unexpected endpoint denominator: {h}/{f}/{ep}')
            endpoints[model, seed, h, f, ep] = all(correct)
        for (h, f, meaning), correct in by_meaning.items():
            if len(correct) != 2:
                raise ValueError(f'Unexpected per-meaning denominator: {h}/{f}/{meaning}')
            joint_meaning[model, f, meaning].append(all(correct))
    return dict(contrast_direction='attached minus sentence; percentage points', primary='4b/cutoff', replication='8b/cutoff',
                method='20,000 paired stratified percentile bootstrap draws with replacement (RNG 886). Resampling unit is the history within each of three date strata, with both phrasings, all prompts and all three decoding seeds kept together. Percentile endpoints are order statistics 500 and 19,500. Rates average equally across seeds and histories.',
                contrasts=[estimate(endpoints, strata, model, endpoint) for model, endpoint in product(('4b', '8b'), ENDPOINTS)],
                prompt_diagnostics=[dict(model=m, phrasing=f, meaning=s, query=d, **error_counts(v)) for (m,f,s,d),v in sorted(failures.items())],
                cutoff_both_orders_by_meaning=[dict(model=m, phrasing=f, meaning=s, passes=sum(v), history_seed_evaluations=len(v)) for (m,f,s),v in sorted(joint_meaning.items())])


def write_report(directory, audit, provenance, estimates):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    for name, data in [('provenance', provenance), ('summary', dict(verification=audit, **estimates))]:
        with NamedTemporaryFile(mode='w', encoding='utf-8', dir=directory, prefix=f'.{name}-', delete=False) as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write('\n')
        Path(f.name).replace(directory / f'{name}.json')
