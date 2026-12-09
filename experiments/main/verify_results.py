#!/usr/bin/env python3
"""Verify and summarize the matched Qwen3 deadline experiment without a GPU."""

import argparse
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
import sys

from experiments.main import EXPECTED_GENERATIONS, SEEDS
from experiments.main.reporting import (
    BREAKDOWN_FIELDS, PAIRED_FIELDS, REPEATED_FIELDS, atomic_write, render_markdown, write_csv, write_reports,
)
from experiments.main.scoring import (
    ANSWER_STATUSES, breakdowns, compare_conditions, endpoint, endpoints_for, history_passes,
    inclusion_comparisons, matched_arms, paired_row, score_group, status_control, wilson,
)
from preference_expiry.runtime.verification import (
    BATCH_SEED, BATCH_SIZE, MODELS, MODEL_REVISIONS, RUNTIME, SAMPLE_SETTINGS, SOURCE_HASHES, WORDS, Condition,
    Observation, Unit, file_hash, grade, read_json, read_jsonl, require, verify_unit,
)


SUITE_ROWS = {"main": 9216, "component": 3072, "inclusion": 1152, "status": 256, "legacy": 192}
SUITE_HISTORY_ROWS = {"main": 12, "component": 12, "inclusion": 12, "status": 4, "legacy": 6}
MODES = ("off", "on")
LEGACY_GPU = "NVIDIA RTX 6000 Ada Generation"
LEGACY_PREDICTION_HASHES = {
    886: "7d2a6ac56d9ccb004c14df23030d0e97dabad5f4813a455064bfe774f5baa7cc",
    1886: "becb3a10f40118712f021bda8abab680326343d982aa938e81fe4f61c6fdc58b",
}
FROZEN_FILES = {"plan.jsonl", *(f"fixtures/{suite}.jsonl" for suite in SUITE_ROWS)}


def verify_freeze(root):
    index = read_json(root / "freeze.json")
    require(index["completions"] == EXPECTED_GENERATIONS, "Unexpected generation count in freeze file")
    freeze = index["files"]
    require(FROZEN_FILES <= freeze.keys(), "Freeze file omits the plan or a required fixture")
    for name, expected in freeze.items():
        path = (root / name).resolve()
        require(path.is_relative_to(root), f"Frozen path leaves project: {name}")
        require(file_hash(path) == expected, f"Frozen file checksum mismatch: {name}")
    return freeze


def expected_conditions():
    regular = {
        Condition(suite, model, mode, seed, 1536)
        for suite in SUITE_ROWS if suite != "legacy"
        for model in MODELS for mode in MODES for seed in SEEDS
    }
    return regular | {Condition("legacy", "4b", "on", seed, 4096) for seed in SEEDS[:2]}


def load_plan(root):
    plan = defaultdict(list)
    outputs = set()
    for row in read_jsonl(root / "plan.jsonl"):
        condition = Condition(*(row[field] for field in Condition._fields))
        start, end = row["start"], row["end"]
        output = row["output"]
        path = Path(output)
        require(path.parts and path.parts[0] == "outputs" and ".." not in path.parts and str(path) == output,
                f"Invalid project-relative unit output: {output}")
        require((root / output).resolve().is_relative_to(root / "outputs"), f"Unit output leaves outputs/: {output}")
        require(output not in outputs, f"Duplicate output directory: {output}")
        require(type(start) is int and type(end) is int and 0 <= start < end,
                f"Invalid start/end for {output}")
        outputs.add(output)
        plan[condition].append(Unit(condition, start, end, output))
    wanted = expected_conditions()
    require(wanted == plan.keys(), f"Plan condition mismatch: missing={sorted(wanted - plan.keys())}, "
            f"unexpected={sorted(plan.keys() - wanted)}")
    for condition, units in plan.items():
        cursor = 0
        units.sort(key=lambda unit: unit.start)
        for unit in units:
            require(unit.start == cursor and unit.start % BATCH_SIZE == 0,
                    f"Gap, overlap, or unaligned shard at {unit.output}: expected row {cursor}")
            cursor = unit.end
        require(cursor == SUITE_ROWS[condition.suite], f"Plan does not cover all fixture rows for {condition}")
    planned = sum(unit.end - unit.start for units in plan.values() for unit in units)
    require(planned == EXPECTED_GENERATIONS, f"Plan covers {planned} unique generations, expected {EXPECTED_GENERATIONS}")
    return dict(sorted(plan.items()))


