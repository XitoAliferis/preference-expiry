"""Write the main-study CSV, JSON and Markdown reports."""
import csv
import fcntl
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory

from experiments.main import EXPECTED_GENERATIONS
from experiments.main.scoring import ANSWER_STATUSES
from preference_expiry.runtime.verification import Condition, read_json, require


def atomic_write(path, write):
    temporary = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", newline="", dir=path.parent,
                                prefix=f".{path.name}.", delete=False) as stream:
            temporary = Path(stream.name)
            write(stream)
        temporary.replace(path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def write_csv(path, rows, fields):
    def write(stream):
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    atomic_write(path, write)


def render_markdown(report, stream):
    print("# Overnight Qwen3 results\n", file=stream)
    print(f"Verification status **{report['status']}**. Independently regraded "
          f"{report['verified_generations']:,} of {EXPECTED_GENERATIONS:,} planned generations. "
          f"{report['complete_conditions']} of {report['planned_conditions']} conditions are complete. "
          f"Missing work units {len(report['missing_units'])}. Invalid work units {len(report['invalid_units'])}.\n", file=stream)
    print("New scientific summaries use fully verified conditions. A history passes when every scored variant "
          "is correct. Intervals for history rates are Wilson 95% intervals. Paired differences use 2,000 percentile "
          "bootstrap samples of matched histories. Repeatability uses the same histories across seeds.\n", file=stream)
    print("Target prompts use q2 (or the printed expiry day in the legacy fixture). Flanks cover the other query "
          "dates. Inclusion q2 compares inclusive and exclusive wording at the exact printed date. The earlier "
          "1,536-token legacy runs retain final answers only. Their archived checksums and final-answer grades are "
          "verified separately.\n", file=stream)
    if report["legacy_environment_differences"]:
        print("The legacy cap runs differ from the archived runs in recorded software or model configuration. "
              "See `legacy_environment_differences` in `summary.json` before attributing the paired difference to "
              "the cap.\n", file=stream)
    print("| Suite | Checkpoint | Thinking | Seed | Cap | Prompts correct | Histories passed | 95% CI |", file=stream)
    print("|---|---|---|---:|---:|---:|---:|---:|", file=stream)
    for row in report["conditions"]:
        print(f"| {row['suite']} | {row['model']} | {row['mode']} | {row['seed']} | {row['cap']} | "
              f"{row['prompt_correct']}/{row['prompts']} | {row['history_passes']}/{row['histories']} | "
              f"{row['ci_low']:.1%} to {row['ci_high']:.1%} |", file=stream)
    print("\n## 4B matched comparisons\n", file=stream)
    print("| Suite | Comparison | Thinking | Seed | Endpoint | Left passes | Right passes | Difference | 95% CI |", file=stream)
    print("|---|---|---|---:|---|---:|---:|---:|---:|", file=stream)
    for row in report["paired"]:
        if row["model"] == "4b" and row["detail"] == "all" and row["endpoint"] != "flanks":
            print(f"| {row['suite']} | {row['comparison']} | {row['mode']} | {row['seed']} | {row['endpoint']} | "
                  f"{row['left_passes']}/{row['histories']} | {row['right_passes']}/{row['histories']} | "
                  f"{row['right_minus_left']:+.1%} | {row['ci_low']:+.1%} to {row['ci_high']:+.1%} |", file=stream)
    matching = report["thinking_mode_hardware"]
    if matching["complete_pairs"]:
        print(f"Of {matching['complete_pairs']} complete matched thinking-on/off work-unit pairs, "
              f"{matching['counts'].get('same_physical_gpu', 0)} used one verified physical GPU for every "
              "batch in both modes. The device comparison and any exceptions are in "
              "`thinking_mode_hardware` in `summary.json`.\n", file=stream)
    gpu_types = sorted({unit["environment"]["gpu"] for unit in report["provenance"]})
    if gpu_types:
        print(f"\nGPU types in verified new runs are {', '.join(gpu_types)}. Unit-level provenance records the "
              "GPU, per-batch device coverage, software, model revision and source checksums.", file=stream)
    print("\nSee `breakdowns.csv` for targets, comparison prompts and fixture strata, `paired.csv` for matched comparisons, "
          "`repeated.csv` for across-seed repeatability and `summary.json` for work-unit verification and hardware metadata.", file=stream)


BREAKDOWN_FIELDS = (*Condition._fields, "group", "value", "endpoint", "prompts", "prompt_correct", "prompt_accuracy",
                    "histories", "history_passes", "history_rate", "ci_low", "ci_high", "passes_if_all_invalid_credited",
                    *ANSWER_STATUSES,
                    "reached_cap", "median_generated_tokens")
PAIRED_FIELDS = (*Condition._fields, "comparison", "endpoint", "detail", "histories", "left_passes", "right_passes",
                 "both", "left_only", "right_only", "right_minus_left", "ci_low", "ci_high")
REPEATED_FIELDS = ("suite", "model", "mode", "cap", "seeds", "endpoint", "histories", "history_passes", "history_rate",
                   "ci_low", "ci_high")


def write_reports(report, report_dir):
    report_dir.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=report_dir) as tmp:
        stage = Path(tmp)
        write_csv(stage / "conditions.csv", report["conditions"], BREAKDOWN_FIELDS)
        write_csv(stage / "breakdowns.csv", report["breakdowns"], BREAKDOWN_FIELDS)
        write_csv(stage / "paired.csv", report["paired"], PAIRED_FIELDS)
        write_csv(stage / "repeated.csv", report["repeated"], REPEATED_FIELDS)
        atomic_write(stage / "summary.md", lambda stream: render_markdown(report, stream))
        atomic_write(stage / "summary.json", lambda stream: json.dump(report, stream, indent=2))
        # A late progress snapshot must not supersede a complete concurrent replay.
        lock = os.open(report_dir, os.O_RDONLY)
        try:
            fcntl.flock(lock, fcntl.LOCK_EX)
            previous = report_dir / "summary.json"
            if report["status"] == "partial" and previous.exists():
                require(read_json(previous).get("status") == "partial",
                        f"Refusing to replace an existing final report with partial progress: {report_dir}")
            for name in ("conditions.csv", "breakdowns.csv", "paired.csv", "repeated.csv", "summary.md", "summary.json"):
                (stage / name).replace(report_dir / name)
        finally:
            os.close(lock)
