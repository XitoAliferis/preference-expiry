"""Cross-check the wording study's paired history scores and bootstrap intervals from raw batches."""

import argparse
import calendar
from dataclasses import dataclass
from datetime import date, datetime, timedelta
import json
import math
from pathlib import Path
import re

import numpy as np


MODELS = ("4b", "8b")
SEEDS = (886, 1886, 2886)
FAMILIES = ("attached", "sentence")
ENDPOINTS = ("cutoff", "flanks", "full")
ALPHAS = (0.025, 0.975)
HISTORIES = 96
OBSERVATIONS = HISTORIES * len(SEEDS)
REPLICATES = 100_000
BOOTSTRAP_SEED = 20261206

MONTH_NAMES = "|".join(calendar.month_name[1:])
DATE_PATTERN = rf"(?:\d{{4}}-\d{{2}}-\d{{2}}|\d{{1,2}} (?:{MONTH_NAMES}) \d{{4}})"
SPECIAL_TOKENS = re.compile(
    r"<\|(?:im_end|endoftext|im_start|(?:object_ref|box|quad|vision)_(?:start|end)|(?:vision|image|video)_pad)\|>"
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def parse_date(value):
    if " " in value:
        return datetime.strptime(value, "%d %B %Y").date()
    return date.fromisoformat(value)


def final_label(raw):
    """Read the first nonempty final-answer line following the last native thinking delimiter."""
    _, delimiter, final = raw.rpartition("</think>")
    if not delimiter:
        return None
    clean = SPECIAL_TOKENS.sub("", final)
    line = next((part.strip() for part in clean.splitlines() if part.strip()), "")
    if line.startswith("**") and line.endswith("**"):
        line = line[2:-2].strip()
    label = line.rstrip(".").lower()
    return label if label in {"short", "detailed"} else None


@dataclass(frozen=True)
class Prompt:
    history: str
    family: str
    day_offset: int
    inclusive: bool
    reversed_order: bool
    stratum: str
    gold: str


def parse_prompt(row):
    """Read condition, gold and stratum from displayed notes/question, independent of the generator."""
    notes = row["notes"]
    updates = [i for i, note in enumerate(notes) if "The cutoff is" in note]
    require(len(notes) == 2 and len(updates) == 1, "Expected two notes and exactly one cutoff")
    update_index = updates[0]
    initial = re.findall(r"\b(short|detailed)\b", notes[1 - update_index])
    require(len(initial) == 1, "Cannot uniquely read standing preference")
    match = re.search(
        rf'Use (short|detailed) answers starting ({DATE_PATTERN})\. The cutoff is ({DATE_PATTERN})(.*)"$',
        notes[update_index],
    )
    require(match is not None, "Cannot read update")
    temporary, start, cutoff, clause = match.groups()
    meaning = re.search(r"\b(including|includes|excluding|excludes)\b", clause)
    query = re.search(DATE_PATTERN, row["question"])
    require(meaning is not None and query is not None, "Cannot read meaning or query date")
    inclusive = meaning[1].startswith("in")
    deadline = parse_date(cutoff)
    query_day = parse_date(query[0])
    offset = (query_day - deadline).days
    require(parse_date(start) <= query_day and offset in (-1, 0, 1), "Wrong calendar placement")
    gold = temporary if offset < 0 or (offset == 0 and inclusive) else initial[0]
    require(gold == row["gold"].lower(), "Printed notes and stored gold disagree")
    before, after = deadline - timedelta(days=1), deadline + timedelta(days=1)
    if before.year != after.year:
        stratum = "year"
    elif before.month != after.month:
        stratum = "month"
    else:
        stratum = "ordinary"
    return Prompt(
        row["history_id"], "attached" if clause.startswith(",") else "sentence", offset,
        inclusive, update_index == 0, stratum, gold,
    )


def read_fixture(study):
    rows = (study / "fixtures/wording.jsonl").read_text().splitlines()
    prompts = {}
    for line in rows:
        row = json.loads(line)
        prompts[row["prompt_id"]] = parse_prompt(row)
    require(len(rows) == len(prompts) == HISTORIES * 24, "Missing or duplicated fixture prompt")
    return prompts


def raw_outcomes(study, model, seed, prompts):
    """Yield one fresh grade per prompt from the per-batch raw strings; stored labels are unused."""
    seen = set()
    directories = sorted((study / "outputs" / f"{model}-{seed}").glob("*/batches"))
    require(len(directories) == 24, f"Incomplete raw batch directory inventory for {model}/{seed}")
    for directory in directories:
        batches = sorted(directory.glob("*.json"))
        require(len(batches) == 6, f"Incomplete raw batch set in {directory}")
        for path in batches:
            rows = json.loads(path.read_bytes())["rows"]
            require(len(rows) == 16, f"Incorrect batch size in {path}")
            for row in rows:
                key = row["prompt_id"]
                require(key in prompts and key not in seen, f"Unknown or duplicate outcome {key}")
                seen.add(key)
                raw = row["raw"]
                prediction = final_label(raw)
                truncated = "</think>" not in raw and row["limit"]
                yield prompts[key], prediction, truncated
    require(seen == prompts.keys(), f"Missing raw outcomes for {model}/{seed}")


def endpoint_passes(study):
    prompts = read_fixture(study)
    histories = sorted({prompt.history for prompt in prompts.values()})
    require(len(histories) == HISTORIES, "Unexpected number of distinct histories")
    index = {history: i for i, history in enumerate(histories)}
    groups = {}
    for prompt in prompts.values():
        previous = groups.setdefault(prompt.history, prompt.stratum)
        require(previous == prompt.stratum, f"History spans multiple strata: {prompt.history}")
    # This ordering also specifies the sequence of draws in the independent Monte Carlo cross-check.
    group_names = ("ordinary", "month", "year")
    strata = np.array([group_names.index(groups[h]) for h in histories])
    require(np.array_equal(np.bincount(strata), [32, 32, 32]), "Wrong stratum allocation")

    # Axes are model, seed, history, expression, day, meaning and note order.
    scores = np.full((len(MODELS), len(SEEDS), HISTORIES, 2, 3, 2, 2), -1, dtype=np.int8)
    for m, model in enumerate(MODELS):
        for s, seed in enumerate(SEEDS):
            for prompt, prediction, _ in raw_outcomes(study, model, seed, prompts):
                cell = (m, s, index[prompt.history], FAMILIES.index(prompt.family), prompt.day_offset + 1,
                        int(prompt.inclusive), int(prompt.reversed_order))
                require(scores[cell] == -1, "Two prompts share a factorial cell")
                scores[cell] = prediction == prompt.gold
    require(np.all(scores >= 0), "Missing factorial cell")
    correct = scores.astype(bool)
    per_day = correct.all(axis=(-1, -2))
    passes = np.stack((per_day[..., 1], per_day[..., 0] & per_day[..., 2], per_day.all(axis=-1)), axis=-1)
    return strata, passes


def monte_carlo(differences, strata):
    """Resample actual history indices with PCG64, keeping all model, seed and expression pairs intact."""
    rng = np.random.Generator(np.random.PCG64(BOOTSTRAP_SEED))
    estimates = np.zeros((REPLICATES, len(MODELS), len(ENDPOINTS)), dtype=int)
    for start in range(0, REPLICATES, 2000):
        chunk = estimates[start:start + 2000]
        for group in np.unique(strata):
            indices = np.flatnonzero(strata == group)
            sample = rng.choice(indices, size=(len(chunk), len(indices)), replace=True)
            chunk += differences[sample].sum(axis=1)
    return np.quantile(estimates, ALPHAS, axis=0, method="inverted_cdf")


def exact_bootstrap(differences, strata):
    """Convolve the empirical within-stratum distributions of integer paired history scores."""
    mass = np.ones(1)
    for group in np.unique(strata):
        scores = differences[strata == group]
        # Shift possible history scores from [-3, 3] to [0, 6] to use array indices.
        probabilities = np.bincount(scores + len(SEEDS), minlength=2 * len(SEEDS) + 1) / len(scores)
        for _ in scores:
            mass = np.convolve(mass, probabilities)
    require(abs(mass.sum() - 1) < 1e-12, "Invalid exact bootstrap distribution")
    cumulative = np.cumsum(mass / mass.sum())
    return cumulative, np.searchsorted(cumulative, ALPHAS) - OBSERVATIONS


def check_quantile(cumulative, observed, alpha, draws):
    """Compare the Monte Carlo quantile's exact tail ranks to a five-standard-error simulation band."""
    index = int(observed) + OBSERVATIONS
    require(0 <= index < len(cumulative), "Interval endpoint outside the attainable range")
    below = cumulative[index - 1] if index else 0
    tolerance = 5 * math.sqrt(alpha * (1 - alpha) / draws) + 1 / draws
    require(below <= alpha + tolerance and cumulative[index] >= alpha - tolerance,
            f"Implausible Monte Carlo endpoint {observed} at quantile {alpha}")


def run(study, summary_path):
    summary = json.loads(summary_path.read_text())
    verification = summary["verification"]
    expected = HISTORIES * 24 * len(MODELS) * len(SEEDS)
    require(verification["verified_completions"] == expected and verification["conditions"] == 6,
            "The primary verification must cover all six conditions")
    strata, passes = endpoint_passes(study)
    official = {(row["model"], row["endpoint"]): row for row in summary["contrasts"]}
    # Sum the paired differences over the three decoding seeds, then index histories first for sampling.
    paired = passes[:, :, :, 0, :].astype(int) - passes[:, :, :, 1, :]
    differences = paired.sum(axis=1).transpose(1, 0, 2)
    simulated = monte_carlo(differences, strata)
    contrasts = []
    for m, model in enumerate(MODELS):
        for e, endpoint in enumerate(ENDPOINTS):
            row = official[model, endpoint]
            counts = passes[m, :, :, :, e].sum(axis=1)
            for s, seed in enumerate(SEEDS):
                reported = next(item for item in row["by_seed"] if item["seed"] == seed)
                hits = reported["attached_passes"], reported["sentence_passes"]
                require(reported["histories"] == HISTORIES and tuple(counts[s]) == hits,
                        f"Per-seed count mismatch at {model}/{endpoint}/{seed}")
            pooled = counts.sum(axis=0)
            require(tuple(pooled) == (row["attached_passes"], row["sentence_passes"]) and
                    row["history_seed_evaluations"] == OBSERVATIONS, f"Pooled count mismatch at {model}/{endpoint}")
            difference = 100 * (pooled[0] - pooled[1]) / OBSERVATIONS
            require(abs(difference - row["difference_pp"]) < 1e-12, "Paired difference mismatch")
            cdf, exact = exact_bootstrap(differences[:, m, e], strata)
            official_ci = [row["ci_low_pp"], row["ci_high_pp"]]
            for j, alpha in enumerate(ALPHAS):
                count = official_ci[j] * OBSERVATIONS / 100
                require(abs(count - round(count)) < 1e-8, "Interval endpoint falls between attainable counts")
                check_quantile(cdf, round(count), alpha, 20_000)
                check_quantile(cdf, simulated[j, m, e], alpha, REPLICATES)
            contrasts.append(dict(
                model=model, endpoint=endpoint, histories=HISTORIES, seeds=list(SEEDS),
                per_seed_attached_sentence=counts.tolist(), pooled_attached_sentence=pooled.tolist(),
                official_ci_pp=official_ci, independent_mc_ci_pp=(100 * simulated[:, m, e] / OBSERVATIONS).tolist(),
                exact_ci_pp=(100 * exact / OBSERVATIONS).tolist(),
            ))
    return dict(status="verified", raw_completions=expected, monte_carlo="100000 PCG64 draws, seed 20261206",
                independent_exact="Repeated convolution of within-date-stratum empirical discrete history-score distributions",
                contrasts=contrasts)


def emit(result, path):
    text = json.dumps(result, indent=2) + "\n"
    if path:
        path.write_text(text)
    print(text, end="")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path, help="extracted wording study containing fixtures/ and outputs/")
    parser.add_argument("summary", type=Path, help="the full verified summary.json produced by verify.py")
    parser.add_argument("--write", type=Path, help="also save the JSON proof to this file")
    args = parser.parse_args()
    emit(run(args.study, args.summary), args.write)


if __name__ == "__main__":
    main()
