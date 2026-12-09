import argparse
from collections import Counter, defaultdict
import hashlib
from itertools import product
import json
import math
from pathlib import Path

import random

from .paths import PILOT, OUTPUT, prediction_directory
from .generate import LENGTHS as VALUES, ORDERS, PHASES, SCOPES
from preference_expiry.runtime.protocols import PROTOCOLS as RUN_PROTOCOLS


PROTOCOLS = tuple(protocol.name for protocol in RUN_PROTOCOLS)
SCOPE_PHASES = tuple(product(SCOPES, PHASES))
CELLS = tuple(product(SCOPES, PHASES, ORDERS))
BOOTSTRAP_SEED = 886

# Accuracy differences are measured from the first protocol to the second.
COMPARISONS = (
    ("letter_a_short_a_first", "letter_a_detailed_a_first"),
    ("word_short_first", "word_detailed_first"),
    ("letter_a_short_a_first", "letter_list_word_answer"),
    ("letter_list_word_answer", "word_short_first"),
    ("word_short_first", "word_no_list"),
    ("word_no_list", "word_sampled"),
    ("word_sampled", "word_thinking"),
    ("letter_a_short_a_first", "logits_a_short"),
    ("letter_a_detailed_a_first", "logits_a_detailed"),
    ("word_no_list", "logits_words"),
)


