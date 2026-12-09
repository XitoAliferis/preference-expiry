"""Describe 4B and 8B main-study performance by GPU class after CPU verification."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path


def analyze(study):
    report = json.loads((study / "reports/summary.json").read_text())
    fixture = (study / "fixtures/main.jsonl").read_bytes()
    if report["status"] != "complete" or sha256(fixture).hexdigest() != report["frozen_files"]["fixtures/main.jsonl"]:
        raise ValueError("Expected complete verification and the frozen main-study fixture")
    cases = [json.loads(line) for line in fixture.splitlines()]
    units = defaultdict(dict)
    for unit in report["provenance"]:
        if unit["suite"] == "main" and unit["mode"] == "on" and unit["model"] in ("4b", "8b"):
            pair = units[unit["seed"], unit["start"], unit["end"]]
            if unit["model"] in pair:
                raise ValueError(f"Repeated checkpoint shard at {unit['output']}")
            pair[unit["model"]] = unit

    sizes = Counter()
    totals = defaultdict(Counter)
    seen = set()
    for (seed, start, end), pair in sorted(units.items()):
        if set(pair) != {"4b", "8b"}:
            raise ValueError(f"Incomplete checkpoint pair at seed {seed}, offset {start}")
        subset = cases[start:end]
        groups = Counter(c["history_id"] for c in subset)
        central = Counter(c["history_id"] for c in subset if c["query_variant"] == "q2")
        if set(groups.values()) != {12} or any(central[h] != 4 or (seed, h) in seen for h in groups):
            raise ValueError(f"Split or repeated matched history at seed {seed}, offset {start}")
        seen.update((seed, h) for h in groups)
        same = pair["4b"]["environment"]["gpu"] == pair["8b"]["environment"]["gpu"]
        sizes[same] += 1
        totals[same]["histories"] += len(groups)
        for model, unit in pair.items():
            raw = (study / unit["output"] / "predictions.jsonl").read_bytes()
            if sha256(raw).hexdigest() != unit["predictions_sha256"]:
                raise ValueError(f"Prediction checksum mismatch at {unit['output']}")
            rows = [json.loads(line) for line in raw.splitlines()]
            if len(rows) != len(subset):
                raise ValueError(f"Incomplete predictions at {unit['output']}")
            failed_full, failed_switch = set(), set()
            for case, row in zip(subset, rows):
                if case["prompt_id"] != row["prompt_id"] or type(row["correct"]) is not bool:
                    raise ValueError(f"Mismatched grade at {case['prompt_id']}")
                if not row["correct"]:
                    failed_full.add(case["history_id"])
                    if case["query_variant"] == "q2":
                        failed_switch.add(case["history_id"])
            totals[same][model, "12/12"] += len(groups) - len(failed_full)
            totals[same][model, "4/4"] += len(groups) - len(failed_switch)
    if len(units) != 48 or len(seen) != 2304 or {s for s, h in seen} != {886, 1886, 2886}:
        raise ValueError("Incomplete main-study hardware comparison")

    print("Descriptive checkpoint comparison grouped by recorded GPU class (thinking on).")
    print("GPU classes\tShard pairs\tHistory-seed outcomes\tEndpoint\t4B passes\t8B passes\t8B minus 4B (pp)")
    for same, label in ((True, "Same"), (False, "Different")):
        counts = totals[same]
        for endpoint in ("4/4", "12/12"):
            n = counts["histories"]
            a, b = counts["4b", endpoint], counts["8b", endpoint]
            diff = f"{100 * (b - a) / n:+.1f}" if n else "NA"
            print(f"{label}\t{sizes[same]}\t{n}\t{endpoint}\t{a}\t{b}\t{diff}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path, help="extracted verified-study.tar.gz")
    analyze(parser.parse_args().study)
