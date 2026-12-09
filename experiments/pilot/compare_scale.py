"""Summarize matched temporal-preference runs across four Qwen3 checkpoints."""

import argparse
from collections import defaultdict
from itertools import combinations
from pathlib import Path

from .paths import PILOT, OUTPUT, prediction_directory
from .analyze import (
    BOOTSTRAP_SEED,
    PHASES,
    PROTOCOLS,
    ci_text,
    clustered_bootstrap,
    correct,
    group_ids,
    post_history_pass,
    rate_text,
    recency_predictions,
    score_group,
)

from .compare_models import (
    LIMITATIONS,
    add_table,
    delta_text,
    output_diagnostics,
    paired_metrics,
    pass_text,
    read_dataset,
    read_metadata,
    scope_phase_groups,
    select_cases,
    strict_rate,
    write_report_files,
)

DATASET = PILOT / "data/cases.jsonl"

CHECKPOINTS = {
    "dev-886": ("0.6B", "Qwen/Qwen3-0.6B"),
    "scale-886": ("1.7B", "Qwen/Qwen3-1.7B"),
    "scale-4b-886": ("4B", "Qwen/Qwen3-4B"),
    "scale-8b-886": ("8B", "Qwen/Qwen3-8B"),
}
SAMPLED = "word_sampled"
THINKING = "word_thinking"


def score_with_interval(cases, rows, repetitions):
    score = score_group(cases, rows, list(cases))
    grouped = defaultdict(list)
    for prompt_id, case in cases.items():
        grouped[case["history_id"]].append(correct(case, rows[prompt_id]))
    score["cluster_bootstrap_95_ci"] = clustered_bootstrap(grouped, repetitions)
    return score


def strict_rate_stats(cases, rows):
    return score_group(cases, rows, list(cases))["strict_accuracy"]


def checkpoint_metrics(cases, temporal, controls, phases, histories, rows, repetitions):
    return {
        "temporal": score_with_interval(temporal, rows, repetitions),
        "joint_post_window": post_history_pass(cases, rows, histories),
        "controls": score_group(cases, rows, controls),
        "response_diagnostics": output_diagnostics(rows),
        "by_phase": {
            phase: score_with_interval(items, rows, repetitions) for phase, items in phases.items()
        },
    }


def latest_baseline(temporal, histories, phases):
    predictions = recency_predictions(temporal)
    accuracy = post_history_pass(temporal, predictions, histories)
    return {
        "temporal": strict_rate_stats(temporal, predictions),
        "joint_post_window": {key: accuracy[key] for key in ("count", "n", "rate")},
        "by_phase": {phase: strict_rate_stats(items, predictions) for phase, items in phases.items()},
    }


def build_report(runs, cases, histories, predictions, checkpoints, common_metadata, dataset_hash, repetitions):
    temporal = select_cases(cases, kind="temporal")
    controls = group_ids(cases, kind="control")
    phases = {phase: select_cases(temporal, phase=phase) for phase in PHASES}
    phases.update(scope_phase_groups(temporal))
    comparisons = {}
    for first, second in combinations(runs, 2):
        reference, comparison = predictions[first], predictions[second]
        comparisons[f"{first} → {second}"] = {
            "reference": first,
            "comparison": second,
            "protocols": {
                protocol: paired_metrics(
                    temporal, reference[protocol], comparison[protocol], histories, repetitions,
                    phases if protocol == THINKING else None,
                )
                for protocol in PROTOCOLS
            },
        }
    return {
        "dataset_sha256": dataset_hash,
        "bootstrap_seed": BOOTSTRAP_SEED,
        "bootstrap_repetitions": repetitions,
        "histories": len(histories),
        "temporal_prompts": len(temporal),
        "control_prompts": len(controls),
        "checkpoints": checkpoints,
        "matched_protocol_metadata": common_metadata,
        "latest_record_ignoring_expiry_baseline": latest_baseline(temporal, histories, phases),
        "protocols": {
            protocol: {
                run: checkpoint_metrics(
                    cases, temporal, controls, phases, histories,
                    predictions[run][protocol], repetitions
                )
                for run in runs
            }
            for protocol in PROTOCOLS
        },
        "checkpoint_pairs": comparisons,
        "thinking_minus_sampled": {
            run: paired_metrics(
                temporal, predictions[run][SAMPLED], predictions[run][THINKING],
                histories, repetitions, phases,
            )
            for run in runs
        },
    }


def accuracy_text(stats):
    return f'{strict_rate(stats)} [{ci_text(stats["cluster_bootstrap_95_ci"])}]'