def load_fixtures(root):
    fixtures = {}
    for suite, count in SUITE_ROWS.items():
        cases = read_jsonl(root / "fixtures" / f"{suite}.jsonl")
        history_counts = Counter(case["history_id"] for case in cases)
        require(len(cases) == count, f"Wrong fixture size for {suite}")
        require(len({case["prompt_id"] for case in cases}) == count, f"Duplicate fixture prompt ID for {suite}")
        require(set(history_counts.values()) == {SUITE_HISTORY_ROWS[suite]}, f"Invalid history size in {suite}")
        verify_fixture_cases(suite, cases)
        fixtures[suite] = cases
    source = {case["prompt_id"]: case for case in fixtures["main"]}
    for case in fixtures["status"]:
        parent = source[case["source_prompt_id"]]
        match_fields = ("notes", "gold", "phase", "order", "expiry_variant", "pair_id", "arm", "boundary_type")
        require(parent["history_id"] == case["source_history_id"] and parent["query_variant"] == "q2" and
                all(parent[field] == case[field] for field in match_fields),
                f"Status control does not match original q2 prompt: {case['prompt_id']}")
    return fixtures


def verify_fixture_cases(suite, cases):
    axes = {
        "main": ("expiry_variant", "query_variant", "order"),
        "component": ("expiry_variant", "query_variant", "order"),
        "inclusion": ("semantics", "query_variant", "order"),
        "status": ("expiry_variant", "query_variant", "order"),
        "legacy": ("phase", "order"),
    }[suite]
    variants = defaultdict(set)
    for case in cases:
        history = case["history_id"]
        variant = tuple(case[field] for field in axes)
        require(variant not in variants[history], f"Duplicate variant in {suite}/{history}: {variant}")
        variants[history].add(variant)
        require({case["standing_preference"], case["updated_preference"]} == set(WORDS),
                f"Invalid note preferences at {case['prompt_id']}")
        start = date.fromisoformat(case["effective_start"])
        query = date.fromisoformat(case["query_date"])
        printed_end = date.fromisoformat(case.get("stated_expiry", case["window_end_inclusive"]))
        semantics = case.get("semantics", "inclusive")
        require(semantics in {"inclusive", "exclusive"}, f"Unknown expiry semantics at {case['prompt_id']}")
        active = start <= query and (query < printed_end or (query == printed_end and semantics == "inclusive"))
        if suite == "status":
            expected_status = "during" if active else "after"
            require(case["supplied_status"] == expected_status, f"Invalid supplied status at {case['prompt_id']}")
        expected = case["updated_preference"] if active else case["standing_preference"]
        require(case["gold"] == expected, f"Invalid reference answer at {case['prompt_id']}")


def collect(root, plan, fixtures, freeze):
    verified = {}
    provenance = []
    missing, invalid = [], []
    verified_generations = 0
    # Raw study archives include the exact historical runner.
    runner = root / "infer.py"
    runner_hash = file_hash(runner if runner.is_file() else RUNTIME / "infer.py")
    planned_paths = {root / unit.output for units in plan.values() for unit in units}
    for path in sorted((root / "outputs").rglob("manifest.json")):
        if path.parent not in planned_paths and not any(part.startswith(".") for part in path.relative_to(root).parts):
            invalid.append({"output": str(path.parent.relative_to(root)), "error": "Unplanned completed output"})
    for condition, units in plan.items():
        observations = []
        source = None
        for unit in units:
            directory = root / unit.output
            pending = {"output": unit.output, "expected_generations": unit.end - unit.start,
                       "saved_batches": len(list((directory / "batches").glob("[0-9]*.json")))}
            if not (directory / "manifest.json").exists():
                missing.append(pending)
                continue
            try:
                manifest = read_json(directory / "manifest.json")
                if "predictions_sha256" not in manifest:
                    missing.append(pending)
                    continue
                rows, manifest = verify_unit(root, unit, fixtures[condition.suite],
                                             freeze[f"fixtures/{condition.suite}.jsonl"], runner_hash, manifest)
                fingerprint = (manifest["runner_sha256"], manifest["source_hashes"], manifest["schema_version"],
                               manifest["environment"]["generation_config_sha256"],
                               manifest["special_tokens"])
                require(source is None or source == fingerprint, "Runner, sources, or tokenizer changed within condition")
                source = fingerprint
            except (KeyError, OSError, TypeError, ValueError) as error:
                invalid.append({"output": unit.output, "error": str(error),
                                "expected_generations": unit.end - unit.start})
                continue
            observations.extend(rows)
            verified_generations += len(rows)
            provenance.append({"output": unit.output, "suite": condition.suite, **manifest})
        if len(observations) == SUITE_ROWS[condition.suite]:
            verified[condition] = observations
    return verified, provenance, missing, invalid, verified_generations


