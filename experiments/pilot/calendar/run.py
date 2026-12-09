"""Run or verify one checkpoint, mode, and sampling seed on a frozen expiry fixture."""
import argparse
from dataclasses import asdict
import errno
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from ..paths import PILOT, RUNTIME, recorded_runtime_file


BATCH_SIZE = 16
SAMPLING = {"temperature": 0.6, "top_p": 0.95, "top_k": 20, "min_p": 0.0}
SOURCES = ("checkpoints.py", "run_protocol.py", "protocols.py", "grade.py")
WORD_MODES = {"off": "word_sampled", "on": "word_thinking"}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read_cases(path):
    cases = [json.loads(line) for line in path.read_text().splitlines()]
    ids = [case["prompt_id"] for case in cases]
    if not ids or len(set(ids)) != len(ids):
        raise ValueError("Fixture must contain distinct, nonempty cases.")
    if any(case["gold"] not in ("Short", "Detailed") for case in cases):
        raise ValueError("Fixture has a reference outside the supported vocabulary.")
    return cases


def verify(directory, expected, cases, protocol):
    from preference_expiry.runtime.grade import score_answer

    info = json.loads((directory / "manifest.json").read_text())
    historical_digest = "bfebd8d03cba5b9a17e1fb4be370eb657b3721023d0768d70e8daadad3397f27"
    historical = info.get("run_extension_sha256") == historical_digest
    if historical:
        original = PILOT / "provenance/calendar/run_extension.py"
        if digest(original) != historical_digest:
            raise ValueError(f"Historical runner source mismatch: {original}")
        expected = dict(expected, run_extension_sha256=historical_digest,
                        source_hashes={name: digest(recorded_runtime_file(name)) for name in SOURCES})
        if "sampler_check_sha256" in expected:
            expected["sampler_check_sha256"] = digest(PILOT / "provenance/calendar/sampler_check.py")
    for key, value in expected.items():
        if info.get(key) != value:
            raise ValueError(f"Manifest disagrees on {key} in {directory}")
    predictions = directory / "predictions.jsonl"
    if digest(predictions) != info["predictions_sha256"]:
        raise ValueError(f"Prediction digest mismatch in {directory}")
    rows = [json.loads(line) for line in predictions.read_text().splitlines()]
    if len(rows) != len(cases):
        raise ValueError(f"Wrong prediction count in {directory}")
    for case, row in zip(cases, rows):
        if row["prompt_id"] != case["prompt_id"]:
            raise ValueError(f"Prediction order or ID mismatch in {directory}")
        if type(row["generated_tokens"]) is not int or not 0 <= row["generated_tokens"] <= protocol.max_new_tokens:
            raise ValueError(f"Invalid token count for {row['prompt_id']}")
        if type(row["limit"]) is not bool or row["limit"] != (row["generated_tokens"] == protocol.max_new_tokens):
            raise ValueError(f"Token limit disagrees with count for {row['prompt_id']}")
        if not historical:
            raw = row.get("raw")
            if not isinstance(raw, str) or (protocol.thinking and
                    ("</think>" in raw) != (row["answer"] is not None)):
                raise ValueError(f"Invalid raw generation for {row['prompt_id']}")
        if row["answer"] is None:
            expected_status = "thinking_truncated" if row["limit"] else "missing_thinking_end"
            if not protocol.thinking or row["prediction"] is not None or row["status"] != expected_status:
                raise ValueError(f"Inconsistent missing answer for {row['prompt_id']}")
        else:
            word, status, *_ = score_answer(row["answer"], protocol, [])
            if (word, status) != (row["prediction"], row["status"]):
                raise ValueError(f"Regrading disagrees for {row['prompt_id']}")
        correct = row["status"] == "valid" and row["prediction"] == case["gold"]
        if row["correct"] is not correct:
            raise ValueError(f"Incorrect score for {row['prompt_id']}")
    print(f"Verified {directory}: {len(rows)} predictions", flush=True)


