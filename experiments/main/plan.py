"""Freeze the main-study trial registry and produce load-balanced task bundles."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parent
MODELS = ("4b", "8b", "1.7b", "0.6b")
SEEDS = (886, 1886, 2886)
COUNTS = {"main": 9216, "component": 3072, "inclusion": 1152, "status": 256}


def serialize(value):
    return json.dumps(value, separators=(",", ":"), sort_keys=True) + "\n"


def freeze_text(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_text() != content:
            raise RuntimeError(f"Conflicting frozen file: {path}")
        return
    # Link a complete file into place without replacing another planner's freeze.
    with TemporaryDirectory(dir=path.parent) as stage:
        prepared = Path(stage) / path.name
        prepared.write_text(content)
        try:
            os.link(prepared, path)
        except FileExistsError:
            if path.read_text() != content:
                raise RuntimeError(f"Conflicting frozen file: {path}")


def units_for(suite, model, seed, start, end):
    cap = 4096 if suite == "legacy" else 1536
    for mode in (("on",) if suite == "legacy" else ("off", "on")):
        yield dict(suite=suite, model=model, seed=seed, cap=cap, mode=mode,
                   start=start, end=end,
                   output=f"outputs/{suite}/{model}/{mode}/{seed}/{start:06d}-{end:06d}")


def legacy_jobs():
    return [{"tier": 1, "block": -1, "units": list(units_for("legacy", "4b", seed, 0, 192))}
            for seed in SEEDS[:2]]


def main_jobs():
    jobs = []
    for block in range(8):
        main_tier = 1 if block < 4 else (2 if block < 6 else 3)
        for mi, model in enumerate(MODELS):
            for si, seed in enumerate(SEEDS):
                # Group paired native modes so they share a physical GPU and weight load.
                tasks = {}
                for suite, total in COUNTS.items():
                    width = total // 8
                    start = block * width
                    tier = main_tier if suite in ("main", "component") else (1 if model == "4b" else 2)
                    ends = (start + width // 2, start + width) if suite == "main" else (start + width,)
                    for i, end in enumerate(ends):
                        lane = i if suite == "main" else 2
                        tasks.setdefault((tier, lane), []).extend(units_for(suite, model, seed, start, end))
                        start = end
                for (tier, lane), units in tasks.items():
                    jobs.append(dict(tier=tier, block=block, lane=lane, model=model, seed=seed,
                                     sort=(tier, block, lane, (mi+si)%4, si), units=units))
    return sorted(jobs, key=lambda j: j["sort"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--legacy-only", action="store_true")
    args = parser.parse_args()
    legacy = legacy_jobs()
    freeze_text(ROOT/"bundles/legacy.jsonl", "".join(map(serialize, legacy)))
    if args.legacy_only:
        return
    for suite, count in COUNTS.items():
        path = ROOT/"fixtures"/f"{suite}.jsonl"
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        if len(rows) != count or any(r["block"] != i // (count//8) for i,r in enumerate(rows)):
            raise ValueError(f"{suite}: incorrect count or block order")
    jobs = main_jobs()
    for i, job in enumerate(jobs):
        job["id"] = i
        del job["sort"]
    units = [u for job in legacy+jobs for u in job["units"]]
    assert len({u["output"] for u in units}) == len(units)
    total = sum(u["end"]-u["start"] for u in units)
    assert total == 329088
    freeze_text(ROOT/"bundles/main.jsonl", "".join(map(serialize, jobs)))
    freeze_text(ROOT/"plan.jsonl", "".join(map(serialize, units)))
    files = ["plan.jsonl", "bundles/main.jsonl", "bundles/legacy.jsonl"] + [
        f"fixtures/{s}.jsonl" for s in [*COUNTS, "legacy"]]
    hashes = {f: hashlib.sha256((ROOT/f).read_bytes()).hexdigest() for f in files}
    freeze_text(ROOT/"freeze.json", json.dumps(dict(files=hashes, completions=total), indent=2)+"\n")
    for tier in (1,2,3):
        subset = [j for j in legacy+jobs if j["tier"] == tier]
        print(tier, len(subset), sum(u["end"]-u["start"] for j in subset for u in j["units"]))
    print(f"{len(jobs)} main bundles, {len(legacy)} legacy bundles, {len(units)} units, {total} completions")


if __name__ == "__main__":
    main()
