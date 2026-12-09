"""Compare two complete runs of the same temporal-preference protocol pilot."""

import argparse
from collections import Counter, defaultdict
from itertools import product
import json
from pathlib import Path
import statistics

from .paths import PILOT, OUTPUT, prediction_directory
from .analyze import (
    BOOTSTRAP_SEED,
    ORDERS,
    PHASES,
    PROTOCOLS,
    SCOPES,
    ci_text,
    clustered_bootstrap,
    correct,
    file_sha256,
    group_ids,
    letter_position_contrasts,
    load_predictions,
    order_comparison,
    paired_comparison,
    post_history_pass,
    post_window_ids,
    proportion,
    rate_text,
    read_jsonl,
    score_group,
    signed_text,
    table,
    valid,
    validate_cases,
    write_report_files,
)


REFERENCE_MODEL = "Qwen/Qwen3-0.6B"
COMPARISON_MODEL = "Qwen/Qwen3-1.7B"
MODEL_FIELDS = ("model_id", "model_revision")
SIDES = ("reference", "comparison")
LIMITATIONS = (
    "These development-set results describe the recorded checkpoints. "
    "Sampled protocols use one response per prompt, so seed-to-seed variability is unmeasured. "
    "A zero-width bootstrap interval reflects the observed pairs."
)
REQUIRED_METADATA = set(MODEL_FIELDS) | {
    "protocol", "settings", "sampling", "dataset_sha256", "experiment_sha256",
    "seed", "batch_size", "dtype", "torch", "transformers", "expected_rows",
}


def read_metadata(path, **expected):
    metadata = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(metadata, dict):
        raise ValueError(f"{path}: expected a metadata object")
    missing = REQUIRED_METADATA - metadata.keys()
    if missing:
        raise ValueError(f"{path}: missing metadata fields {', '.join(sorted(missing))}")
    for key, value in expected.items():
        if metadata[key] != value:
            raise ValueError(f"{path}: unexpected {key}; expected {value}")
    if not isinstance(metadata["model_revision"], str) or not metadata["model_revision"]:
        raise ValueError(f"{path}: missing model revision")
    hashes = metadata["experiment_sha256"]
    if not isinstance(hashes, dict) or not {"run_protocol.py", "protocols.py", "grade.py"} <= hashes.keys():
        raise ValueError(f"{path}: missing experiment file fingerprints")
    return metadata


def read_matched_runs(models, cases, dataset_sha256):
    """Load complete runs with matching protocol and experiment settings."""
    locked = {}
    checkpoints = {}
    predictions = {}
    experiment = None
    for run, model_id in models.items():
        directory = prediction_directory(run)
        predictions[run] = {}
        for protocol in PROTOCOLS:
            path = directory / f"{protocol}.meta.json"
            metadata = read_metadata(
                path, protocol=protocol, model_id=model_id,
                dataset_sha256=dataset_sha256, expected_rows=len(cases),
            )
            checkpoint = {field: metadata.pop(field) for field in MODEL_FIELDS}
            if checkpoints.setdefault(run, checkpoint) != checkpoint:
                raise ValueError(f"{path}: protocols use multiple checkpoint revisions")
            fingerprint = metadata["experiment_sha256"]
            if experiment is not None and experiment != fingerprint:
                raise ValueError(f"{path}: experiment source fingerprints differ")
            experiment = fingerprint
            match = locked.setdefault(protocol, metadata)
            if metadata != match:
                differences = [
                    key for key in sorted(metadata.keys() | match.keys())
                    if key not in metadata or key not in match or metadata[key] != match[key]
                ]
                raise ValueError(f"{path}: metadata differs across runs in {', '.join(differences)}")
            predictions[run][protocol] = load_predictions(
                directory / f"{protocol}.jsonl", cases, partial=False
            )
    return predictions, checkpoints, locked


def read_study(models):
    return read_dataset(models, PILOT / "data/cases.jsonl")


def read_dataset(models, dataset):
    dataset_sha256 = file_sha256(dataset)
    cases = read_jsonl(dataset)
    histories = validate_cases(cases)
    predictions, checkpoints, metadata = read_matched_runs(models, cases, dataset_sha256)
    return cases, histories, predictions, checkpoints, metadata, dataset_sha256


def select_cases(cases, **criteria):
    return {prompt_id: cases[prompt_id] for prompt_id in group_ids(cases, **criteria)}


