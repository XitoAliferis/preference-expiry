"""Run one or more frozen wording-study bundles with the same checkpoint."""
import argparse
import json

from preference_expiry.runtime.infer import run_unit
from .lock_run import ROOT, verify_repository_lock


def select_bundles(indices):
    verify_repository_lock(ROOT)
    plan = [json.loads(line) for line in (ROOT / "plan.jsonl").read_text().splitlines()]
    if len(indices) != len(set(indices)):
        raise ValueError("Each bundle index must be distinct")
    if any(i < 0 or i >= len(plan) or plan[i]["id"] != i for i in indices):
        raise ValueError(f"Bundle indices must lie in 0–{len(plan) - 1}")
    bundles = [plan[index] for index in indices]
    if len({job["model"] for job in bundles}) != 1:
        raise ValueError("A pooled worker must use the same checkpoint for every bundle")
    return bundles


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("indices", nargs="+", type=int)
    parser.add_argument("--check-only", action="store_true",
                        help="verify bundle identities and frozen inputs without starting inference")
    args = parser.parse_args()
    try:
        bundles = select_bundles(args.indices)
    except ValueError as error:
        parser.error(str(error))
    print(f"Validated {args.indices} for {bundles[0]['model']}", flush=True)
    if args.check_only:
        return
    cache = {}
    for job in bundles:
        for unit in job["units"]:
            run_unit(ROOT / "fixtures/wording.jsonl", job["model"], "on", job["seed"],
                     1536, unit["start"], unit["end"], ROOT / unit["output"], cache)
        print(f"Completed frozen bundle {job['id']}", flush=True)


if __name__ == "__main__":
    main()
