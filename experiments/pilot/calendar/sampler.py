"""Run or replay the 4B thinking-off sampler comparison on the original expiry fixture."""
import argparse
from collections import defaultdict
from contextlib import contextmanager
from dataclasses import asdict
import json
from pathlib import Path

from ..paths import NEW_PREDICTIONS, PILOT, PREDICTIONS, RUNTIME, recorded_runtime_file
from . import run as ext


HERE = Path(__file__).resolve().parent
FIXTURE_SHA256 = "de4a95e90f4036d4dea68872098896d68fb670bc5156342757372d183934cb4d"
CONFIGURATIONS = {
    "shared": {"temperature": 0.6, "top_p": 0.95, "top_k": 20, "min_p": 0.0},
    "recommended-off": {"temperature": 0.7, "top_p": 0.8, "top_k": 20, "min_p": 0.0},
}
SEEDS = (886, 1886)


@contextmanager
def use_sampler(settings):
    """Override only the sampling keyword arguments passed into the original generator."""
    from preference_expiry.runtime import run_protocol

    original_shared = ext.SAMPLING
    original_runner = run_protocol.SAMPLE_SETTINGS
    if original_runner != CONFIGURATIONS["shared"] or original_shared != original_runner:
        raise ValueError("The original project sampling settings have changed.")
    try:
        ext.SAMPLING = settings
        run_protocol.SAMPLE_SETTINGS = settings
        yield
    finally:
        run_protocol.SAMPLE_SETTINGS = original_runner
        ext.SAMPLING = original_shared


def summarize(directory, cases):
    histories = defaultdict(dict)
    prompts_correct = invalid = 0
    with (directory / "predictions.jsonl").open() as stream:
        for case, line in zip(cases, stream):
            row = json.loads(line)
            key = (case["order"], case["phase"])
            variants = histories[case["history_id"]]
            if key in variants:
                raise ValueError("Repeated variant in sampler fixture.")
            variants[key] = row["correct"]
            prompts_correct += row["correct"]
            invalid += row["status"] != "valid"
    required = {(order, phase) for order in ("chronological", "reversed") for phase in ("after", "during")}
    if len(histories) != 100 or any(set(variants) != required for variants in histories.values()):
        raise ValueError("Expected 100 full histories of the original frozen expiry design.")
    return {"correct_prompts": prompts_correct, "prompts": len(cases),
            "correct_histories": sum(all(values.values()) for values in histories.values()),
            "histories": len(histories), "invalid_prompts": invalid}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Parent directory for four sampler cells")
    parser.add_argument("--verify", action="store_true", help="Verify and rescore all four cells on a CPU")
    args = parser.parse_args()
    directory_root = args.output
    if directory_root is None:
        directory_root = HERE / "sampler-runs" if args.verify else NEW_PREDICTIONS / "sampler"
    from preference_expiry.runtime.checkpoints import model_id, REVISIONS
    from preference_expiry.runtime.protocols import PROTOCOLS

    fixture = PILOT / "data/end_dates.jsonl"
    if ext.digest(fixture) != FIXTURE_SHA256:
        raise ValueError("Expected the original 400-prompt expiry fixture in its frozen row order.")
    cases = ext.read_cases(fixture)
    original = json.loads((PREDICTIONS / "end-dates-887/word_sampled.meta.json").read_text())
    protocol = next(p for p in PROTOCOLS if p.name == ext.WORD_MODES["off"])
    common = {
        "checkpoint": "4b", "mode": "off", "model_id": model_id("4b"), "model_revision": REVISIONS["4b"],
        "fixture_sha256": FIXTURE_SHA256, "count": len(cases), "settings": asdict(protocol),
        "batch_size": ext.BATCH_SIZE, "batch_seed": "seed + zero-based first fixture row in batch",
        "source_hashes": {name: ext.digest(RUNTIME / name) for name in ext.SOURCES},
        "run_extension_sha256": ext.digest(Path(ext.__file__)), "sampler_check_sha256": ext.digest(Path(__file__)),
        "predictions_file": "predictions.jsonl",
    }
    for key in ("model_id", "model_revision", "settings", "batch_size"):
        if common[key] != original[key]:
            raise ValueError(f"Expected original 4B thinking-off setting {key}.")
    if any(original["experiment_sha256"][name] != ext.digest(recorded_runtime_file(name)) for name in ext.SOURCES):
        raise ValueError("Model runner or grader source differs from the original expiry experiment.")
    summaries = []
    for name, sampler in CONFIGURATIONS.items():
        for seed in SEEDS:
            directory = directory_root / f"{name}-{seed}"
            expected = dict(common, sampler=name, sampling=sampler, seed=seed)
            if directory.exists() or args.verify:
                ext.verify(directory, expected, cases, protocol)
            else:
                task = argparse.Namespace(checkpoint="4b", seed=seed, output=directory)
                with use_sampler(sampler):
                    ext.run(task, cases, protocol, expected)
            summaries.append(dict(sampler=name, seed=seed, **summarize(directory, cases)))
    print(json.dumps(summaries, indent=2))


if __name__ == "__main__":
    main()
