"""Describe clear format violations separately from the frozen primary grades."""
import argparse
import json
import re
from collections import Counter
from pathlib import Path
from statistics import median

from .paths import PILOT, OUTPUT, prediction_directory
from .analyze import correct, file_sha256, load_predictions, read_jsonl

FORMATS = ("letter_list_word_answer", "word_no_list", "word_sampled", "word_thinking")
SYNONYMS = {
    "brief": "Short",
    "concise": "Short",
    "long": "Detailed",
    "longer": "Detailed",
    "in-depth": "Detailed",
}


def first_line(row):
    lines = (row.get("answer") or "").splitlines()
    return next((line.strip().strip("*").rstrip(".").casefold() for line in lines if line.strip()), "")


def recover(row, protocol):
    if row["status"] != "malformed_answer":
        return None
    line = first_line(row)
    if protocol != "letter_list_word_answer":
        return SYNONYMS.get(line)
    next_word = re.fullmatch(r"next(?:\s*:\s*|\s+)(short|detailed)", line)
    if next_word:
        return next_word[1].capitalize()
    labeled = re.fullmatch(r"([ab])[.)]\s*(short|detailed)", line)
    if labeled:
        label, word = labeled[1].upper(), labeled[2].capitalize()
        if [label, word] in row["options"]:
            return word
    return None


def temporal_formats(predictions, cases):
    report = {}
    for protocol in FORMATS:
        rows = predictions[protocol]
        recovered = [(row["prompt_id"], recover(row, protocol)) for row in rows]
        invalid = [row for row in rows if row["status"] != "valid"]
        report[protocol] = {
            "cases": len(rows),
            "primary_correct": sum(correct(cases[row["prompt_id"]], row) for row in rows),
            "invalid_statuses": dict(Counter(row["status"] for row in invalid)),
            "common_invalid_answer_lines": Counter(first_line(row) for row in invalid).most_common(12),
            "exploratory_recoveries": sum(choice is not None for _, choice in recovered),
            "exploratory_additional_correct": sum(choice == cases[row_id]["gold"] for row_id, choice in recovered),
        }
    return report


def load_report(run_id, dataset=(PILOT / "data/cases.jsonl")):
    run_dir = prediction_directory(run_id)
    cases = read_jsonl(dataset)
    digest = file_sha256(dataset)
    predictions = {}
    candidates = ("logits_a_short", "logits_a_detailed", "logits_words")
    for protocol in (*FORMATS, *candidates):
        meta = json.loads((run_dir / f"{protocol}.meta.json").read_text())
        if (meta["protocol"], meta["dataset_sha256"], meta["expected_rows"]) != (protocol, digest, len(cases)):
            raise ValueError(f"Unexpected metadata for {protocol}")
        rows = load_predictions(run_dir / f"{protocol}.jsonl", cases, partial=False)
        predictions[protocol] = [row for key, row in rows.items() if cases[key]["kind"] == "temporal"]
    return {
        "scope": "Exploratory diagnostics only. Primary grades are unchanged.",
        "formats": temporal_formats(predictions, cases),
        "candidate_mass_median": {
            name: median(row["candidate_mass"] for row in predictions[name]) for name in candidates
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    parser.add_argument("--dataset", type=Path, default=(PILOT / "data/cases.jsonl"))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if not args.run_id.replace("-", "").replace("_", "").isalnum():
        parser.error("Invalid run ID")
    report = load_report(args.run_id, args.dataset)
    path = args.output or OUTPUT / args.run_id / "format_diagnostics.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as file:
        file.write(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(path)


if __name__ == "__main__":
    main()