def file_sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_jsonl(path):
    rows = {}
    for number, line in enumerate(path.read_text(encoding="utf-8").split("\n"), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as error:
            raise ValueError(f"{path} line {number}: {error.msg}") from error
        if not isinstance(row, dict):
            raise ValueError(f"{path} line {number}: expected a JSON object")
        prompt_id = row.get("prompt_id")
        if not isinstance(prompt_id, str) or not prompt_id or prompt_id in rows:
            raise ValueError(f"{path} line {number}: missing or duplicate prompt_id {prompt_id}")
        rows[prompt_id] = row
    return rows


def validate_cases(cases):
    histories = defaultdict(dict)
    for prompt_id, case in cases.items():
        history_id = case.get("history_id")
        if not isinstance(history_id, str) or not history_id or case.get("gold") not in VALUES:
            raise ValueError(f"{prompt_id}: missing history_id or invalid gold answer")
        if case.get("kind") == "control":
            continue
        cell = case.get("scope"), case.get("phase"), case.get("order")
        if case.get("kind") != "temporal" or cell not in CELLS:
            raise ValueError(f"{prompt_id}: invalid case kind or temporal cell")
        if cell in histories[history_id]:
            raise ValueError(f"{history_id}: duplicate cell {cell}")
        histories[history_id][cell] = prompt_id

    if not histories:
        raise ValueError("The dataset contains no temporal histories")
    for history_id, cells in histories.items():
        missing = set(CELLS) - cells.keys()
        if missing:
            raise ValueError(f"{history_id}: missing design cells {sorted(missing)}")
        standing = cases[cells["temporary", "before", "chronological"]]["gold"]
        updated = cases[cells["lasting", "during", "chronological"]]["gold"]
        if standing == updated:
            raise ValueError(f"{history_id}: the standing and updated values must differ")

        for (scope, phase, order), prompt_id in cells.items():
            case = cases[prompt_id]
            recency = standing if phase == "before" else updated
            gold = standing if (scope, phase) == ("temporary", "after") else recency
            if case["gold"] != gold or case.get("latest_ignoring_expiry") != recency:
                raise ValueError(f"{prompt_id}: inconsistent gold or recency prediction")
            question = cases[cells["temporary", phase, "chronological"]].get("question")
            if case.get("question") != question:
                raise ValueError(f"{prompt_id}: question differs across scope or order")
            if order == "reversed":
                notes = cases[cells[scope, phase, "chronological"]].get("notes")
                if not isinstance(notes, list) or len(notes) != 2 or notes[::-1] != case.get("notes"):
                    raise ValueError(f"{prompt_id}: reversal must only change record order")
    return histories


def load_protocol_metadata(path, dataset_sha256, protocol):
    metadata = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(metadata, dict) or metadata.get("protocol") != protocol:
        raise ValueError(f"{path}: does not identify protocol {protocol}")
    if metadata.get("dataset_sha256") != dataset_sha256:
        raise ValueError(f"{path}: dataset hash does not match data/cases.jsonl")
    revision = metadata.get("model_revision")
    if not isinstance(revision, str) or not revision:
        raise ValueError(f"{path}: missing model revision")
    return revision


def load_predictions(path, cases, partial):
    rows = read_jsonl(path)
    extras = rows.keys() - cases.keys()
    if extras:
        raise ValueError(f"{path}: unknown prompt IDs including {sorted(extras)[:5]}")
    missing = cases.keys() - rows.keys()
    if missing and not partial:
        raise ValueError(f"{path}: missing {len(missing)} predictions, including {sorted(missing)[:5]}")
    for prompt_id, row in rows.items():
        status = row.get("status")
        if not isinstance(status, str) or not status or (status == "valid" and row.get("prediction") not in VALUES):
            raise ValueError(f"{path}, {prompt_id}: invalid status or semantic prediction")
    return rows


def proportion(count, n):
    return {"count": count, "n": n, "rate": count / n if n else None}


def wilson(count, n):
    if not n:
        return None
    z = 1.959963984540054
    rate = count / n
    denominator = 1 + z**2 / n
    center = (rate + z**2 / (2 * n)) / denominator
    margin = z * math.sqrt(rate * (1 - rate) / n + z**2 / (4 * n**2)) / denominator
    return [max(0.0, center - margin), min(1.0, center + margin)]


def valid(row):
    return row["status"] == "valid"


def correct(case, row):
    return valid(row) and row["prediction"] == case["gold"]


def score_group(cases, rows, prompt_ids):
    observed = [(cases[key], rows[key]) for key in prompt_ids if key in rows]
    valid_rows = [row for _, row in observed if valid(row)]
    selections = Counter(row["prediction"] for row in valid_rows)
    choices = Counter(row["choice"] for row in valid_rows if row.get("choice") in ("A", "B", "1", "2", *VALUES))
    slots = Counter(row["slot"] for row in valid_rows if row.get("slot") in (0, 1))
    wins = sum(correct(case, row) for case, row in observed)
    return {
        "expected": len(prompt_ids),
        "missing": len(prompt_ids) - len(observed),
        "strict_accuracy": proportion(wins, len(observed)),
        "valid_accuracy": proportion(wins, len(valid_rows)),
        "invalid": len(observed) - len(valid_rows),
        "status_counts": dict(Counter(row["status"] for _, row in observed)),
        "semantic_choice_counts": {value: selections[value] for value in VALUES},
        "chosen_response_counts": dict(choices),
        "chosen_slot_counts": {str(slot): slots[slot] for slot in sorted(slots)},
    }


def post_window_ids(cells):
    return [cells[scope, "after", order] for scope, order in product(SCOPES, ORDERS)]


def post_history_pass(cases, rows, histories):
    observed = passes = 0
    for cells in histories.values():
        after_ids = post_window_ids(cells)
        if all(prompt_id in rows for prompt_id in after_ids):
            observed += 1
            passes += all(correct(cases[prompt_id], rows[prompt_id]) for prompt_id in after_ids)
    return {
        **proportion(passes, observed),
        "expected_histories": len(histories),
        "missing_histories": len(histories) - observed,
        "wilson_95_ci": wilson(passes, observed),
    }


def clustered_bootstrap(grouped_values, repetitions):
    if not grouped_values:
        return None
    # Resample whole histories so paired prompts stay together.
    blocks = [(sum(values), len(values)) for _, values in sorted(grouped_values.items())]
    rng = random.Random(BOOTSTRAP_SEED)
    estimates = []
    for _ in range(repetitions):
        sample = rng.choices(blocks, k=len(blocks))
        estimates.append(sum(total for total, _ in sample) / sum(count for _, count in sample))
    estimates.sort()
    last = len(estimates) - 1
    return [estimates[math.floor(0.025 * last)], estimates[math.ceil(0.975 * last)]]


def compare_pairs(pairs, expected_count):
    correctness = Counter()
    validity = Counter()
    history_flips = defaultdict(list)
    history_deltas = defaultdict(list)
    for first_case, second_case, first, second in pairs:
        history_id = first_case["history_id"]
        first_correct, second_correct = correct(first_case, first), correct(second_case, second)
        first_valid, second_valid = valid(first), valid(second)
        correctness[first_correct, second_correct] += 1
        validity[first_valid, second_valid] += 1
        history_deltas[history_id].append(int(second_correct) - int(first_correct))
        if first_valid and second_valid:
            history_flips[history_id].append(first["prediction"] != second["prediction"])
    report = {
        "expected_pairs": expected_count,
        "observed_pairs": len(pairs),
        "semantic_flips_among_valid": proportion(
            sum(map(sum, history_flips.values())), sum(map(len, history_flips.values()))
        ),
        "valid_to_invalid": validity[True, False],
        "invalid_to_valid": validity[False, True],
        "both_invalid": validity[False, False],
    }
    return report, correctness, history_flips, history_deltas


def order_comparison(cases, rows, histories, repetitions):
    pairs = []
    for cells in histories.values():
        for scope, phase in SCOPE_PHASES:
            original, reverse = (cells[scope, phase, order] for order in ORDERS)
            if original in rows and reverse in rows:
                pairs.append((cases[original], cases[reverse], rows[original], rows[reverse]))
    expected = len(histories) * len(SCOPE_PHASES)
    report, correctness, flips, _ = compare_pairs(pairs, expected)
    report["semantic_flips_among_valid"]["cluster_bootstrap_95_ci"] = clustered_bootstrap(flips, repetitions)
    return {
        **report,
        "correct_to_wrong": correctness[True, False],
        "wrong_to_correct": correctness[False, True],
    }


def group_ids(cases, **criteria):
    return [prompt_id for prompt_id, case in cases.items()
            if all(case.get(field) == value for field, value in criteria.items())]


def analyze_protocol(cases, rows, histories, repetitions):
    def score(kind="temporal", **criteria):
        return score_group(cases, rows, group_ids(cases, kind=kind, **criteria))

    def score_cells(fields, cells):
        return {"/".join(cell): score(**dict(zip(fields, cell))) for cell in cells}

    return {
        "coverage": proportion(len(rows), len(cases)),
        "temporal": score(),
        "controls": score(kind="control"),
        "by_scope_phase": score_cells(("scope", "phase"), SCOPE_PHASES),
        "by_scope_phase_order": score_cells(("scope", "phase", "order"), CELLS),
        "by_gold": {value: score(gold=value) for value in VALUES},
        "post_history_pass": post_history_pass(cases, rows, histories),
        "record_order": order_comparison(cases, rows, histories, repetitions),
    }


def paired_comparison(cases, reference, comparison, repetitions):
    temporal_ids = group_ids(cases, kind="temporal")
    pairs = [
        (cases[prompt_id], cases[prompt_id], reference[prompt_id], comparison[prompt_id])
        for prompt_id in temporal_ids if prompt_id in reference and prompt_id in comparison
    ]
    report, outcomes, _, deltas = compare_pairs(pairs, len(temporal_ids))
    losses, gains = outcomes[True, False], outcomes[False, True]
    return {
        **report,
        "both_correct": outcomes[True, True],
        "reference_only_correct": losses,
        "comparison_only_correct": gains,
        "neither_correct": outcomes[False, False],
        "strict_accuracy_delta": (gains - losses) / len(pairs) if pairs else None,
        "cluster_bootstrap_95_ci": clustered_bootstrap(deltas, repetitions),
    }


def compare_protocols(cases, predictions, repetitions):
    comparisons = {
        f"{first} → {second}": paired_comparison(cases, predictions[first], predictions[second], repetitions)
        for first, second in COMPARISONS if first in predictions and second in predictions
    }

    short_first, detailed_first = PROTOCOLS[:2]
    numeric = "number_labels"
    if all(name in predictions for name in (short_first, detailed_first, numeric)):
        letters = {}
        for prompt_id, case in cases.items():
            # Use the letter layout whose words appear in the same order.
            layout = predictions[short_first if case.get("balance") == 0 else detailed_first]
            if prompt_id in layout:
                letters[prompt_id] = layout[prompt_id]
        comparisons[f"matched letter position → {numeric}"] = paired_comparison(
            cases, letters, predictions[numeric], repetitions
        )
    return comparisons


def letter_position_contrasts(cases, predictions, repetitions):
    if any(protocol not in predictions for protocol in PROTOCOLS[:4]):
        return None
    layouts = [predictions[protocol] for protocol in PROTOCOLS[:4]]
    label_deltas, position_deltas = defaultdict(list), defaultdict(list)
    temporal_ids = group_ids(cases, kind="temporal")
    observed = valid_count = 0
    for prompt_id in temporal_ids:
        if not all(prompt_id in layout for layout in layouts):
            continue
        observed += 1
        rows = [layout[prompt_id] for layout in layouts]
        if not all(valid(row) for row in rows):
            continue
        valid_count += 1
        # A/B denotes the label for Short, and 1/2 denotes its line.
        a1, b2, a2, b1 = [int(row["prediction"] == "Short") for row in rows]
        history_id = cases[prompt_id]["history_id"]
        label_deltas[history_id].append((a1 - b1 + a2 - b2) / 2)
        position_deltas[history_id].append((a1 - a2 + b1 - b2) / 2)

    report = {
        "expected_quartets": len(temporal_ids),
        "observed_quartets": observed,
        "all_valid_quartets": valid_count,
    }
    for name, deltas in (
        ("short_choice_when_labeled_a_minus_b", label_deltas),
        ("short_choice_when_first_minus_second", position_deltas),
    ):
        report[name] = {
            "delta": sum(map(sum, deltas.values())) / valid_count if valid_count else None,
            "cluster_bootstrap_95_ci": clustered_bootstrap(deltas, repetitions),
        }
    return report


def rate_text(result):
    if result["rate"] is None:
        return "n/a"
    return f'{result["count"]}/{result["n"]} ({result["rate"]:.1%})'


def ci_text(interval):
    return "n/a" if interval is None else f"{interval[0]:.1%} to {interval[1]:.1%}"


def signed_text(value):
    return "n/a" if value is None else f"{value * 100:+.1f} pp"


def table(columns, rows):
    lines = ["| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
    lines.extend("| " + " | ".join(map(str, row)) + " |" for row in rows)
    return lines


def summary_text(report):
    def markdown_table(headers, rows):
        return "\n".join(table(headers.split(" | "), rows))

    overview, phases = [], []
    phase_keys = ["/".join(cell) for cell in SCOPE_PHASES]
    protocols = {**report["protocols"], **report["baselines"]}
    for name, stats in protocols.items():
        temporal, post = stats["temporal"], stats["post_history_pass"]
        overview.append([
            name, rate_text(stats["coverage"]), rate_text(temporal["strict_accuracy"]),
            temporal["invalid"], rate_text(stats["controls"]["strict_accuracy"]), rate_text(post),
            ci_text(post["wilson_95_ci"]), rate_text(stats["record_order"]["semantic_flips_among_valid"]),
        ])
        phases.append([name] + [
            rate_text(stats["by_scope_phase"][phase]["strict_accuracy"]) for phase in phase_keys
        ])
    pairs = [[
        name, stats["observed_pairs"], stats["reference_only_correct"],
        stats["comparison_only_correct"], signed_text(stats["strict_accuracy_delta"]),
        ci_text(stats["cluster_bootstrap_95_ci"]), rate_text(stats["semantic_flips_among_valid"]),
    ] for name, stats in report["paired_protocols"].items()]

    sections = [
        f'# Protocol pilot {report["run_id"]}',
        f'{report["temporal_histories"]} temporal histories, {report["temporal_prompts"]} temporal '
        f'prompts and {report["control_prompts"]} controls.',
        "Accuracy counts an invalid response as incorrect. Missing predictions are listed separately. "
        "The post-window rate uses histories with all four predictions present. "
        "The order-flip rate uses pairs with two valid responses.",
        markdown_table("Protocol | Coverage | Temporal accuracy | Invalid temporal | Control accuracy | "
                       "Post-window history pass | 95% Wilson interval | Record-order flips", overview),
    ]
    missing = report["missing_protocols"]
    if missing:
        sections += ["Protocols with no file yet", "\n".join(f"- {name}" for name in missing)]
    phase_columns = "Protocol | " + " | ".join(" ".join(cell) for cell in SCOPE_PHASES)
    sections += [
        "## Temporal accuracy by scope and phase", markdown_table(phase_columns, phases),
        "## Paired protocol comparisons",
        "Accuracy change is comparison minus reference. Intervals resample complete history IDs.",
        markdown_table("Reference → comparison | Paired rows | Reference only correct | Comparison only correct | "
                       "Accuracy change | 95% interval | Semantic flips", pairs),
    ]
    contrasts = report["letter_position_contrasts"]
    if contrasts is not None:
        sections += [
            "## Answer label and line position",
            f'{contrasts["all_valid_quartets"]}/{contrasts["observed_quartets"]} observed layout '
            f'quartets had four valid outputs ({contrasts["expected_quartets"]} expected).',
        ]
        effects = []
        for label, key in (
            ("labeled A versus B", "short_choice_when_labeled_a_minus_b"),
            ("listed first versus second", "short_choice_when_first_minus_second"),
        ):
            effect = contrasts[key]
            effects.append(f'- Change in Short selection when {label} {signed_text(effect["delta"])} '
                           f'({ci_text(effect["cluster_bootstrap_95_ci"])}).')
        sections.append("\n".join(effects))
    return "\n\n".join(sections) + "\n"


def recency_predictions(cases):
    return {key: {"prediction": row["latest_ignoring_expiry"], "status": "valid"}
            for key, row in cases.items()}


def analyze_run(run_id, partial, repetitions):
    dataset = PILOT / "data/cases.jsonl"
    run = prediction_directory(run_id)
    if not run.is_dir():
        raise ValueError(f"Run directory does not exist: {run}")
    dataset_hash = file_sha256(dataset)
    cases = read_jsonl(dataset)
    histories = validate_cases(cases)
    predictions, revisions, missing = {}, set(), []
    for protocol in PROTOCOLS:
        path = run / f"{protocol}.jsonl"
        if partial and not path.exists():
            missing.append(protocol)
            continue
        metadata = path.with_suffix(".meta.json")
        revisions.add(load_protocol_metadata(metadata, dataset_hash, protocol))
        predictions[protocol] = load_predictions(path, cases, partial)
    if not predictions:
        raise ValueError(f"{run}: no protocol prediction files")
    if len(revisions) > 1:
        raise ValueError(f"{run}: protocols use different checkpoint revisions")

    temporal = {prompt_id: case for prompt_id, case in cases.items() if case["kind"] == "temporal"}
    recency = recency_predictions(temporal)
    return {
        "run_id": run_id,
        "dataset": str(dataset.relative_to(PILOT)),
        "dataset_sha256": dataset_hash,
        "model_revision": next(iter(revisions)),
        "bootstrap_repetitions": repetitions,
        "bootstrap_seed": BOOTSTRAP_SEED,
        "temporal_histories": len(histories),
        "temporal_prompts": len(temporal),
        "control_prompts": len(cases) - len(temporal),
        "missing_protocols": missing,
        "complete": not missing and all(len(rows) == len(cases) for rows in predictions.values()),
        "protocols": {
            name: analyze_protocol(cases, rows, histories, repetitions) for name, rows in predictions.items()
        },
        "baselines": {"latest_ignoring_expiry": analyze_protocol(temporal, recency, histories, repetitions)},
        "paired_protocols": compare_protocols(cases, predictions, repetitions),
        "paired_against_recency": {
            name: paired_comparison(cases, recency, rows, repetitions) for name, rows in predictions.items()
        },
        "letter_position_contrasts": letter_position_contrasts(cases, predictions, repetitions),
    }


def write_report_files(json_path, markdown_path, report, markdown, mode, *, ensure_ascii=False):
    json_path.parent.mkdir(parents=True, exist_ok=True)
    with json_path.open(mode, encoding="utf-8") as file:
        file.write(json.dumps(report, ensure_ascii=ensure_ascii, indent=2) + "\n")
    with markdown_path.open(mode, encoding="utf-8") as file:
        file.write(markdown)


def write_run_report(report, output):
    output.mkdir(parents=True, exist_ok=True)
    suffix = "" if report["complete"] else ".partial"
    json_path = output / f"analysis{suffix}.json"
    markdown_path = output / f"summary{suffix}.md"
    if json_path.exists() or markdown_path.exists():
        raise FileExistsError(f"Report already exists under {output}. Choose a fresh directory.")
    summary = summary_text(report)
    write_report_files(json_path, markdown_path, report, summary, "x")
    return summary


def main():
    parser = argparse.ArgumentParser(description="Analyze paired temporal preference protocol runs.")
    parser.add_argument("run_id")
    parser.add_argument("--output", type=Path, help="fresh report directory (default: reproduced/pilot/RUN_ID)")
    parser.add_argument("--partial", action="store_true", help="Allow missing protocol files or rows.")
    parser.add_argument("--bootstrap-repetitions", type=int, default=2000)
    args = parser.parse_args()
    if not args.run_id or Path(args.run_id).name != args.run_id or args.run_id in (".", ".."):
        parser.error("run_id must be one directory name")
    if args.bootstrap_repetitions < 1:
        parser.error("--bootstrap-repetitions must be positive")
    try:
        report = analyze_run(args.run_id, args.partial, args.bootstrap_repetitions)
    except (ValueError, OSError) as error:
        parser.error(str(error))

    output = args.output or OUTPUT / args.run_id
    try:
        print(write_run_report(report, output), end="")
    except OSError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
