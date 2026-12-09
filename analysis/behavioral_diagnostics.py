"""Regrade the frozen studies and quantify exploratory field, label and wording diagnostics."""
import argparse
from collections import Counter, defaultdict
from itertools import product
import json
from pathlib import Path

import numpy as np

from experiments.main import verify_results as main_study
from experiments.wording import verify as wording_study
from experiments.wording.analyze import error_counts, paired_interval
from preference_expiry.runtime.verification import Condition, MODELS, require
from .shortcut_counterexamples import predict
from .wording_meaning import cutoff_observations, cutoff_passes, paired_effect

SEEDS = main_study.SEEDS
FOCAL = wording_study.MODELS
DRAWS = 20_000
SAMPLING_SEED = 886


def percent(numerator, denominator):
    require(denominator > 0, "Empty denominator")
    return round(100 * numerator / denominator, 6)


class ClusterBootstrap:
    """Draw histories (or matched pairs) within fixed strata, retaining all columns and seeds."""

    def __init__(self, stratum_by_history):
        self.histories = sorted(stratum_by_history)
        groups = defaultdict(list)
        for i, history in enumerate(self.histories):
            groups[stratum_by_history[history]].append(i)
        self.strata = {str(k): len(groups[k]) for k in sorted(groups)}
        rng = np.random.Generator(np.random.PCG64(SAMPLING_SEED))
        self.weights = np.zeros((DRAWS, len(self.histories)), dtype=np.int32)
        for stratum in sorted(groups):
            indices = groups[stratum]
            n = len(indices)
            draws = rng.integers(0, n, size=(DRAWS, n))
            offsets = n * np.arange(DRAWS)[:, None]
            self.weights[:, indices] = np.bincount((offsets + draws).ravel(),
                                                    minlength=DRAWS * n).reshape(DRAWS, n)

    def totals(self, counts):
        require(counts.keys() == set(self.histories), "Bootstrap inputs differ from expected histories")
        observations = np.array([counts[h] for h in self.histories], dtype=np.int64)
        return observations.sum(axis=0), self.weights @ observations


def report_interval(estimate, endpoints):
    return {"estimate": round(float(estimate), 6), "ci95": [round(float(v), 6) for v in endpoints]}


def interval(estimate, replicates):
    """Order statistics 500 and 19,500 of the 20,000 draws, following the paper."""
    require(np.all(np.isfinite(replicates)), "Undefined statistic in a bootstrap draw")
    endpoints = np.sort(replicates)[[499, 19499]]
    return report_interval(estimate, endpoints)


def history_rates(bootstrap, outcomes):
    # Each seed dictionary contains one binary pass per history.
    counts = {h: sum(values[h] for values in outcomes) for h in bootstrap.histories}
    summed, draws = bootstrap.totals(counts)
    n = len(counts) * len(SEEDS)
    return dict(histories=len(counts), history_seed_evaluations=n, passes=int(summed),
                by_seed=[sum(values[h] for h in counts) for values in outcomes],
                percent=interval(100*summed/n, 100*draws/n))


def component_alignment(cases, observations, field, query_variant=None):
    rule = "month_equality_only" if field == "year" else "ignore_month"
    selected = [(i, row) for i, row in enumerate(cases)
                if row["component"] == field and (query_variant is None or row["query_variant"] == query_variant)]
    indexed = [(i, row["history_id"], predict(row, rule) != row["gold"])
               for i, row in selected]
    groups = {row["history_id"]: row["date_format"] for _, row in selected}
    prompts_per_group = 768 if query_variant is None else 256
    expected_completions = prompts_per_group * len(SEEDS)
    bootstrap = ClusterBootstrap(groups)
    results = []
    for model, mode in product(FOCAL, ("on", "off")):
        counts = {h: [0, 0, 0, 0] for h in groups}
        for seed in SEEDS:
            obs = observations[Condition("component", model, mode, seed, 1536)]
            for i, h, rule_wrong in indexed:
                j = 0 if rule_wrong else 2
                counts[h][j] += int(not obs[i].correct)
                counts[h][j+1] += 1
        (wrong, nwrong, right, nright), draws = bootstrap.totals(counts)
        require(nwrong == nright == expected_completions, "Unexpected rule agreement denominators")
        ew, nw, er, nr = draws.T
        delta = interval(100*(wrong/nwrong-right/nright), 100*(ew/nw-er/nr))
        results.append(dict(model=model, mode=mode, field=field, rule=rule, histories=len(groups),
                            rule_incorrect=dict(completions=int(nwrong), model_errors=int(wrong),
                                                error_percent=percent(wrong, nwrong)),
                            rule_correct=dict(completions=int(nright), model_errors=int(right),
                                              error_percent=percent(right, nright)),
                            error_difference_pp=delta))
    return results


