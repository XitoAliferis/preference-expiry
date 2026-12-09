"""Rebuild the paper's reports from saved predictions using only Python."""
import argparse
from collections import defaultdict
from datetime import date
import json
from pathlib import Path

from .paths import OUTPUT, PILOT, PREDICTIONS, ROOT, recorded_runtime_file
from . import analyze_end_dates as expiry
from . import compare_scale as scale
from . import format_diagnostics
from .analyze import analyze_run, write_run_report, correct, file_sha256, rate_text, read_jsonl, table
from .compare_models import SIDES, pass_text, write_report, write_report_files


def check_sources(metadata, archive):
    for name, expected in metadata["experiment_sha256"].items():
        path = archive / name
        if not path.is_file():
            path = recorded_runtime_file(name)
        if file_sha256(path) != expected:
            raise ValueError(f"Source hash mismatch: {path}")


def count_correct(cases, is_correct):
    histories = defaultdict(list)
    for key, case in cases.items():
        if case["kind"] == "temporal":
            histories[case["history_id"]].append((case["phase"], is_correct(key, case)))
    prompts = sum(right for rows in histories.values() for _, right in rows)
    joint = sum(all(right for phase, right in rows if phase == "after")
                for rows in histories.values())
    return prompts, joint


def fixed_duration(cases):
    def is_correct(key, case):
        prediction = case["latest_ignoring_expiry"]
        if case["scope"] == "temporary":
            start = date.fromisoformat(case["effective_start"])
            query = date.fromisoformat(case["query_date"])
            if (query - start).days >= 30:
                prediction = "Short" if prediction == "Detailed" else "Detailed"
        return prediction == case["gold"]
    return count_correct(cases, is_correct)


def headline_report(development, held_out):
    rows = []
    for run, checkpoint in development["checkpoints"].items():
        off, on = [development["protocols"][mode][run] for mode in expiry.MODES]
        rows.append([checkpoint["size"], rate_text(off["temporal"]["strict_accuracy"]),
                     rate_text(on["temporal"]["strict_accuracy"]),
                     pass_text(off["joint_post_window"]), pass_text(on["joint_post_window"])])
    lines = ["# Paper results", "", "## Development set", ""]
    lines.extend(table(
        ["Qwen3", "Accuracy off", "Accuracy on", "Joint off [95% CI]", "Joint on [95% CI]"],
        rows,
    ))
    recency = development["latest_record_ignoring_expiry_baseline"]
    prompts, joint = fixed_duration(read_jsonl((PILOT / "data/cases.jsonl")))
    lines.extend([
        "", f'Recency baseline gets {rate_text(recency["temporal"])} prompts and '
        f'{rate_text(recency["joint_post_window"])} histories correct.',
        f"The fixed 30-day baseline gets {prompts}/{development['temporal_prompts']} prompts "
        f"and {joint}/{development['histories']} histories correct.",
        "", "## Fresh expiry-date test", "",
    ])
    scores = held_out["phase_scores"]["all"]
    passed = held_out["all_four"]
    for label, side, mode in zip(("off", "on"), SIDES, expiry.MODES):
        lines.append(f"Thinking {label} gets {rate_text(scores[mode]['strict_accuracy'])} prompts "
                     f"and {pass_text(passed[side])} histories correct.")

    cases = read_jsonl(expiry.DATASET)
    replies = read_jsonl(PREDICTIONS / expiry.RUN / "word_sampled.jsonl")
    histories = defaultdict(list)
    for key, case in cases.items():
        row = replies[key]
        histories[case["history_id"]].append(correct(case, row) or row["status"] != "valid")
    lines.extend([
        f"Crediting all thinking-off invalid replies gives at most {sum(map(all, histories.values()))}"
        f"/{len(histories)} fully correct histories.",
        "", "The full scores, intervals, and settings are in scale-family/ and end-dates-887/.", "",
    ])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    output = parser.parse_args().output.resolve()
    if output.exists():
        parser.error("Choose a new output directory")
    for protected in (PILOT, ROOT / "data", ROOT / "results"):
        if output.is_relative_to(protected):
            parser.error(f"Choose an output directory outside {protected}")

    development = scale.load_report()
    held_out = expiry.load_report()
    for metadata in development["matched_protocol_metadata"].values():
        check_sources(metadata, PILOT / "provenance/development")
    for metadata in held_out["metadata"].values():
        check_sources(metadata, PILOT / "provenance/end-dates")

    output.mkdir(parents=True)
    write_report(output / "scale-family", "summary", development, scale.summarize(development))
    target = output / expiry.RUN
    write_report_files(target / "analysis.json", target / "summary.md",
                       held_out, expiry.markdown(held_out), "w", ensure_ascii=True)
    for run in development["checkpoints"]:
        folder = output / run
        write_run_report(analyze_run(run, partial=False, repetitions=2000), folder)
        report = format_diagnostics.load_report(run)
        (folder / "format_diagnostics.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    headline = headline_report(development, held_out)
    (output / "headlines.md").write_text(headline)
    print(headline)
    print(f"Full reports at {output}")


if __name__ == "__main__":
    main()