def paired_hardware(provenance):
    shards = {}
    for unit in provenance:
        if unit["suite"] == "legacy":
            continue
        key = tuple(unit[k] for k in ("suite", "model", "seed", "cap", "start", "end"))
        shards.setdefault(key, {})[unit["mode"]] = unit
    counts = Counter()
    exceptions = []
    for key, modes in sorted(shards.items()):
        if set(modes) != {"off", "on"}:
            continue
        off, on = modes["off"], modes["on"]
        combined = set(off["batches_by_gpu_uuid"]) | set(on["batches_by_gpu_uuid"])
        if off["environment"]["gpu"] != on["environment"]["gpu"]:
            status = "different_gpu_classes"
        elif "unavailable" in combined:
            status = "same_class_uuid_unavailable"
        elif len(combined) == 1:
            status = "same_physical_gpu"
        else:
            status = "same_class_multiple_devices"
        counts[status] += 1
        if status != "same_physical_gpu":
            exceptions.append(dict(off=off["output"], on=on["output"], status=status))
    return dict(complete_pairs=sum(counts.values()), counts=dict(counts), exceptions=exceptions)


def archived_legacy(root, cases, fixture_hash):
    references, provenance = {}, []
    for seed, prediction_hash in LEGACY_PREDICTION_HASHES.items():
        directory = root / "legacy-reference" / str(seed)
        manifest = read_json(directory / "manifest.json")
        expected = {"checkpoint": "4b", "model_id": "Qwen/Qwen3-4B", "model_revision": MODEL_REVISIONS["4b"],
                    "mode": "on", "seed": seed, "count": len(cases), "fixture_sha256": fixture_hash,
                    "sampling": SAMPLE_SETTINGS, "batch_size": BATCH_SIZE, "batch_seed": BATCH_SEED,
                    "source_hashes": SOURCE_HASHES, "gpu": LEGACY_GPU, "predictions_sha256": prediction_hash}
        for key, value in expected.items():
            require(manifest[key] == value, f"Archive reference for seed {seed} disagrees on {key}")
        require(manifest["settings"] == {"name": "word_thinking", "layout": "no_list", "answer_type": "word",
                                        "method": "generate", "sample": True, "thinking": True,
                                        "max_new_tokens": 1536}, f"Unexpected archival cap protocol at seed {seed}")
        path = directory / "predictions.jsonl"
        require(file_hash(path) == prediction_hash, f"Archive reference checksum mismatch for seed {seed}")
        rows = read_jsonl(path)
        require(len(rows) == len(cases), f"Archive reference row count mismatch for seed {seed}")
        observations = []
        for case, row in zip(cases, rows):
            require(row["prompt_id"] == case["prompt_id"], f"Archive reference prompt mismatch for seed {seed}")
            tokens, limit, answer = row["generated_tokens"], row["limit"], row["answer"]
            require(type(tokens) is int and type(limit) is bool and 0 <= tokens <= 1536 and limit == (tokens == 1536),
                    f"Invalid token count in archival reference for {case['prompt_id']}")
            if answer is None:
                prediction, status = None, "thinking_truncated" if limit else "missing_thinking_end"
            else:
                prediction, status = grade(answer)
            correct = status == "valid" and prediction == case["gold"]
            require((prediction, status) == (row["prediction"], row["status"]) and row["correct"] is correct,
                    f"Archival final-answer regrade disagrees for {case['prompt_id']}")
            observations.append(Observation(correct, status, tokens, limit))
        references[Condition("legacy", "4b", "on", seed, 1536)] = observations
        provenance.append(dict(manifest, output=str(directory.relative_to(root))))
    return references, provenance