def run(args, cases, protocol, expected):
    import torch
    import transformers
    from preference_expiry.runtime.checkpoints import snapshot
    from preference_expiry.runtime.run_protocol import Runner, SAMPLE_SETTINGS

    if SAMPLING != SAMPLE_SETTINGS or not protocol.sample or protocol.max_new_tokens != 1536:
        raise ValueError("Project decoding settings differ from the frozen extension settings.")
    checkpoint = snapshot(args.checkpoint)
    if not checkpoint.is_dir():
        raise FileNotFoundError(f"Missing pinned checkpoint {checkpoint}")
    runner = Runner(checkpoint)
    directory = args.output
    directory.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=f".{directory.name}-", dir=directory.parent) as temp:
        stage = Path(temp)
        predictions = stage / "predictions.jsonl"
        with predictions.open("w", encoding="utf-8") as out:
            for offset in range(0, len(cases), BATCH_SIZE):
                batch = cases[offset:offset + BATCH_SIZE]
                replies = runner.predict(batch, protocol, args.seed + offset)
                if len(replies) != len(batch):
                    raise ValueError("Incomplete inference batch")
                for case, reply in zip(batch, replies):
                    if case["prompt_id"] != reply["prompt_id"]:
                        raise ValueError("Unexpected prompt ID from model runner")
                    row = {key: reply[key] for key in
                           ("prompt_id", "prediction", "status", "limit", "generated_tokens", "raw")}
                    row["answer"] = reply.get("answer")
                    row["correct"] = row["status"] == "valid" and row["prediction"] == case["gold"]
                    out.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
                out.flush()
                print(f"{directory.name}: {offset + len(batch)}/{len(cases)}", flush=True)
        info = dict(expected, predictions_sha256=digest(predictions), torch=str(torch.__version__),
                    transformers=transformers.__version__, gpu=torch.cuda.get_device_name(),
                    dtype=str(runner.model.dtype), generation_config_sha256=digest(checkpoint / "generation_config.json"))
        (stage / "manifest.json").write_text(json.dumps(info, indent=2) + "\n")
        verify(stage, expected, cases, protocol)
        try:
            stage.rename(directory)
        except OSError as error:
            if error.errno not in (errno.EEXIST, errno.ENOTEMPTY):
                raise
            verify(directory, expected, cases, protocol)


def prepare_cell(fixture, checkpoint, mode, seed):
    from preference_expiry.runtime.checkpoints import REVISIONS, model_id
    from preference_expiry.runtime.protocols import PROTOCOLS

    cases = read_cases(fixture)
    protocol = next(item for item in PROTOCOLS if item.name == WORD_MODES[mode])
    expected = {
        "checkpoint": checkpoint, "mode": mode, "seed": seed,
        "fixture_sha256": digest(fixture), "count": len(cases),
        "model_id": model_id(checkpoint), "model_revision": REVISIONS[checkpoint],
        "settings": asdict(protocol), "sampling": SAMPLING, "batch_size": BATCH_SIZE,
        "batch_seed": "seed + zero-based first fixture row in batch",
        "source_hashes": {name: digest(RUNTIME / name) for name in SOURCES},
        "run_extension_sha256": digest(Path(__file__)), "predictions_file": "predictions.jsonl",
    }
    return cases, protocol, expected


def verify_cell(fixture, checkpoint, mode, seed, directory):
    cases, protocol, expected = prepare_cell(fixture, checkpoint, mode, seed)
    verify(directory, expected, cases, protocol)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path, required=True)
    parser.add_argument("--checkpoint", choices=("0.6b", "1.7b", "4b", "8b"), required=True)
    parser.add_argument("--mode", choices=WORD_MODES, required=True)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True, help="Dedicated directory for this run")
    parser.add_argument("--verify", action="store_true", help="Verify saved outputs on a CPU")
    args = parser.parse_args()
    cases, protocol, expected = prepare_cell(args.fixture, args.checkpoint, args.mode, args.seed)
    if args.verify or args.output.exists():
        verify(args.output, expected, cases, protocol)
    else:
        run(args, cases, protocol, expected)


if __name__ == "__main__":
    main()
