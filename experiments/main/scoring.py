"""Score verified observations by prompt, history, matched pair and decoding seed."""
from collections import Counter, defaultdict
import math
import random
import statistics

from experiments.main import SEEDS
from preference_expiry.runtime.verification import MODELS, require


ANSWER_STATUSES = ("valid", "malformed_answer", "empty_answer", "missing_thinking_end", "thinking_truncated")


def wilson(passes, count):
    proportion = passes / count
    z = 1.959963984540054
    denominator = 1 + z * z / count
    center = (proportion + z * z / (2 * count)) / denominator
    half = z * math.sqrt(proportion * (1 - proportion) / count + z * z / (4 * count * count)) / denominator
    return max(0.0, center - half), min(1.0, center + half)


def endpoint(case, name):
    if name == "all":
        return True
    target = case["phase"] == "on_expiry" if "query_variant" not in case else case["query_variant"] == "q2"
    return target if name == "target" else not target


def endpoints_for(suite):
    # Status cues were tested only at the middle query.
    return ("all",) if suite == "status" else ("all", "target", "flanks")


def history_passes(cases, observations, name="all", credit_invalid=False):
    """A history passes an endpoint when every selected prompt is correct."""
    outcomes = {}
    for case, observation in zip(cases, observations):
        if endpoint(case, name):
            history = case["history_id"]
            correct = observation.correct or (credit_invalid and observation.status != "valid")
            outcomes[history] = outcomes.get(history, True) and correct
    return outcomes


def score_group(condition, cases, observations, group, value, name):
    selected = [(case, obs) for case, obs in zip(cases, observations) if endpoint(case, name)]
    selected_cases, selected_obs = zip(*selected)
    histories = history_passes(selected_cases, selected_obs)
    passes, size = sum(histories.values()), len(histories)
    interval = wilson(passes, size)
    status_counts = Counter(row.status for row in selected_obs)
    prompt_correct = sum(row.correct for row in selected_obs)
    return dict(condition._asdict(), group=group, value=value, endpoint=name, prompts=len(selected_obs),
                prompt_correct=prompt_correct, prompt_accuracy=prompt_correct / len(selected_obs),
                histories=size, history_passes=passes, history_rate=passes / size, ci_low=interval[0], ci_high=interval[1],
                passes_if_all_invalid_credited=sum(history_passes(selected_cases, selected_obs, credit_invalid=True).values()),
                **{status: status_counts[status] for status in ANSWER_STATUSES},
                reached_cap=sum(row.limit for row in selected_obs),
                median_generated_tokens=statistics.median(row.tokens for row in selected_obs))


def breakdowns(condition, cases, observations):
    endpoints = endpoints_for(condition.suite)
    for name in endpoints:
        yield score_group(condition, cases, observations, "all", "all", name)
    axes = (
        ("arm",), ("arm", "boundary_type"), ("component",), ("balance",), ("block",), ("template_id",),
        ("order",), ("phase",), ("query_variant",), ("query_variant", "expiry_variant"),
        ("query_variant", "semantics"), ("date_format",), ("boundary_type",), ("supplied_status",),
        ("inclusion_stratum",), ("cue_pattern",), ("component", "cue_pattern"),
        ("q2_lower_direction",), ("query_variant", "lower_order_cue"),
    )
    for axis in axes:
        subsets = defaultdict(list)
        for case, obs in zip(cases, observations):
            if all(field in case for field in axis):
                subsets[tuple(str(case[field]) for field in axis)].append((case, obs))
        split_endpoints = axis in {("arm",), ("component",), ("inclusion_stratum",), ("component", "cue_pattern")}
        for value, rows in sorted(subsets.items()):
            group_cases, group_obs = zip(*rows)
            for name in (endpoints if split_endpoints else ("all",)):
                yield score_group(condition, group_cases, group_obs, "/".join(axis), "/".join(value), name)


def paired_row(comparison, condition, name, left, right, detail="all"):
    """Estimate a right-minus-left pass rate and a percentile interval over matched histories."""
    require(left.keys() == right.keys() and left, f"Unmatched cases for {comparison} {condition}")
    differences = Counter(int(right[key]) - int(left[key]) for key in left)
    size = len(left)
    estimate = (differences[1] - differences[-1]) / size
    if len(differences) == 1:
        low = high = estimate
    else:
        generator = random.Random(886)
        population = tuple(sorted(differences))
        weights = tuple(differences[value] for value in population)
        draws = sorted(sum(generator.choices(population, weights, k=size)) / size for _ in range(2000))
        low, high = draws[49], draws[1949]
    return dict(condition._asdict(), comparison=comparison, endpoint=name, detail=detail,
                histories=size, left_passes=sum(left.values()), right_passes=sum(right.values()),
                both=sum(left[key] and right[key] for key in left), left_only=differences[-1],
                right_only=differences[1], right_minus_left=estimate, ci_low=low, ci_high=high)


