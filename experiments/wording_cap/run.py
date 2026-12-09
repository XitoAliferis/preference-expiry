"""Run a frozen wording-cap unit, retaining the original full-batch shape."""
import argparse
import json
import os
from dataclasses import replace
from pathlib import Path

from preference_expiry.runtime import checkpoints, infer, protocols
from preference_expiry.runtime.grade import score_answer

STUDY = Path(__file__).resolve().parent
FIXTURE = STUDY.parent / "wording/fixtures/wording.jsonl"
CAP = 4096


def configuration():
    lock = json.loads((STUDY / "freeze.json").read_text())
    for rel, checksum in lock.items():
        if infer.digest((STUDY / rel).read_bytes()) != checksum:
            raise ValueError(f"Frozen source or fixture differs at {rel}")
    return lock, json.loads((STUDY / "plan.json").read_text())


def run(index, output):
    import torch
    from transformers import StoppingCriteria, StoppingCriteriaList

    lock, plan = configuration()
    if not 0 <= index < len(plan):
        raise ValueError("Unknown unit index")
    unit = plan[index]
    fixture = [json.loads(s) for s in FIXTURE.read_bytes().splitlines()]
    snap = checkpoints.snapshot("8b")
    environment = infer.current_environment(snap)
    if environment != unit["environment"]:
        raise ValueError(f"Expected original device/software {unit['environment']}, got {environment}")
    runner = infer.load_runner(snap, {})
    protocol = replace(next(p for p in protocols.PROTOCOLS if p.name == "word_thinking"), max_new_tokens=CAP)
    out = output / f"{unit['seed']}-{unit['start']:04d}"
    out.mkdir(parents=True, exist_ok=True)
    metadata = dict(unit=index, seed=unit["seed"], original_start=unit["start"],
                    original_end=unit["end"], freeze_sha256=infer.digest((STUDY / "freeze.json").read_bytes()),
                    model=checkpoints.model_id("8b"), revision=checkpoints.REVISIONS["8b"],
                    cap=CAP, environment=environment, sampling=infer.SAMPLE_SETTINGS)
    # Assignment is exclusive during an array job; this also protects manual retries.
    import fcntl
    with (out / ".lock").open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        def ordinary_generation(*args, **kwargs):
            input_length = kwargs["input_ids"].shape[1]

            class CompanionLimit(StoppingCriteria):
                def __call__(self, input_ids, scores, **extra):
                    if input_ids.shape[1] - input_length < 1536:
                        return empty_mask
                    return companions

            return original_generate(*args, stopping_criteria=StoppingCriteriaList([CompanionLimit()]), **kwargs)

        original_generate = runner.model.generate
        runner.model.generate = ordinary_generation
        for start in range(unit["start"], unit["end"], 16):
            batch = fixture[start:start + 16]
            targets = [i for i, case in enumerate(batch) if case["query_variant"] == "q2"]
            if not targets:
                continue
            dst = out / f"{start:04d}.json"
            if dst.exists():
                saved = json.loads(dst.read_bytes())
                if saved["metadata"] != metadata or saved["batch_seed"] != unit["seed"] + start:
                    raise ValueError(f"Inconsistent previous work at {dst}")
                if saved["rows_sha256"] != infer.digest(b"".join(map(infer.encoded_json, saved["rows"]))):
                    raise ValueError(f"Corrupted previous results at {dst}")
                infer.validate_rows(saved["rows"], [batch[i] for i in targets], protocol, score_answer, dst)
                print(f"Verified existing batch {dst.name}", flush=True)
                continue
            companions = torch.tensor([i not in targets for i in range(16)], dtype=torch.bool, device="cuda")
            empty_mask = torch.zeros_like(companions)
            replies = runner.predict(batch, protocol, unit["seed"] + start)
            rows = []
            for i in targets:
                reply = replies[i]
                row = {key: reply[key] for key in ("prompt_id","raw","prediction","status","limit","generated_tokens")}
                row.update(gold=batch[i]["gold"], answer=reply.get("answer"), lane=i)
                row["correct"] = row["status"] == "valid" and row["prediction"] == row["gold"]
                rows.append(row)
            infer.validate_rows(rows, [batch[i] for i in targets], protocol, score_answer, dst)
            record = dict(metadata=metadata, offset=start, batch_seed=unit["seed"] + start,
                          gpu=infer.batch_gpu(), slurm_job=os.environ.get("SLURM_JOB_ID"),
                          rows_sha256=infer.digest(b"".join(map(infer.encoded_json, rows))), rows=rows)
            infer.write_atomic(dst, infer.encoded_json(record))
            print(f"Saved {dst.name}: {len(rows)} cutoff answers", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index", type=int)
    parser.add_argument("--output", type=Path, default=STUDY / "outputs")
    args = parser.parse_args()
    run(args.index, args.output)
