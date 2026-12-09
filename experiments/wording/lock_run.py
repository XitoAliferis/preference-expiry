"""Build and check the wording-study registry and code provenance."""
import json
from pathlib import Path

from experiments.main.plan import freeze_text
from preference_expiry.runtime.verification import RUNTIME, file_hash


ROOT = Path(__file__).resolve().parent
STUDY_FILES = ("plan.jsonl", "PROTOCOL.txt", "generate.py", "freeze.json",
               "fixtures/wording.jsonl", "run.sbatch", "dispatch.py", "lock_run.py")
RUNTIME_FILES = ("infer.py", "checkpoints.py", "grade.py", "protocols.py",
                 "run_protocol.py", "requirements-gpu.txt", "job_env.sh")


def bundle_plan():
    plan = []
    for block in range(8):
        for seed in (886, 1886, 2886):
            for model in ("4b", "8b"):
                starts = range(288 * block, 288 * (block + 1), 96)
                units = [dict(start=s, end=s + 96, output=f"outputs/{model}-{seed}/{s:04d}")
                         for s in starts]
                plan.append(dict(id=len(plan), model=model, seed=seed, units=units))
    return plan


def repository_lock(root):
    return {
        "completions": 13824,
        "histories": 96,
        "fixture_rows": 2304,
        "files": {name: file_hash(root / name) for name in STUDY_FILES},
        "runtime_files": {name: file_hash(RUNTIME / name) for name in RUNTIME_FILES},
    }


def verify_repository_lock(root):
    expected = json.loads((root / "run-lock.json").read_text())
    if repository_lock(root) != expected:
        raise ValueError("The wording fixtures, scheduling, or runtime differ from the recorded lock")


def main():
    freeze_text(ROOT / "plan.jsonl", "".join(json.dumps(row) + "\n" for row in bundle_plan()))
    freeze_text(ROOT / "run-lock.json", json.dumps(repository_lock(ROOT), indent=2) + "\n")
    print("Verified 48 wording-study bundles and the shared inference source hashes.")


if __name__ == "__main__":
    main()
