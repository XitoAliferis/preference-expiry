"""Run or resume one aligned slice of a frozen CS 886 inference fixture."""

import argparse
from collections.abc import MutableMapping
from dataclasses import replace
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile


from . import checkpoints, protocols
from .grade import score_answer


RUNTIME = Path(__file__).resolve().parent
BATCH_SIZE = 16
MODELS = ("0.6b", "1.7b", "4b", "8b")
PROTOCOL_NAMES = {"off": "word_sampled", "on": "word_thinking"}
SAMPLE_SETTINGS = {"temperature": 0.6, "top_p": 0.95, "top_k": 20, "min_p": 0.0}
SOURCES = ("checkpoints", "run_protocol", "protocols", "grade")
WORDS = ("Short", "Detailed")
LEGACY_FIXTURE_SHA256 = "78e99d990c60347eaf53938fe797724de36ca562b96f086e0e0743b0b7cacffe"
LEGACY_GPU = "NVIDIA RTX 6000 Ada Generation"


def digest(data: bytes) -> str:
    return sha256(data).hexdigest()


def encoded_json(value) -> bytes:
    return (json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")


def write_atomic(path: Path, data: bytes) -> None:
    temporary_path = None
    try:
        with NamedTemporaryFile(dir=path.parent, prefix=f".{path.name}-", delete=False) as handle:
            temporary_path = Path(handle.name)
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        temporary_path.replace(path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def validate_rows(rows, cases, protocol, grader, source: Path) -> None:
    if len(rows) != len(cases):
        raise ValueError(f"Unexpected row count in {source}")
    for row, case in zip(rows, cases):
        if row["prompt_id"] != case["prompt_id"] or row["gold"] != case["gold"]:
            raise ValueError(f"Fixture disagrees with {source} at {case['prompt_id']}")
        tokens = row["generated_tokens"]
        limit = row["limit"]
        if (type(tokens) is not int or not 0 <= tokens <= protocol.max_new_tokens
                or type(limit) is not bool or limit != (tokens == protocol.max_new_tokens)):
            raise ValueError(f"Inconsistent token count or limit in {source} at {case['prompt_id']}")
        raw = row["raw"]
        answer = row["answer"]
        if not isinstance(raw, str):
            raise ValueError(f"Invalid raw completion in {source} at {case['prompt_id']}")
        if answer is None and protocol.thinking:
            prediction = None
            status = "thinking_truncated" if limit else "missing_thinking_end"
        elif isinstance(answer, str):
            prediction, status, *_ = grader(answer, protocol, [])
        else:
            raise ValueError(f"Invalid answer in {source} at {case['prompt_id']}")
        correct = status == "valid" and prediction == case["gold"]
        if (row["prediction"], row["status"]) != (prediction, status) or row["correct"] is not correct:
            raise ValueError(f"Regrading failed in {source} at {case['prompt_id']}")


def read_batch(path, offset, cases, protocol, grader, expected_gpu):
    batch = json.loads(path.read_bytes())
    rows = batch["rows"]
    if (batch["start"] != offset or batch["end"] != offset + len(cases) or batch["gpu"]["name"] != expected_gpu
            or batch["rows_sha256"] != digest(b"".join(map(encoded_json, rows)))):
        raise ValueError(f"Batch boundaries or row checksum disagree in {path}")
    validate_rows(rows, cases, protocol, grader, path)
    return rows


def current_environment(snapshot):
    import torch
    import transformers

    if not torch.cuda.is_available():
        raise RuntimeError("A CUDA GPU is required for missing predictions")
    return {
        "torch": str(torch.__version__),
        "transformers": transformers.__version__,
        "cuda": torch.version.cuda,
        "gpu": torch.cuda.get_device_name(),
        "dtype": str(torch.float16),
        "generation_config_sha256": digest((snapshot / "generation_config.json").read_bytes()),
    }


def batch_gpu():
    import torch

    properties = torch.cuda.get_device_properties(0)
    uuid = getattr(properties, "uuid", None)
    return {"name": properties.name, "uuid": str(uuid) if uuid else None}


def load_runner(snapshot, runner_cache):
    import torch

    if runner_cache.get("snapshot") != snapshot:
        if "runner" in runner_cache:
            runner_cache.clear()
            torch.cuda.empty_cache()
        from . import run_protocol as archived
        if archived.SAMPLE_SETTINGS != SAMPLE_SETTINGS:
            raise ValueError("Archived sampling settings differ from the frozen settings")
        runner_cache.update(snapshot=snapshot, runner=archived.Runner(snapshot))
    return runner_cache["runner"]


def complete_predictions(path, runner, cases, protocol, batch_seed, grader):
    replies = runner.predict(cases, protocol, batch_seed)
    if len(replies) != len(cases):
        raise ValueError(f"Incomplete inference batch for {path}")
    rows = []
    for reply, case in zip(replies, cases):
        row = {key: reply[key] for key in (
            "prompt_id", "raw", "prediction", "status", "limit", "generated_tokens",
        )}
        row.update(gold=case["gold"], answer=reply.get("answer"))
        row["correct"] = row["status"] == "valid" and row["prediction"] == row["gold"]
        rows.append(row)
    validate_rows(rows, cases, protocol, grader, path)
    return rows


def run_unit(fixture, model, mode, seed, cap, start, end, output,
             runner_cache: MutableMapping | None = None):
    """Run [start, end) from the original fixture order and return the manifest."""
    fixture = Path(fixture)
    output = Path(output)
    if model not in MODELS or mode not in PROTOCOL_NAMES or cap <= 0 or seed < 0:
        raise ValueError("Invalid model, thinking mode, token cap, or seed")
    fixture_bytes = fixture.read_bytes()
    cases = [json.loads(line) for line in fixture_bytes.splitlines()]
    if not 0 <= start < end <= len(cases) or start % BATCH_SIZE or (end % BATCH_SIZE and end != len(cases)):
        raise ValueError("The slice must begin and end on original batch boundaries or end at fixture EOF")
    if len({case["prompt_id"] for case in cases}) != len(cases) or any(case["gold"] not in WORDS for case in cases):
        raise ValueError("Fixture must contain distinct prompt IDs and valid reference preferences")

    grader = score_answer
    archived_protocol = next(item for item in protocols.PROTOCOLS if item.name == PROTOCOL_NAMES[mode])
    if (archived_protocol.layout != "no_list" or archived_protocol.answer_type != "word"
            or archived_protocol.thinking != (mode == "on") or not archived_protocol.sample
            or archived_protocol.method != "generate" or archived_protocol.max_new_tokens != 1536):
        raise ValueError("Archived protocol disagrees with the frozen direct-word settings")
    protocol = replace(archived_protocol, max_new_tokens=cap)
    expected = {
        "schema_version": 1,
        "runner_sha256": digest(Path(__file__).read_bytes()),
        "source_hashes": {f"{name}.py": digest((RUNTIME / f"{name}.py").read_bytes()) for name in SOURCES},
        "fixture_sha256": digest(fixture_bytes),
        "model": model,
        "model_id": checkpoints.model_id(model),
        "model_revision": checkpoints.REVISIONS[model],
        "mode": mode,
        "seed": seed,
        "cap": cap,
        "start": start,
        "end": end,
        "count": end - start,
        "batch_size": BATCH_SIZE,
        "sampling": SAMPLE_SETTINGS,
        "batch_seed": "seed + zero-based first fixture row in batch",
    }
    output.mkdir(parents=True, exist_ok=True)
    with (output / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return run_locked(output, expected, checkpoints.snapshot(model), cases, protocol, grader,
                          {} if runner_cache is None else runner_cache)


def run_locked(output, expected, snapshot, cases, protocol, grader, runner_cache):
    manifest_path = output / "manifest.json"
    predictions_path = output / "predictions.jsonl"
    batch_dir = output / "batches"
    start, end = expected["start"], expected["end"]
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_bytes())
        for key, value in expected.items():
            if manifest.get(key) != value:
                raise ValueError(f"Manifest disagrees on {key} in {output}")
        if "predictions_sha256" in manifest:
            predictions = predictions_path.read_bytes()
            if digest(predictions) != manifest["predictions_sha256"]:
                raise ValueError(f"Prediction checksum disagrees in {output}")
            validate_rows([json.loads(line) for line in predictions.splitlines()],
                          cases[start:end], protocol, grader, predictions_path)
            print(f"Verified completed unit {output}: {end - start} predictions", flush=True)
            return manifest
    else:
        if predictions_path.exists() or (batch_dir.exists() and any(batch_dir.iterdir())):
            raise ValueError(f"Output exists without a run manifest in {output}")
        environment = current_environment(snapshot)
        if (expected["fixture_sha256"] == LEGACY_FIXTURE_SHA256 and expected["cap"] == 4096
                and environment["gpu"] != LEGACY_GPU):
            raise ValueError(f"The paired calendar replication requires {LEGACY_GPU}")
        manifest = dict(expected, environment=environment)
        write_atomic(manifest_path, encoded_json(manifest))

    batch_dir.mkdir(exist_ok=True)
    runner = None
    all_rows = []
    for offset in range(start, end, BATCH_SIZE):
        batch_cases = cases[offset:min(offset + BATCH_SIZE, end)]
        path = batch_dir / f"{offset:08d}.json"
        if path.exists():
            rows = read_batch(path, offset, batch_cases, protocol, grader, manifest["environment"]["gpu"])
        else:
            if runner is None:
                if current_environment(snapshot) != manifest["environment"]:
                    raise ValueError(f"Resume requires the recorded inference environment in {output}")
                runner = load_runner(snapshot, runner_cache)
                if str(runner.model.dtype) != manifest["environment"]["dtype"]:
                    raise ValueError("Runner model dtype differs from the recorded inference environment")
                special_tokens = runner.tokenizer.all_special_tokens
                if "special_tokens" not in manifest:
                    manifest["special_tokens"] = special_tokens
                    write_atomic(manifest_path, encoded_json(manifest))
                elif manifest["special_tokens"] != special_tokens:
                    raise ValueError("Tokenizer special tokens differ from the archived run")
            rows = complete_predictions(path, runner, batch_cases, protocol, expected["seed"] + offset, grader)
            batch = {"start": offset, "end": offset + len(rows), "gpu": batch_gpu(),
                     "rows_sha256": digest(b"".join(map(encoded_json, rows))), "rows": rows}
            write_atomic(path, encoded_json(batch))
            print(f"{output.name}: saved rows {offset}–{offset + len(rows) - 1}", flush=True)
        all_rows.extend(rows)

    predictions = b"".join(map(encoded_json, all_rows))
    write_atomic(predictions_path, predictions)
    manifest["predictions_sha256"] = digest(predictions)
    write_atomic(manifest_path, encoded_json(manifest))
    print(f"Completed unit {output}: {len(all_rows)} predictions", flush=True)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--model", choices=MODELS, required=True)
    parser.add_argument("--mode", choices=PROTOCOL_NAMES, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--cap", type=int, required=True)
    parser.add_argument("--start", type=int, required=True)
    parser.add_argument("--end", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    run_unit(**vars(parser.parse_args()))


if __name__ == "__main__":
    main()