def label_diagnostics(cases, observed):
    label_mix = []
    full_history = []
    strata = {row["pair_id"]: row["boundary_type"] for row in cases}
    require(len(strata) == 384, "Expected 384 matched main pairs")
    bootstrap = ClusterBootstrap(strata)
    for model, mode in product(MODELS, ("off", "on")):
        tally = Counter()
        passes = []
        valid_by_pair = {pair: [0, 0] for pair in strata}
        for seed in SEEDS:
            obs = observed[Condition("main", model, mode, seed, 1536)]
            passes.append(sum(main_study.history_passes(cases, obs).values()))
            for row, answer in zip(cases, obs, strict=True):
                tally["all"] += 1
                tally["gold_short_all"] += row["gold"] == "Short"
                if answer.status == "valid":
                    # The verifier recognizes exactly two labels, so the other label is determined.
                    short = (row["gold"] == "Short") == answer.correct
                    last = row["updated_preference"] if row["order"] == "chronological" else row["standing_preference"]
                    cell = valid_by_pair[row["pair_id"]]
                    cell[0] += int(short) - int(row["gold"] == "Short")
                    cell[1] += 1
                    tally["valid"] += 1
                    tally["gold_short_valid"] += row["gold"] == "Short"
                    tally["short_valid"] += short
                    tally["last_valid"] += short == (last == "Short")
                    tally["temporary_valid"] += short == (row["updated_preference"] == "Short")
        require(tally["all"] == 27648 and 2*tally["gold_short_all"] == tally["all"], "Unbalanced main gold")
        (difference, valid), draws = bootstrap.totals(valid_by_pair)
        require(valid == tally["valid"], "Mismatch in valid label coverage")
        gap = interval(100*difference/valid, 100*draws[:, 0]/draws[:, 1])
        label_mix.append(dict(model=model, mode=mode, counts=dict(tally),
                              short_minus_gold_among_valid_pp=gap, valid_percent=percent(tally["valid"], tally["all"]),
                              short_percent_of_valid=percent(tally["short_valid"], tally["valid"]),
                              gold_short_percent_of_valid=percent(tally["gold_short_valid"], tally["valid"]),
                              last_displayed_percent_of_valid=percent(tally["last_valid"], tally["valid"]),
                              temporary_percent_of_valid=percent(tally["temporary_valid"], tally["valid"])))
        full_history.append(dict(model=model, mode=mode, histories=768, passes_by_seed=passes,
                                 percent_range=[percent(min(passes), 768), percent(max(passes), 768)]))
    return label_mix, full_history


def main_diagnostics(root):
    root = root.resolve()
    freeze = main_study.verify_freeze(root)
    fixtures = main_study.load_fixtures(root)
    observed, _, missing, invalid, total = main_study.collect(root, main_study.load_plan(root), fixtures, freeze)
    require(not missing and not invalid and total == main_study.EXPECTED_GENERATIONS,
            f"Incomplete main replay: {missing[:1]}, {invalid[:1]}, {total} completions")

    label_mix, full_history = label_diagnostics(fixtures["main"], observed)
    field = fixtures["component"]
    controls = []
    for model in FOCAL:
        for suite, group in (("component", "month"), ("component", "year"), ("inclusion", "original_final_day")):
            strata = {r["history_id"]: r.get("inclusion_stratum") if suite == "inclusion" else r["date_format"]
                      for r in fixtures[suite] if suite == "inclusion" or r["component"] == group}
            require(len(strata) == (96 if suite == "inclusion" else 128), "Incorrect control size")
            outcomes = [main_study.history_passes(fixtures[suite], observed[Condition(suite, model, "on", s, 1536)])
                        for s in SEEDS]
            controls.append(dict(model=model, control=group, **history_rates(ClusterBootstrap(strata), outcomes)))
    status = fixtures["status"]
    require(len({r["pair_id"] for r in status}) == len({r["source_history_id"] for r in status}) == 64,
            "Status control has repeated source pairs")
    bootstrap = ClusterBootstrap({r["history_id"]: r["boundary_type"] for r in status})
    cue_effects = []
    for model, mode in product(FOCAL, ("off", "on")):
        pairs = [main_study.status_control(status, observed[Condition("status", model, mode, seed, 1536)],
                                           fixtures["main"], observed[Condition("main", model, mode, seed, 1536)])
                 for seed in SEEDS]
        without_cue, with_cue = zip(*pairs)
        deltas = {h: sum(cued[h] - uncued[h] for uncued, cued in pairs) for h in bootstrap.histories}
        diff, draws = bootstrap.totals(deltas)
        n = 64 * len(SEEDS)
        cue_effects.append(dict(model=model, mode=mode, uncued=history_rates(bootstrap, without_cue),
                                cued=history_rates(bootstrap, with_cue),
                                cued_minus_uncued_pp=interval(100*diff/n, 100*draws/n)))
    alignment = component_alignment(field, observed, "year") + component_alignment(field, observed, "month")
    middle_query = component_alignment(field, observed, "year", query_variant="q2")
    return dict(full_history=full_history, label_mix=label_mix, full_history_control_rates=controls,
                matched_status_cue=cue_effects, shortcut_alignment=alignment,
                year_shortcut_alignment_middle_query=middle_query)