def legacy_environment_differences(provenance, archive):
    differences = []
    old_by_seed = {manifest["seed"]: manifest for manifest in archive}
    for manifest in provenance:
        if manifest["suite"] != "legacy":
            continue
        current = manifest["environment"]
        prior = old_by_seed[manifest["seed"]]
        require(current["gpu"] == LEGACY_GPU, f"Legacy cap comparison requires {LEGACY_GPU}")
        for key in ("torch", "transformers", "dtype", "generation_config_sha256"):
            if current[key] != prior[key]:
                differences.append({"seed": manifest["seed"], "output": manifest["output"], "field": key,
                                    "reference": prior[key], "current": current[key]})
    return differences


def run(root, report_dir, allow_partial=False):
    freeze = verify_freeze(root)
    plan = load_plan(root)
    fixtures = load_fixtures(root)
    references, legacy_provenance = archived_legacy(root, fixtures["legacy"], freeze["fixtures/legacy.jsonl"])
    verified, provenance, missing, invalid, count = collect(root, plan, fixtures, freeze)
    require(count <= EXPECTED_GENERATIONS, "Verified generation count exceeds frozen plan")
    status = "invalid" if invalid else "partial" if missing else "complete"
    print(f"{status}: {count:,}/{EXPECTED_GENERATIONS:,} generations independently verified, "
          f"{len(verified)}/{len(plan)} complete conditions, {len(missing)} missing and {len(invalid)} invalid units")
    if invalid:
        print(f"First invalid unit: {invalid[0]}", file=sys.stderr)
        return status
    if status == "partial":
        if not allow_partial:
            return status
        report_dir = report_dir.resolve()
        protected = {root / "reports", Path(__file__).resolve().parents[2] / "results/main"}
        require(report_dir not in protected, "Use a separate directory for partial progress reports")
    else:
        require(count == EXPECTED_GENERATIONS and len(verified) == len(plan), "Inconsistent complete run coverage")
    legacy_differences = legacy_environment_differences(provenance, legacy_provenance)
    combined = dict(sorted((verified | references).items()))
    rows = [row for condition, observations in combined.items()
            for row in breakdowns(condition, fixtures[condition.suite], observations)]
    conditions = [row for row in rows if row["group"] == "all" and row["endpoint"] == "all"]
    paired, repeated = compare_conditions(combined, fixtures)
    report = {"status": status, "expected_generations": EXPECTED_GENERATIONS, "verified_generations": count,
              "planned_conditions": len(plan), "complete_conditions": len(verified), "frozen_files": freeze,
              "missing_units": missing, "invalid_units": invalid, "conditions": conditions, "breakdowns": rows,
              "paired": paired, "repeated": repeated, "provenance": provenance,
              "thinking_mode_hardware": paired_hardware(provenance),
              "legacy_reference_provenance": legacy_provenance, "legacy_environment_differences": legacy_differences}
    write_reports(report, report_dir)
    print(f"Reports: {report_dir}")
    return status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent,
                        help="study directory containing freeze.json, plan.jsonl, fixtures/ and outputs/")
    parser.add_argument("--report-dir", type=Path, help="replay destination (default: ROOT/replay/)")
    parser.add_argument("--partial", action="store_true",
                        help="write progress for missing units to an explicit, separate --report-dir")
    args = parser.parse_args()
    if args.partial and args.report_dir is None:
        parser.error("--partial requires a separate --report-dir")
    root = args.root.resolve()
    try:
        status = run(root, args.report_dir or root / "replay", args.partial)
    except (KeyError, OSError, TypeError, ValueError) as error:
        print(f"Verification failed: {error}", file=sys.stderr)
        return 1
    return 0 if status == "complete" or (status == "partial" and args.partial) else 1


if __name__ == "__main__":
    sys.exit(main())
