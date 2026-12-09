"""Independent CPU verification of model manifests, batch records and raw answers."""
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
from typing import NamedTuple

MODELS = ("0.6b", "1.7b", "4b", "8b")
MODEL_REVISIONS = dict(zip(MODELS, (
    "c1899de289a04d12100db370d81485cdf75e47ca",
    "70d244cc86ccca08cf5af4e1e306ecf908b1ad5e",
    "1cfa9a7208912126459214e8b04321603b3df60c",
    "b968826d9c46dd6066d109eabc6255188de91218",
)))
WORDS = ("Short", "Detailed")
BATCH_SIZE = 16
SAMPLE_SETTINGS = {"temperature": 0.6, "top_p": 0.95, "top_k": 20, "min_p": 0.0}
BATCH_SEED = "seed + zero-based first fixture row in batch"
SOURCE_HASHES = {
    "checkpoints.py": "19bd307e2bd426365809bf2f873546b248ef9c3e5ed25c4a9ba5c35f88dc1b08",
    "run_protocol.py": "32daa56ed949d9f50555136e73e5c431714f261e2e8e7536ec37e7d1d34e5500",
    "protocols.py": "accd951a801206125c3023c59fb8a16a39afd57da4633131993f15e0f069cc30",
    "grade.py": "47be078957eb7a85cd52036fe2600aef1deee46473c1c5ee7b49958c67929c2b",
}

RUNTIME = Path(__file__).resolve().parent
ARCHIVED_RUNNER = "545fd47797e2adeaff70773e0addcae71a6c252bfaa1bf341e87607fecde8a75"


class Condition(NamedTuple):
    suite: str
    model: str
    mode: str
    seed: int
    cap: int


@dataclass(frozen=True)
class Unit:
    condition: Condition
    start: int
    end: int
    output: str


class Observation(NamedTuple):
    correct: bool
    status: str
    tokens: int
    limit: bool


def require(assertion, message):
    if not assertion:
        raise ValueError(message)


def file_hash(path):
    digest = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_json(path):
    with path.open(encoding="utf-8") as stream:
        return json.load(stream)


def read_jsonl(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream]


@lru_cache(maxsize=2)
def source_hashes_for(runner_digest):
    """Bind a raw manifest to either the recorded implementation or this release."""
    if runner_digest == ARCHIVED_RUNNER:
        return SOURCE_HASHES
    require(runner_digest == file_hash(RUNTIME / "infer.py"), "Unknown inference implementation")
    return {name: file_hash(RUNTIME / name) for name in SOURCE_HASHES}


def grade(answer):
    """Independently replay the archived direct-word grading convention."""
    line = next((line.strip() for line in answer.splitlines() if line.strip()), "")
    if line.startswith("**") and line.endswith("**"):
        line = line[2:-2].strip()
    if not line:
        return None, "empty_answer"
    word = next((word for word in WORDS if word.casefold() == line.rstrip(".").casefold()), None)
    return (word, "valid") if word else (None, "malformed_answer")


def grade_raw(raw, mode, limit, special_tokens):
    if mode == "on":
        _, closing, raw = raw.rpartition("</think>")
        if not closing:
            return None, "thinking_truncated" if limit else "missing_thinking_end"
    for token in special_tokens:
        raw = raw.replace(token, "")
    return grade(raw)


def verify_prediction(row, case, condition, special_tokens):
    prompt_id = case["prompt_id"]
    require(row["prompt_id"] == prompt_id, f"Prediction ID/order mismatch at {prompt_id}")
    require(row["gold"] == case["gold"], f"Stored gold disagrees with frozen fixture for {prompt_id}")
    raw, answer = row["raw"], row["answer"]
    tokens, limit = row["generated_tokens"], row["limit"]
    require(isinstance(raw, str), f"Raw generation unavailable for {prompt_id}")
    require(type(tokens) is int and type(limit) is bool and 0 <= tokens <= condition.cap and
            limit == (tokens == condition.cap), f"Invalid token count or cap status for {prompt_id}")
    prediction, status = grade_raw(raw, condition.mode, limit, special_tokens)
    if status in {"thinking_truncated", "missing_thinking_end"}:
        require(answer is None, f"Unexpected stored answer without a thinking delimiter for {prompt_id}")
    else:
        require(isinstance(answer, str) and grade(answer) == (prediction, status),
                f"Independently graded raw text and stored final answer disagree for {prompt_id}")
    require((row["prediction"], row["status"]) == (prediction, status),
            f"Stored prediction/status disagrees with raw regrade for {prompt_id}")
    correct = status == "valid" and prediction == case["gold"]
    require(row["correct"] is correct, f"Stored correctness disagrees with raw regrade for {prompt_id}")
    return Observation(correct, status, tokens, limit)


def verify_batch(directory, start, end, digest, gpu):
    path = directory / "batches" / f"{start:08d}.json"
    batch = read_json(path)
    require(batch["start"] == start and batch["end"] == end and len(batch["rows"]) == end - start,
            f"Invalid saved batch bounds for row {start}")
    require(batch["gpu"]["name"] == gpu, f"GPU type mismatch in saved batch for row {start}")
    payload = "".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n" for row in batch["rows"])
    require(batch["rows_sha256"] == sha256(payload.encode("utf-8")).hexdigest() == digest,
            f"Saved batch rows disagree with final predictions at row {start}")
    return batch["gpu"]["uuid"]


def verify_unit(root, unit, cases, frozen_hash, runner_hash, manifest):
    directory = root / unit.output
    condition = unit.condition
    expected = {
        "schema_version": 1, "runner_sha256": runner_hash, "source_hashes": source_hashes_for(runner_hash),
        "model": condition.model, "mode": condition.mode, "seed": condition.seed, "cap": condition.cap,
        "start": unit.start, "end": unit.end, "count": unit.end - unit.start,
        "fixture_sha256": frozen_hash, "batch_size": BATCH_SIZE, "sampling": SAMPLE_SETTINGS, "batch_seed": BATCH_SEED,
        "model_revision": MODEL_REVISIONS[condition.model], "model_id": f"Qwen/Qwen3-{condition.model.upper()}",
    }
    for key, value in expected.items():
        require(manifest[key] == value, f"Run manifest disagrees on {key}: expected {value!r}")
    environment = manifest["environment"]
    for key in ("torch", "transformers", "cuda", "gpu", "dtype", "generation_config_sha256"):
        require(isinstance(environment[key], str) and environment[key], f"Missing provenance field {key}")
    special_tokens = manifest["special_tokens"]
    require(isinstance(special_tokens, list) and all(isinstance(token, str) and token for token in special_tokens),
            "Missing or invalid tokenizer special-token metadata")

    observations = []
    gpus = Counter()
    digest = sha256()
    with (directory / "predictions.jsonl").open("rb") as stream:
        for start in range(unit.start, unit.end, BATCH_SIZE):
            end = min(start + BATCH_SIZE, unit.end)
            batch_digest = sha256()
            for case in cases[start:end]:
                line = stream.readline()
                require(line, f"Short predictions file before {case['prompt_id']}")
                digest.update(line)
                batch_digest.update(line)
                observations.append(verify_prediction(json.loads(line), case, condition, special_tokens))
            uuid = verify_batch(directory, start, end, batch_digest.hexdigest(), environment["gpu"])
            gpus[uuid or "unavailable"] += 1
        require(not stream.read(1), "Prediction file contains unexpected extra rows")
    require(digest.hexdigest() == manifest["predictions_sha256"], "Prediction checksum mismatch")
    return observations, dict(manifest, batches_by_gpu_uuid=dict(gpus))
