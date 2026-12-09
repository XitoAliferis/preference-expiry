"""Score the two matched Qwen3-4B expiry-date runs."""
import argparse
from collections import defaultdict
from datetime import date
from pathlib import Path

from .paths import PILOT, OUTPUT, prediction_directory
from .analyze import (
    ORDERS, VALUES, correct, file_sha256, load_predictions, rate_text, read_jsonl, score_group, signed_text, table, wilson,
)
from preference_expiry.runtime.checkpoints import REVISIONS, model_id
from .compare_models import SIDES, delta_text, paired_passes, pass_text, read_metadata, write_report_files
from .generate import display_date
from .generate_end_dates import DATASET, generate

RUN = "end-dates-887"
MODES = ("word_sampled", "word_thinking")
ROUNDS = 2000
PHASES = ("during", "after")
SHARED_FIELDS = ("question", "query_date", "effective_start")


def load_runs(cases, digest, run_id=RUN):
    folder = prediction_directory(run_id)
    runs, metadata, settings = [], {}, []
    for mode, thinking in zip(MODES, (False, True)):
        info = read_metadata(
            folder / f"{mode}.meta.json", protocol=mode, dataset_sha256=digest,
            model_id=model_id("4b"), model_revision=REVISIONS["4b"], expected_rows=len(cases),
        )
        options = dict(info["settings"])
        if options.pop("name") != mode or options.pop("thinking") is not thinking or options["sample"] is not True:
            raise ValueError(f"Unexpected inference mode for {mode}")
        settings.append({**info, "protocol": None, "settings": options})
        metadata[mode] = info
        runs.append(load_predictions(folder / f"{mode}.jsonl", cases, partial=False))
    if settings[0] != settings[1]:
        raise ValueError("Inference settings differ between the two runs")
    return runs, metadata


def validate_dataset(cases):
    histories = defaultdict(dict)
    for key, case in cases.items():
        history = case["history_id"]
        phase, order = case["phase"], case["order"]
        if (not history or case["kind"] != "temporal" or case["scope"] != "temporary"
                or phase not in PHASES or order not in ORDERS or case["gold"] not in VALUES):
            raise ValueError(f"{key}: invalid expiry-date case")
        if (phase, order) in histories[history]:
            raise ValueError(f"{history}: duplicate phase and order")
        histories[history][phase, order] = key

    if not histories:
        raise ValueError("The dataset contains no expiry-date histories")
    fields = (*SHARED_FIELDS, "gold", "window_end_inclusive", "latest_ignoring_expiry")
    for history, cells in histories.items():
        if len(cells) != 4:
            raise ValueError(f"{history}: expected both phases in both orders")
        for phase in PHASES:
            first, second = (cases[cells[phase, order]] for order in ORDERS)
            notes = first["notes"]
            if (len(notes) != 2 or notes[::-1] != second["notes"]
                    or any(first[field] != second[field] for field in fields)):
                raise ValueError(f"{history}: reversing notes changes the case")
        active, expired = (cases[cells[phase, "chronological"]] for phase in PHASES)
        query = date.fromisoformat(active["query_date"])
        start = date.fromisoformat(active["effective_start"])
        early, late = (date.fromisoformat(row["window_end_inclusive"]) for row in (expired, active))
        old_date, new_date = display_date(early), display_date(late)
        old_notes, new_notes = expired["notes"], active["notes"]
        if (not start <= early < query <= late
                or any(active[field] != expired[field] for field in SHARED_FIELDS)
                or old_notes[0] != new_notes[0] or old_notes[1].count(old_date) != 1
                or old_notes[1].replace(old_date, new_date) != new_notes[1]
                or active["gold"] == expired["gold"]
                or any(row["latest_ignoring_expiry"] != active["gold"] for row in (expired, active))):
            raise ValueError(f"{history}: expected an expiry-date-only change that flips the correct answer")
    return histories


def analyze(cases, runs, repetitions=ROUNDS):
    histories = validate_dataset(cases)
    groups = ((key, cells.values()) for key, cells in histories.items())
    joint = paired_passes(cases, runs, groups, repetitions)
    for side in SIDES:
        rate = joint[side]
        rate["wilson_95_ci"] = wilson(rate["count"], rate["n"])

    pairs = {"both_orders": []}
    for order in ORDERS:
        pairs[order] = [(key, [cells[phase, order] for phase in PHASES]) for key, cells in histories.items()]
        pairs["both_orders"].extend(pairs[order])
    same_order = {order: paired_passes(cases, runs, group, repetitions) for order, group in pairs.items()}

    phases = {"all": list(cases)}
    for phase in PHASES:
        phases[phase] = [key for key in cases if cases[key]["phase"] == phase]
    scores = {phase: {mode: score_group(cases, rows, ids) for mode, rows in zip(MODES, runs)}
              for phase, ids in phases.items()}
    return joint, same_order, scores