def scope_phase_groups(cases):
    return {
        f"{scope}/{phase}": select_cases(cases, scope=scope, phase=phase)
        for scope, phase in product(SCOPES, PHASES)
    }


def paired_binary(pairs, repetitions):
    transitions = Counter()
    deltas = defaultdict(list)
    for history_id, reference, comparison in pairs:
        transitions[reference, comparison] += 1
        deltas[history_id].append(int(comparison) - int(reference))
    n = sum(transitions.values())
    losses = transitions[True, False]
    gains = transitions[False, True]
    both = transitions[True, True]
    return {
        "reference": proportion(both + losses, n),
        "comparison": proportion(both + gains, n),
        "both": both,
        "reference_only": losses,
        "comparison_only": gains,
        "neither": transitions[False, False],
        "delta": (gains - losses) / n if n else None,
        "cluster_bootstrap_95_ci": clustered_bootstrap(deltas, repetitions),
    }


def paired_passes(cases, runs, groups, repetitions):
    pairs = []
    for history_id, ids in groups:
        off, on = [all(correct(cases[key], rows[key]) for key in ids) for rows in runs]
        pairs.append((history_id, off, on))
    return paired_binary(pairs, repetitions)


def compare_post(cases, reference, comparison, histories, repetitions):
    groups = ((history_id, post_window_ids(cells)) for history_id, cells in histories.items())
    stats = paired_passes(cases, (reference, comparison), groups, repetitions)
    stats["reference"] = post_history_pass(cases, reference, histories)
    stats["comparison"] = post_history_pass(cases, comparison, histories)
    return stats


SCOPE_PATTERNS = (
    "both_correct",
    "standing_in_both",
    "updated_in_both",
    "inverted",
    "any_invalid",
)


def scope_pattern(temporary, lasting, standing, updated):
    if not valid(temporary) or not valid(lasting):
        return "any_invalid"
    pair = temporary["prediction"], lasting["prediction"]
    if pair == (standing, updated):
        return "both_correct"
    if pair == (standing, standing):
        return "standing_in_both"
    if pair == (updated, updated):
        return "updated_in_both"
    return "inverted"


def scope_rates(counters, n):
    return {
        side: {pattern: proportion(counters[side][pattern], n) for pattern in SCOPE_PATTERNS}
        for side in SIDES
    }


def compare_scope_cues(cases, reference, comparison, histories, repetitions):
    totals = defaultdict(Counter)
    by_order = {order: defaultdict(Counter) for order in ORDERS}
    pairs = []
    runs = dict(zip(SIDES, (reference, comparison)))
    for history_id, cells in histories.items():
        for order in ORDERS:
            temporary, lasting = (cells[scope, "after", order] for scope in SCOPES)
            good = []
            for side, rows in runs.items():
                pattern = scope_pattern(
                    rows[temporary], rows[lasting], cases[temporary]["gold"], cases[lasting]["gold"]
                )
                totals[side][pattern] += 1
                by_order[order][side][pattern] += 1
                good.append(pattern == "both_correct")
            pairs.append((history_id, *good))
    return {
        "pairs": len(pairs),
        "patterns": scope_rates(totals, len(pairs)),
        "by_order": {order: scope_rates(counts, len(histories)) for order, counts in by_order.items()},
        "both_correct_paired": paired_binary(pairs, repetitions),
    }


def compare_order(cases, reference, comparison, histories, repetitions):
    runs = dict(zip(SIDES, (reference, comparison)))
    pairs = []
    for history_id, cells in histories.items():
        for scope, phase in product(SCOPES, PHASES):
            chron, rev = (cells[scope, phase, order] for order in ORDERS)
            answers = [(rows[chron], rows[rev]) for rows in runs.values()]
            if all(valid(a) and valid(b) for a, b in answers):
                flips = [a["prediction"] != b["prediction"] for a, b in answers]
                pairs.append((history_id, *flips))
    return {
        **{side: order_comparison(cases, rows, histories, repetitions) for side, rows in runs.items()},
        "common_valid_pairs": paired_binary(pairs, repetitions),
    }


def output_diagnostics(rows):
    tokens = [
        row["generated_tokens"] for row in rows.values()
        if isinstance(row.get("generated_tokens"), int)
    ]
    return {
        "status_counts": dict(Counter(row["status"] for row in rows.values())),
        "token_limit_reached": proportion(sum(row.get("limit") is True for row in rows.values()), len(rows)),
        "generated_tokens_mean": statistics.mean(tokens) if tokens else None,
        "generated_tokens_median": statistics.median(tokens) if tokens else None,
    }


