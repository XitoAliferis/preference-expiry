"""Use spare time in a matched-device allocation to resume other independent units."""
import argparse
import fcntl
import gc
import json
import os
from pathlib import Path
import subprocess
import time

from .run import FIXTURE, STUDY, configuration, run


def allocation_end():
    end = os.environ.get("SLURM_JOB_END_TIME")
    if end and end.isdigit() and int(end) > time.time():
        return int(end)
    task = f"{os.environ['SLURM_ARRAY_JOB_ID']}_{os.environ['SLURM_ARRAY_TASK_ID']}"
    left = subprocess.run(["squeue", "-h", "-j", task, "-o", "%L"], capture_output=True, text=True)
    if left.returncode:
        return 0
    fields = left.stdout.strip().split(":")
    if len(fields) not in (2, 3) or not all(field.isdigit() for field in fields):
        return 0
    seconds = 0
    for field in fields:
        seconds = seconds * 60 + int(field)
    return time.time() + seconds


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("primary", type=int)
    parser.add_argument("peers", type=int, nargs="+", help="other pending units with the same GPU model")
    parser.add_argument("--output", type=Path, default=STUDY / "outputs")
    args = parser.parse_args()
    _, plan = configuration()
    indices = list(dict.fromkeys([args.primary, *args.peers]))
    if any(not 0 <= i < len(plan) for i in indices):
        raise ValueError("Unit outside the frozen plan")
    if any(plan[i]["environment"] != plan[args.primary]["environment"] for i in indices):
        raise ValueError("A pooled allocation must match every unit's original hardware and software")
    cutoff_rows = [json.loads(line)["query_variant"] == "q2" for line in FIXTURE.read_bytes().splitlines()]
    paths = {}
    for index in indices:
        unit = plan[index]
        dest = args.output / f"{unit['seed']}-{unit['start']:04d}"
        paths[index] = [dest / f"{i:04d}.json" for i in range(unit["start"], unit["end"], 16)
                        if any(cutoff_rows[i:i+16])]
    leases = args.output / ".pool-leases"
    leases.mkdir(parents=True, exist_ok=True)
    deadline = allocation_end()
    while True:
        claimed = False
        for index in indices:
            if index != args.primary and time.time() + 150 >= deadline:
                continue
            with (leases / f"{index}.lock").open("a") as lock:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    continue
                if all(path.is_file() for path in paths[index]):
                    continue
                claimed = True
                print(f"Allocation {os.environ['SLURM_JOB_ID']}, scheduled unit {args.primary}, "
                      f"processing frozen unit {index}", flush=True)
                run(index, args.output)
                gc.collect()
                import torch
                torch.cuda.empty_cache()
        if claimed:
            continue
        if all(path.is_file() for path in paths[args.primary]):
            return
        # Another allocation holds this task's primary unit. If it terminates,
        # the filesystem releases its lease and this process resumes the unit.
        time.sleep(5)


if __name__ == "__main__":
    main()