def shortcut_passes(cases):
    """Best cutoff on the expiry day or duration, chosen on this data."""
    pairs = defaultdict(dict)
    for row in cases.values():
        if row["order"] == "chronological":
            end = date.fromisoformat(row["window_end_inclusive"])
            start = date.fromisoformat(row["effective_start"])
            pairs[row["history_id"]][row["phase"]] = (end.day, (end - start).days)
    best = {}
    for index, name in enumerate(("expiry_day", "duration")):
        cutoffs = {pair["after"][index] for pair in pairs.values()}
        best[name] = max(sum(pair["after"][index] <= cutoff < pair["during"][index]
                             for pair in pairs.values()) for cutoff in cutoffs)
    return best


def fixed_duration(cases):
    correct_by_history = defaultdict(list)
    for case in cases.values():
        age = (date.fromisoformat(case["query_date"]) - date.fromisoformat(case["effective_start"])).days
        correct_by_history[case["history_id"]].append((age < 30) == (case["phase"] == "during"))
    return {
        "prompts_correct": sum(sum(answers) for answers in correct_by_history.values()),
        "histories_passed": sum(all(answers) for answers in correct_by_history.values()),
    }


def change_text(stats):
    bounds = stats["cluster_bootstrap_95_ci"]
    if bounds is not None and bounds[0] == bounds[1]:
        return signed_text(stats["delta"])
    return delta_text(stats)


def markdown(report):
    joint = report["all_four"]
    pairs = report["same_order_pairs"]
    scores = report["phase_scores"]
    fixed = report["fixed_30_day"]
    shortcuts = report["best_query_ignoring_cutoff_passes"]
    histories = joint["reference"]["n"]
    prompts = scores["all"][MODES[0]]["strict_accuracy"]["n"]
    lines = [
        "# End-date test", "",
        "Each history changes only the expiry date between two versions in each note order. "
        "Invalid replies count as errors. Paired intervals resample whole histories.", "",
    ]
    endpoints = [["All four answers correct", *(pass_text(joint[side]) for side in SIDES), change_text(joint)]]
    endpoints.extend(
        ["Fixed-order pairs pooled over orders" if order == "both_orders"
         else f"Both expiry versions correct ({order})",
         *(rate_text(stats[side]) for side in SIDES), change_text(stats)]
        for order, stats in pairs.items()
    )
    lines.extend(table(["Endpoint", "Thinking off", "Thinking on", "Paired change [95% CI]"], endpoints))
    lines += ["", "The all-four rates include Wilson 95% intervals. The table omits "
              "paired bootstrap intervals with identical endpoints.", ""]
    labels = {"all": "All prompts", "during": "Active", "after": "Expired"}
    rows = []
    for phase, modes in scores.items():
        row = [labels[phase]]
        for mode in MODES:
            stats = modes[mode]
            row.extend([rate_text(stats["strict_accuracy"]), stats["invalid"]])
        rows.append(row)
    lines.extend(table(["Phase", "Thinking off", "Invalid", "Thinking on", "Invalid"], rows))
    lines += [
        "", f"A fixed 30-day duration gets {fixed['prompts_correct']}/{prompts} answers "
        f"and {fixed['histories_passed']}/{histories} histories correct.",
        f"Best query-ignoring cutoffs on this dataset pass {shortcuts['expiry_day']}/{histories} histories "
        f"using the expiry day alone and {shortcuts['duration']}/{histories} using duration alone.", "",
    ]
    return "\n".join(lines)


def load_report(run_id=RUN, dataset=DATASET, repetitions=ROUNDS):
    if run_id in ("", ".", "..") or Path(run_id).name != run_id:
        raise ValueError("Provide a run directory name")
    if repetitions < 1:
        raise ValueError("Bootstrap repetitions must be positive")
    dataset = Path(dataset)
    cases = read_jsonl(dataset)
    if dataset == DATASET and list(cases.values()) != generate():
        raise ValueError("Expected the frozen 400 expiry-date cases in source order")
    digest = file_sha256(dataset)
    runs, metadata = load_runs(cases, digest, run_id)
    joint, pairs, scores = analyze(cases, runs, repetitions)
    return {
        "dataset_sha256": digest, "metadata": metadata, "bootstrap_repetitions": repetitions,
        "all_four": joint, "same_order_pairs": pairs, "phase_scores": scores,
        "fixed_30_day": fixed_duration(cases),
        "best_query_ignoring_cutoff_passes": shortcut_passes(cases),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", default=RUN)
    parser.add_argument("--dataset", type=Path, default=DATASET)
    parser.add_argument("--output", type=Path, help="Directory for the summary and analysis")
    parser.add_argument("--bootstrap-repetitions", type=int, default=ROUNDS)
    args = parser.parse_args()

    folder = args.output or OUTPUT / args.run_id
    try:
        if any((folder / name).exists() for name in ("analysis.json", "summary.md")):
            raise ValueError("Analysis outputs already exist. Choose a fresh --output directory.")
        report = load_report(args.run_id, args.dataset, args.bootstrap_repetitions)
        write_report_files(folder / "analysis.json", folder / "summary.md",
                           report, markdown(report), "x", ensure_ascii=True)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))
    print(f"Wrote the results to {folder}")


if __name__ == "__main__":
    main()
