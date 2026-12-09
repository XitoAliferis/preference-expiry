"""Run a checkpoint, save predictions, or merge the thinking workers."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path

from checkpoints import REVISIONS, download, model_id, snapshot
from protocols import PROTOCOLS

DATASET = Path("data/cases.jsonl")
SEED = 886
BATCH_SIZE = 16
THINKING = next(protocol for protocol in PROTOCOLS if protocol.thinking)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_rows(text):
    rows = {}
    for line in text.splitlines():
        row = json.loads(line)
        key = row["prompt_id"]
        if key in rows:
            raise ValueError(f"Repeated prompt ID {key}")
        rows[key] = row
    return rows


def json_file(path):
    return json.loads(path.read_text())


def save(path, cases, metadata, batches):
    """Write new rows only. A retry uses the original batches and seeds."""
    path.parent.mkdir(parents=True, exist_ok=True)
    meta_path = path.with_suffix(".meta.json")
    with path.open("a+", encoding="utf-8") as file:
        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if meta_path.exists():
            if json_file(meta_path) != metadata:
                raise ValueError(f"Settings changed for {path}. Use a fresh run ID.")
        elif path.stat().st_size:
            raise ValueError(f"Missing metadata for {path}")
        else:
            temp = meta_path.with_suffix(".tmp")
            temp.write_text(json.dumps(metadata, indent=2) + "\n")
            temp.replace(meta_path)

        file.seek(0)
        text = file.read()
        if text and not text.endswith("\n"):
            text = text[:text.rfind("\n") + 1]
            file.truncate(len(text.encode("utf-8")))
        done = read_rows(text)
        expected = {case["prompt_id"] for case in cases}
        if not done.keys() <= expected:
            raise ValueError(f"Unexpected prompt IDs in {path}")

        for rows in batches(done):
            for row in rows:
                key = row["prompt_id"]
                if key not in done:
                    file.write(json.dumps(row) + "\n")
                    done[key] = row
            file.flush()
            os.fsync(file.fileno())
        print(f"{path}: {len(done)} predictions saved")


def case_batches(cases, worker=0, workers=1):
    offsets = range(worker * BATCH_SIZE, len(cases), workers * BATCH_SIZE)
    return [(offset, cases[offset:offset + BATCH_SIZE]) for offset in offsets]


def worker_path(folder, workers, index):
    return folder / f"thinking-{workers}" / f"worker-{index}.jsonl"


def inference(args, cases, folder):
    import torch
    import transformers
    from dataclasses import asdict
    from run_protocol import Runner, SAMPLE_SETTINGS

    command = args.command
    checkpoint = snapshot(args.size)
    if command == "smoke":
        base = snapshot("0.6b")
        for name in ("tokenizer.json", "tokenizer_config.json", "merges.txt", "vocab.json"):
            if sha256(checkpoint / name) != sha256(base / name):
                raise ValueError(f"Tokenizer differs: {name}")
        filename = "generation_config.json"
        if json_file(checkpoint / filename) != json_file(base / filename):
            raise ValueError("Generation defaults differ from Qwen3-0.6B")
        temporal = [case for case in cases if case["kind"] == "temporal"]
        controls = [case for case in cases if case["kind"] == "control"]
        cases = temporal[:8] + controls[:4]
        protocols = PROTOCOLS
    elif command == "shard":
        protocols = (THINKING,)
    else:
        protocols = (PROTOCOLS[args.index],)

    model = Runner(checkpoint)
    print(f"{model_id(args.size)} on {torch.cuda.get_device_name()}")
    sources = ("main.py", "checkpoints.py", "run_protocol.py", "protocols.py", "grade.py")
    worker, workers = (args.index, args.workers) if command == "shard" else (0, 1)
    batches = case_batches(cases, worker, workers)
    assigned = [case for _, batch in batches for case in batch]
    dataset_hash = sha256(args.dataset)
    source_hashes = {name: sha256(Path(name)) for name in sources}
    for protocol in protocols:
        metadata = {
            "protocol": protocol.name,
            "settings": asdict(protocol),
            "sampling": SAMPLE_SETTINGS if protocol.sample else None,
            "dataset_sha256": dataset_hash,
            "model_id": model_id(args.size),
            "model_revision": REVISIONS[args.size],
            "experiment_sha256": source_hashes,
            "seed": SEED,
            "batch_size": BATCH_SIZE,
            "dtype": str(model.model.dtype),
            "torch": torch.__version__,
            "transformers": transformers.__version__,
            "expected_rows": len(cases),
        }

        def predict_missing(done):
            for offset, batch in batches:
                if any(case["prompt_id"] not in done for case in batch):
                    yield model.predict(batch, protocol, SEED + offset)
                    print(f"{protocol.name}: saved batch starting at {offset}")

        path = folder / f"{protocol.name}.jsonl"
        if command == "shard":
            path = worker_path(folder, args.workers, args.index)
        save(path, assigned, metadata, predict_missing)


def merge(args, cases, folder):
    rows = {}
    metadata = None
    for worker in range(args.workers):
        part = worker_path(folder, args.workers, worker)
        info = json_file(part.with_suffix(".meta.json"))
        if metadata is not None and info != metadata:
            raise ValueError(f"Worker settings differ at {part}")
        metadata = info
        results = read_rows(part.read_text())
        batches = case_batches(cases, worker, args.workers)
        expected = {case["prompt_id"] for _, batch in batches for case in batch}
        if results.keys() != expected:
            raise ValueError(f"Wrong case IDs for {part}")
        rows.update(results)
    if metadata["model_id"] != model_id(args.size) or metadata["dataset_sha256"] != sha256(args.dataset):
        raise ValueError("Wrong checkpoint or dataset")
    ordered = [rows[case["prompt_id"]] for case in cases]
    save(folder / f"{THINKING.name}.jsonl", cases, metadata, lambda done: [ordered])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("size", choices=REVISIONS)
    parser.add_argument("run_id")
    parser.add_argument("command", choices=("download", "smoke", "run", "shard", "merge"))
    parser.add_argument("--index", type=int, default=os.getenv("SLURM_ARRAY_TASK_ID"))
    parser.add_argument("--workers", type=int, default=12)
    parser.add_argument("--dataset", type=Path, default=DATASET)
    args = parser.parse_args()
    if not args.run_id.replace("-", "").replace("_", "").isalnum():
        parser.error("Use letters, numbers, hyphens, or underscores for the run ID")
    if args.command == "download":
        download(args.size)
        return

    cases = list(read_rows(args.dataset.read_text()).values())
    if not cases:
        parser.error("The dataset is empty")
    if args.command == "run" and args.index not in range(len(PROTOCOLS)):
        parser.error("A run requires an index from 0 to 13")
    if args.command in ("shard", "merge") and not 1 <= args.workers <= len(case_batches(cases)):
        parser.error("Choose at most one worker per batch")
    if args.command == "shard" and args.index not in range(args.workers):
        parser.error("A shard requires a worker index")

    folder = Path("results") / args.run_id
    if args.command == "merge":
        merge(args, cases, folder)
    else:
        inference(args, cases, folder)


if __name__ == "__main__":
    main()
