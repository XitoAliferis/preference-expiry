"""Run a Slurm array element from a frozen registry, retaining a loaded model."""
import argparse
import hashlib
import json
from pathlib import Path

from preference_expiry.runtime.infer import LEGACY_FIXTURE_SHA256, run_unit


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check-only", action="store_true", help="validate the bundle without loading a model")
    parser.add_argument("--index", type=int, required=True)
    parser.add_argument("--registry", required=True, choices=("legacy", "main"))
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    bundle = root / "bundles" / f"{args.registry}.jsonl"
    freeze = root / "freeze.json"
    if args.registry == "legacy" and not freeze.exists():
        # plan.py --legacy-only can run before the full registry is frozen.
        hashes = {"fixtures/legacy.jsonl": LEGACY_FIXTURE_SHA256,
                  "bundles/legacy.jsonl": "003a8bced87618c33d20dcf84efbf0bd4372b1c364c083d9ee4d9d7365377fa4"}
    else:
        hashes = json.loads(freeze.read_text())["files"]
    contents = bundle.read_bytes()
    if hashlib.sha256(contents).hexdigest() != hashes[str(bundle.relative_to(root))]:
        raise RuntimeError(f"Bundle definition changed: {bundle}")
    jobs = contents.splitlines()
    if not 0 <= args.index < len(jobs):
        parser.error(f"--index must be between 0 and {len(jobs) - 1} for the {args.registry} registry")
    job = json.loads(jobs[args.index])
    fixture_paths = {}
    cache = {}
    for unit in job["units"]:
        suite = unit["suite"]
        if suite not in fixture_paths:
            f = root/"fixtures"/f"{suite}.jsonl"
            expected = hashes[str(f.relative_to(root))]
            if hashlib.sha256(f.read_bytes()).hexdigest() != expected:
                raise RuntimeError(f"Fixture changed: {f}")
            fixture_paths[suite] = f
        if args.check_only:
            continue
        print(f"Starting {unit['output']}", flush=True)
        run_unit(fixture=fixture_paths[suite], model=unit["model"],
                 mode=unit["mode"], seed=unit["seed"], cap=unit["cap"], start=unit["start"],
                 end=unit["end"], output=root/unit["output"], runner_cache=cache)
    if args.check_only:
        print(f"Validated {len(job['units'])} units in {args.registry}/{args.index}")
        return
    print(f"Bundle complete: {args.registry}/{args.index}", flush=True)


if __name__ == "__main__":
    main()