def wording_diagnostics(root):
    cases, observed, _, _ = wording_study.verify(root, prior=None)
    strata = {r["history_id"]: r["inclusion_stratum"] for r in cases}
    bootstrap = ClusterBootstrap(strata)
    expressions = wording_study.FAMILIES
    meanings = wording_study.MEANINGS
    results = {}
    for model in FOCAL:
        observations = cutoff_observations(cases, observed, model)
        by_form = []
        # Columns: correct, valid, invalid, total, for each wording; aggregate within history first.
        totals = {h: [] for h in strata}
        for form in expressions:
            for h in strata:
                cell = [answer for seed, meaning in product(SEEDS, meanings)
                        for answer in observations[h, seed, form, meaning]]
                valid = sum(v.status == "valid" for v in cell)
                totals[h].extend([sum(v.correct for v in cell), valid, len(cell)-valid, len(cell)])
            for meaning in meanings:
                raw = [v for h, seed in product(strata, SEEDS) for v in observations[h, seed, form, meaning]]
                counts = error_counts(raw)
                correct, wrong, n = counts["correct"], counts["wrong_label"], counts["total"]
                other_invalid = n-correct-wrong-counts["truncated"]
                require(n == 576, "Unexpected cutoff prompt denominator")
                by_form.append(dict(form=form, meaning=meaning, **counts, other_invalid=other_invalid,
                                    correct_percent=percent(correct, n), valid_wrong_percent=percent(wrong, n),
                                    truncated_percent=percent(counts["truncated"], n),
                                    other_invalid_percent=percent(other_invalid, n),
                                    invalid_percent=percent(n-correct-wrong, n),
                                    accuracy_among_valid_percent=percent(correct, correct+wrong)))
        overall, replicates = bootstrap.totals(totals)

        def wording_ratios(columns):
            a, av, ai, an, b, bv, bi, bn = columns
            return dict(accuracy_among_valid_attached_minus_sentence_pp=100*(a/av-b/bv),
                        invalid_rate_sentence_minus_attached_pp=100*(bi/bn-ai/an))

        pooled = wording_ratios(overall)
        ratio_draws = wording_ratios(replicates.T)
        ratios = {name: interval(value, ratio_draws[name]) for name, value in pooled.items()}

        deltas = {}
        endpoints = []
        for endpoint in (*meanings, "both_meanings"):
            required = meanings if endpoint == "both_meanings" else (endpoint,)
            counts, deltas[endpoint] = cutoff_passes(observations, strata, required)
            endpoints.append(dict(endpoint=endpoint, required_correct=len(required)*2, histories=len(strata),
                                  history_seed_evaluations=len(strata)*len(SEEDS), attached_passes=counts["attached"],
                                  sentence_passes=counts["sentence"],
                                  attached_minus_sentence_pp=report_interval(*paired_effect(strata, deltas[endpoint]))))
        interaction = {h: deltas["inclusive"][h] - deltas["exclusive"][h] for h in strata}
        results[model] = dict(cutoff_prompt_diagnostics=by_form, pooled_prompt_diagnostics=ratios, endpoints=endpoints,
                              inclusive_minus_exclusive_effect_pp=report_interval(*paired_effect(strata, interaction)))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("main", type=Path, help="extracted main-study archive")
    parser.add_argument("wording", type=Path, help="extracted fresh wording archive")
    parser.add_argument("--write", type=Path, help="write JSON here instead of standard output")
    args = parser.parse_args()
    result = dict(
        methods=dict(seeds=list(SEEDS), bootstrap_draws=DRAWS, bootstrap_seed=SAMPLING_SEED,
                     endpoints="95% percentile intervals, order statistics 500 and 19500. Pointwise, conditional on the three seeds. If every observed history is zero the empirical percentile interval collapses; it is not an upper confidence bound for unobserved histories.",
                     unit="Resample histories retaining all variants, seeds and paired conditions. Counts of completions include repeated seeds.",
                     strata="Field edits: date format within each field. Original and fresh cutoff tests: three date strata. Status: four source calendar strata. Label mix: the 384 ordinary/rollover pairs within four calendar strata.",
                     bootstrap_rng="Direct history resampling with NumPy PCG64. Wording pass contrasts use the original Python Random frequency-weighted history bootstrap.",
                     interpretation="Exploratory diagnostics. The fresh 4B all-four cutoff contrast was fixed in the wording protocol; 8B is its planned replication.",
                     label_mix="In valid-answer percentages the denominator includes only recognized labels; gold_short_valid uses the same subset.",
                     alignment="Model error (including invalid) where the named rule is wrong minus where it is right. Each group has 768 prompts across all three query dates or 256 at the middle query, each evaluated at three seeds.",
                     wording="A meaning-specific pass requires both note orders. A joint pass requires both meanings in both orders. Form-specific validity may select different cases."),
        main=main_diagnostics(args.main), wording=wording_diagnostics(args.wording))
    rendered = json.dumps(result, indent=2, allow_nan=False) + "\n"
    if args.write:
        args.write.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