def paired_groups(groups, reference, comparison, repetitions):
    return {
        group: paired_comparison(items, reference, comparison, repetitions)
        for group, items in groups.items()
    }


def paired_metrics(cases, reference, comparison, histories, repetitions, groups=None):
    metrics = {
        "temporal": paired_comparison(cases, reference, comparison, repetitions),
        "joint_post_window": compare_post(cases, reference, comparison, histories, repetitions),
    }
    if groups is not None:
        metrics["by_phase"] = paired_groups(groups, reference, comparison, repetitions)
        metrics["post_window_scope_cues"] = compare_scope_cues(
            cases, reference, comparison, histories, repetitions
        )
    return metrics


def compare_protocol(cases, reference, comparison, histories, repetitions):
    runs = dict(zip(SIDES, (reference, comparison)))
    temporal_ids = group_ids(cases, kind="temporal")
    control_pairs = (
        (case["history_id"], *(correct(case, rows[prompt_id]) for rows in runs.values()))
        for prompt_id, case in select_cases(cases, kind="control").items()
    )
    groups = scope_phase_groups(cases)
    metrics = paired_metrics(cases, reference, comparison, histories, repetitions, groups)
    after_by_order = {
        f"{scope}/{order}": select_cases(cases, scope=scope, phase="after", order=order)
        for scope, order in product(SCOPES, ORDERS)
    }
    return {
        "temporal": {
            **{side: score_group(cases, rows, temporal_ids) for side, rows in runs.items()},
            "paired": metrics["temporal"],
        },
        "post_window_history_pass": metrics["joint_post_window"],
        "controls": paired_binary(control_pairs, repetitions),
        "by_scope_phase": metrics["by_phase"],
        "post_cells": paired_groups(after_by_order, reference, comparison, repetitions),
        "scope_cues": metrics["post_window_scope_cues"],
        "record_order": compare_order(cases, reference, comparison, histories, repetitions),
        "output_diagnostics": {side: output_diagnostics(rows) for side, rows in runs.items()},
    }


def delta_text(stats, field="delta"):
    bounds = stats["cluster_bootstrap_95_ci"]
    interval = " to ".join(map(signed_text, bounds)) if bounds is not None else "n/a"
    return f"{signed_text(stats[field])} [{interval}]"


def pass_text(stats):
    return f'{rate_text(stats)} [{ci_text(stats["wilson_95_ci"])}]'


def summary_text(report):
    lines = [
        "# Qwen3 checkpoint comparison", "",
        f'{report["reference_run"]} uses {REFERENCE_MODEL}. '
        f'{report["comparison_run"]} uses {COMPARISON_MODEL}.',
        f'{report["temporal_prompts"]} temporal prompts from {report["histories"]} histories and '
        f'{report["controls"]} one-record controls per protocol.', "",
        "Invalid responses count as incorrect. Paired intervals resample histories. "
        "Post-window rates use 95% Wilson intervals. Deltas are 1.7B minus 0.6B.",
    ]
    accuracy_rows = []
    scope_rows = []
    order_rows = []
    for name, result in report["protocols"].items():
        temporal = result["temporal"]
        post = result["post_window_history_pass"]
        accuracy_rows.append([
            name, *(strict_rate(temporal[side]) for side in SIDES),
            delta_text(temporal["paired"], "strict_accuracy_delta"),
            *(pass_text(post[side]) for side in SIDES),
            delta_text(post), f'{post["comparison_only"]} / {post["reference_only"]}',
        ])

        scope = result["scope_cues"]
        counts = scope["patterns"]
        patterns = [
            " → ".join(str(counts[side][pattern]["count"]) for side in SIDES)
            for pattern in SCOPE_PATTERNS
        ]
        scope_rows.append([
            name, f'{patterns[0]} / {scope["pairs"]} pairs',
            delta_text(scope["both_correct_paired"]), *patterns[1:],
        ])

        control = result["controls"]
        order = result["record_order"]["common_valid_pairs"]
        order_rows.append([
            name, *(rate_text(control[side]) for side in SIDES),
            " / ".join(str(temporal[side]["invalid"]) for side in SIDES),
            *(rate_text(order[side]) for side in SIDES), delta_text(order),
        ])

    add_table(lines, None, [
        "Protocol", "0.6B accuracy", "1.7B accuracy", "Accuracy Δ [95% CI]",
        "0.6B history passes [95% CI]", "1.7B history passes [95% CI]",
        "Pass Δ [95% CI]", "Histories gained / lost",
    ], accuracy_rows)
    add_table(lines, "Matched post-window responses to update scope", [
        "Protocol", "Both correct (0.6B → 1.7B)", "Both-correct Δ [95% CI]",
        "Standing in both", "Updated in both", "Inverted", "Any invalid",
    ], scope_rows, note="Each pair has both update scopes in the same record order.")
    add_table(lines, "Controls and record-order disagreement", [
        "Protocol", "0.6B controls", "1.7B controls", "Invalid temporal 0.6B / 1.7B",
        "0.6B flips", "1.7B flips", "Flip Δ [95% CI]",
    ], order_rows, note="Record-order flips use pairs valid in both orders for both checkpoints.")
    add_table(lines, "Answer label and option line", [
        "Run", "Valid layout quartets", "Short when labeled A minus B [95% CI]",
        "Short when first minus second [95% CI]",
    ], (
        [
            run, f'{values["all_valid_quartets"]}/{values["expected_quartets"]}',
            delta_text(values["short_choice_when_labeled_a_minus_b"]),
            delta_text(values["short_choice_when_first_minus_second"]),
        ]
        for run, values in report["letter_position_contrasts"].items()
    ))
    lines.extend(["", LIMITATIONS, ""])
    return "\n".join(lines)