def matched_arms(cases, histories):
    arms = defaultdict(dict)
    for case in cases:
        arm, pair, history = case["arm"], case["pair_id"], case["history_id"]
        require(arm in {"calendar", "within"}, f"Unknown matched fixture arm {arm}")
        previous = arms[arm].setdefault(pair, history)
        require(previous == history, f"Pair {pair} has multiple histories in {arm} arm")
    return {arm: {pair: histories[history] for pair, history in pairs.items()} for arm, pairs in arms.items()}


def status_control(cases, observations, source_cases, source_obs):
    """Pair the four status-cued responses with their original middle-query responses."""
    reference = {case["prompt_id"]: (case, obs) for case, obs in zip(source_cases, source_obs)}
    matched = []
    for case in cases:
        source_case, obs = reference[case["source_prompt_id"]]
        require(source_case["history_id"] == case["source_history_id"] and source_case["query_variant"] == "q2"
                and source_case["gold"] == case["gold"], f"Source-main mismatch for {case['prompt_id']}")
        matched.append(obs)
    return history_passes(cases, matched), history_passes(cases, observations)


def inclusion_comparisons(condition, cases, observations):
    equality = [(case, obs) for case, obs in zip(cases, observations) if endpoint(case, "target")]
    strata = {case["inclusion_stratum"] for case, _ in equality}
    for stratum in ("all", *sorted(strata)):
        semantics = {}
        for rule in ("inclusive", "exclusive"):
            selected = [(case, obs) for case, obs in equality
                        if case["semantics"] == rule and (stratum == "all" or case["inclusion_stratum"] == stratum)]
            group_cases, group_obs = zip(*selected)
            semantics[rule] = history_passes(group_cases, group_obs)
        yield paired_row("exclusive minus inclusive accuracy on stated expiry", condition, "target",
                         semantics["inclusive"], semantics["exclusive"], stratum)


def _across_seed_rows(condition, outcomes):
    """Count histories that pass the same endpoint at every decoding seed."""
    seeds = SEEDS[:2] if condition.suite == "legacy" else SEEDS
    if condition.seed != seeds[0]:
        return
    conditions = [condition._replace(seed=seed) for seed in seeds]
    if any(trial not in outcomes for trial in conditions):
        return
    fields = condition._asdict()
    del fields["seed"]
    for name, histories in outcomes[condition].items():
        passes = [outcomes[trial][name] for trial in conditions]
        count = sum(all(trial[history] for trial in passes) for history in histories)
        size = len(histories)
        low, high = wilson(count, size)
        yield dict(fields, seeds=",".join(map(str, seeds)), endpoint=name,
                   histories=size, history_passes=count, history_rate=count / size, ci_low=low, ci_high=high)


def compare_conditions(verified, fixtures):
    """Compare matched interventions and report histories that pass across seeds."""
    outcomes = {}
    for condition, observations in verified.items():
        cases = fixtures[condition.suite]
        outcomes[condition] = {name: history_passes(cases, observations, name) for name in endpoints_for(condition.suite)}
    paired = []
    repeated = []
    for condition, endpoints in outcomes.items():
        cases = fixtures[condition.suite]
        counterpart = condition._replace(mode="off")
        if condition.mode == "on" and counterpart in outcomes:
            for name, passes in endpoints.items():
                paired.append(paired_row("thinking on minus off", condition, name, outcomes[counterpart][name], passes))
        if condition.suite == "main":
            strata = defaultdict(list)
            for case in cases:
                strata[case["boundary_type"]].append(case)
            for name, passes in endpoints.items():
                for stratum, subset in [("all", cases), *sorted(strata.items())]:
                    arms = matched_arms(subset, passes)
                    paired.append(paired_row("calendar minus within", condition, name, arms["within"], arms["calendar"], stratum))
        if condition.suite == "status":
            source = condition._replace(suite="main")
            if source in verified:
                base, control = status_control(cases, verified[condition], fixtures["main"], verified[source])
                paired.append(paired_row("supplied status minus original q2", condition, "all", base, control))
                for arm in ("calendar", "within"):
                    histories = {case["history_id"] for case in cases if case["arm"] == arm}
                    paired.append(paired_row("supplied status minus original q2", condition, "all",
                                             {key: base[key] for key in histories},
                                             {key: control[key] for key in histories}, arm))
        if condition.suite == "legacy" and condition.cap == 4096:
            original = condition._replace(cap=1536)
            for name, passes in endpoints.items():
                paired.append(paired_row("4096-token cap minus archived 1536-token cap", condition, name,
                                         outcomes[original][name], passes))
        if condition.suite == "inclusion":
            paired.extend(inclusion_comparisons(condition, cases, verified[condition]))
        if condition.suite != "legacy" and condition.model != MODELS[0]:
            smaller = condition._replace(model=MODELS[MODELS.index(condition.model) - 1])
            if smaller in outcomes:
                paired.append(paired_row("larger minus next smaller checkpoint", condition, "all",
                                         outcomes[smaller]["all"], endpoints["all"], detail=smaller.model))
        repeated.extend(_across_seed_rows(condition, outcomes))
    return paired, repeated