def summarize(report):
    checkpoints = report["checkpoints"]
    runs = tuple(checkpoints)
    sizes = [checkpoint["size"] for checkpoint in checkpoints.values()]
    protocols = report["protocols"]
    baseline = report["latest_record_ignoring_expiry_baseline"]
    lines = [
        "# Qwen3 checkpoint comparisons", "",
        f'{report["temporal_prompts"]} temporal prompts across {report["histories"]} matched histories '
        f'and {report["control_prompts"]} one-record controls per checkpoint and protocol.', "",
        "Invalid responses count as incorrect. Prompt accuracy and paired intervals resample histories. "
        "Joint pass rates use Wilson intervals and require all four post-window answers to be correct.", "",
        f'Date-aware recency baseline ignoring expiry: {rate_text(baseline["temporal"])} temporal '
        f'accuracy and {rate_text(baseline["joint_post_window"])} joint passes. '
        "The baseline uses the structured records.",
    ]
    for title, key, render in (
        ("Temporal prompt accuracy", "temporal", accuracy_text),
        ("Post-window joint history passes", "joint_post_window", pass_text),
        ("One-record control accuracy", "controls", strict_rate),
    ):
        add_table(lines, title, ["Protocol", *sizes], (
            [name, *(render(values[run][key]) for run in runs)]
            for name, values in protocols.items()
        ))

    adjacent = list(zip(runs, runs[1:]))
    if len(runs) > 2:
        adjacent.append((runs[0], runs[-1]))
    pair_labels = [f'{checkpoints[a]["size"]} → {checkpoints[b]["size"]}' for a, b in adjacent]
    pairs = [report["checkpoint_pairs"][f"{a} → {b}"]["protocols"] for a, b in adjacent]
    for title, metric, field in (
        ("Matched change in prompt accuracy", "temporal", "strict_accuracy_delta"),
        ("Matched change in joint history pass rate", "joint_post_window", "delta"),
    ):
        add_table(lines, title, ["Protocol", *pair_labels], (
            [name, *(delta_text(pair[name][metric], field) for pair in pairs)]
            for name in protocols
        ))
    thinking = protocols[THINKING]
    scope_phases = [group for group in baseline["by_phase"] if "/" in group]
    add_table(lines, "Thinking-mode accuracy by scope and phase",
              ["Scope and phase", *sizes, "Recency baseline"], (
        [
            group.replace("/", " / "),
            *(accuracy_text(thinking[run]["by_phase"][group]) for run in runs),
            rate_text(baseline["by_phase"][group]),
        ]
        for group in scope_phases
    ))
    add_table(lines, "Matched checkpoint changes by scope and phase in thinking mode",
              ["Scope and phase", *pair_labels], (
        [
            group.replace("/", " / "),
            *(delta_text(pair[THINKING]["by_phase"][group], "strict_accuracy_delta") for pair in pairs),
        ]
        for group in scope_phases
    ))
    add_table(lines, "Thinking minus matched no-thinking sampling", [
        "Checkpoint", "Prompt accuracy change", "Joint history pass change",
        "Invalid with thinking", "Thinking outputs at token ceiling",
    ], (
        [
            checkpoints[run]["size"],
            delta_text(metrics["temporal"], "strict_accuracy_delta"),
            delta_text(metrics["joint_post_window"]),
            str(thinking[run]["temporal"]["invalid"]),
            rate_text(thinking[run]["response_diagnostics"]["token_limit_reached"]),
        ]
        for run, metrics in report["thinking_minus_sampled"].items()
    ))
    lines.extend([
        "", "The JSON includes every checkpoint pair, phase breakdowns, "
        "matched scope-response patterns for thinking, and run metadata.",
        "", LIMITATIONS, "",
    ])
    return "\n".join(lines)


def models_by_size(run_ids):
    run_ids = tuple(run_ids)
    if len(set(run_ids)) < 2 or len(set(run_ids)) != len(run_ids):
        raise ValueError("Choose at least two distinct completed checkpoint runs")
    size_by_model = {model: size for size, model in CHECKPOINTS.values()}
    run_by_model = {}
    for run in run_ids:
        if run in ("", ".", "..") or Path(run).name != run:
            raise ValueError("Provide run directory names")
        path = prediction_directory(run) / f"{SAMPLED}.meta.json"
        model = read_metadata(path, protocol=SAMPLED)["model_id"]
        if model not in size_by_model or model in run_by_model:
            raise ValueError(f"{run}: expected a distinct Qwen3 checkpoint size")
        run_by_model[model] = run
    return {run_by_model[model]: model for model in size_by_model if model in run_by_model}


def validate_thinking_pair(metadata):
    matched = []
    for mode, thinking in ((SAMPLED, False), (THINKING, True)):
        info = metadata[mode]
        settings = dict(info["settings"])
        if (settings.pop("name") != mode or settings.pop("thinking") is not thinking
                or settings["sample"] is not True):
            raise ValueError(f"Unexpected generation settings for {mode}")
        matched.append({**info, "protocol": None, "settings": settings})
    if matched[0] != matched[1]:
        raise ValueError("Inference settings differ between thinking and no-thinking sampling")


def load_report(run_ids=tuple(CHECKPOINTS), dataset=DATASET, repetitions=2000):
    if repetitions < 1:
        raise ValueError("Bootstrap repetitions must be positive")
    models = models_by_size(run_ids)
    cases, histories, predictions, checkpoints, metadata, dataset_hash = read_dataset(models, Path(dataset))
    validate_thinking_pair(metadata)
    size_by_model = {model: size for size, model in CHECKPOINTS.values()}
    for checkpoint in checkpoints.values():
        checkpoint["size"] = size_by_model[checkpoint["model_id"]]
    return build_report(
        tuple(models), cases, histories, predictions, checkpoints, metadata, dataset_hash, repetitions,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", nargs="+", default=list(CHECKPOINTS))
    parser.add_argument("--dataset", type=Path, default=DATASET)
    parser.add_argument("--output", type=Path, default=OUTPUT / "scale-family")
    parser.add_argument("--bootstrap-repetitions", type=int, default=2000)
    args = parser.parse_args()

    try:
        report = load_report(args.runs, args.dataset, args.bootstrap_repetitions)
        name = "summary"
        checkpoints = report["checkpoints"]
        if len(checkpoints) < len(CHECKPOINTS):
            name += "-" + "-".join(checkpoint["size"] for checkpoint in checkpoints.values())
        markdown_path, json_path = (args.output / f"{name}.{extension}" for extension in ("md", "json"))
        if markdown_path.exists() or json_path.exists():
            raise ValueError("Analysis outputs already exist. Choose a fresh --output directory.")
        write_report_files(json_path, markdown_path, report, summarize(report), "x")
    except (ValueError, OSError, KeyError, TypeError) as error:
        parser.error(str(error))
    print(f"Wrote {markdown_path} and {json_path}")


if __name__ == "__main__":
    main()