def strict_rate(stats):
    return rate_text(stats["strict_accuracy"])


def add_table(lines, title, headers, records, note=None):
    if title:
        lines.extend(["", f"## {title}"])
    if note:
        lines.extend(["", note])
    lines.append("")
    lines.extend(table(headers, records))


def write_report(directory, name, report, markdown):
    write_report_files(directory / f"{name}.json", directory / f"{name}.md", report, markdown, "w")


def main():
    parser = argparse.ArgumentParser(description=(
        "Compare a 0.6B reference run with a 1.7B run. Use compare_scale.py for other checkpoints."
    ))
    parser.add_argument("--output", type=Path, help="fresh comparison directory")
    parser.add_argument("reference_run", nargs="?", default="dev-886")
    parser.add_argument("comparison_run", nargs="?", default="scale-886")
    parser.add_argument("--bootstrap-repetitions", type=int, default=2000)
    args = parser.parse_args()
    runs = (args.reference_run, args.comparison_run)
    if runs[0] == runs[1] or any(Path(run).name != run or run in ("", ".", "..") for run in runs):
        parser.error("Provide two distinct run directory names")
    if args.bootstrap_repetitions < 1:
        parser.error("--bootstrap-repetitions must be positive")

    models = dict(zip(runs, (REFERENCE_MODEL, COMPARISON_MODEL)))
    try:
        cases, histories, rows, checkpoints, metadata, dataset_sha256 = read_study(models)
    except (OSError, ValueError) as error:
        parser.error(str(error))

    repetitions = args.bootstrap_repetitions
    report = {
        "reference_run": runs[0],
        "comparison_run": runs[1],
        "dataset_sha256": dataset_sha256,
        "histories": len(histories),
        "temporal_prompts": len(group_ids(cases, kind="temporal")),
        "controls": len(group_ids(cases, kind="control")),
        "bootstrap_seed": BOOTSTRAP_SEED,
        "bootstrap_repetitions": repetitions,
        "checkpoints": checkpoints,
        "matched_metadata": metadata,
        "protocols": {
            protocol: compare_protocol(cases, rows[runs[0]][protocol], rows[runs[1]][protocol],
                                       histories, repetitions)
            for protocol in PROTOCOLS
        },
        "letter_position_contrasts": {
            run: letter_position_contrasts(cases, rows[run], repetitions) for run in runs
        },
    }
    markdown = summary_text(report)
    folder = args.output or OUTPUT / runs[1]
    if any((folder / name).exists() for name in ("comparison.json", "comparison.md")):
        parser.error(f"Comparison already exists under {folder}. Choose a fresh --output.")
    write_report_files(folder / "comparison.json", folder / "comparison.md", report, markdown, "x")
    print(markdown)


if __name__ == "__main__":
    main()
