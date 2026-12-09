"""Regrade both token ceilings, check original batch positions and reproduce the paired estimates."""
import argparse
from collections import Counter, defaultdict
from itertools import product
import json
from pathlib import Path
from random import Random

from preference_expiry.runtime import infer, verification as replay
from experiments.wording.verify import SEEDS, FAMILIES, MEANINGS, ORDERS, STRATA, SPECIAL_TOKENS, verify_fixture
from .run import CAP, FIXTURE, STUDY, configuration

OLD = 1536
CAPS = (OLD, CAP)
STRATIFIED_DRAWS = 20000


def require(value, message):
    if not value:
        raise ValueError(message)


def original_rows(root, unit):
    src = root / "outputs" / f"8b-{unit['seed']}" / f"{unit['start']:04d}"
    require(replay.file_hash(src / "manifest.json") == unit["manifest_sha256"], f"Original manifest differs at {src}")
    manifest = replay.read_json(src / "manifest.json")
    require((manifest["environment"], manifest["special_tokens"]) == (unit["environment"], SPECIAL_TOKENS),
            f"Original environment differs at {src}")
    path = src / "predictions.jsonl"
    require(replay.file_hash(path) == manifest["predictions_sha256"], f"Original predictions differ at {src}")
    rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    require(len(rows) == unit["end"] - unit["start"], f"Original unit length differs at {src}")
    return rows


def pool_assignments(root, plan):
    """Map each pooled Slurm job to the units it was allowed to process."""
    jobs = defaultdict(set)
    path = root / "pool-execution.json"
    if path.exists():
        operations = replay.read_json(path)
        require(operations["driver_sha256"] == replay.file_hash(STUDY / "pool.py"), "Pool runner differs")
        for assignment in operations["assignments"]:
            scheduled = assignment["scheduled_unit"]
            processed = assignment["processed_unit"]
            job = str(assignment["slurm_job"])
            require(scheduled in range(len(plan)) and processed in range(len(plan)) and job.isdigit(),
                    "Invalid recorded pool assignment")
            require(plan[scheduled]["environment"] == plan[processed]["environment"], "Pool mixes GPU environments")
            jobs[job].add(processed)
    return jobs


def text_match(original, rerun):
    if original["limit"]:
        return "at_original_ceiling", rerun["raw"].startswith(original["raw"]) and rerun["generated_tokens"] >= OLD
    return "finished_below_original_ceiling", all(rerun[k] == original[k] for k in ("raw", "generated_tokens"))


def read_paired(root, original_root):
    _, plan = configuration()
    for name in ("freeze.json","PROTOCOL.txt","plan.json"):
        require((root / name).read_bytes() == (STUDY / name).read_bytes(), f"Archive freeze differs at {name}")
    fixture = [json.loads(line) for line in FIXTURE.read_bytes().splitlines()]
    require((original_root / "fixtures/wording.jsonl").read_bytes() == FIXTURE.read_bytes(),
            "Original and higher-cap fixtures differ")
    verify_fixture(fixture)
    history_strata = {r["history_id"]: r["inclusion_stratum"] for r in fixture}
    responses = {}
    all_paths = set()
    devices = Counter()
    same = Counter()
    pool_jobs = pool_assignments(root, plan)
    for index, unit in enumerate(plan):
        seed, first, end, env = (unit[k] for k in ("seed","start","end","environment"))
        old = original_rows(original_root, unit)
        expected = dict(unit=index, seed=seed, original_start=first, original_end=end,
                        freeze_sha256=replay.file_hash(STUDY / "freeze.json"), model="Qwen/Qwen3-8B",
                        revision=replay.MODEL_REVISIONS["8b"], cap=CAP, environment=env, sampling=replay.SAMPLE_SETTINGS)
        for offset in range(first, end, 16):
            lanes = [i for i, case in enumerate(fixture[offset:offset+16]) if case["query_variant"] == "q2"]
            if not lanes:
                continue
            path = root / "outputs" / f"{seed}-{first:04d}" / f"{offset:04d}.json"
            all_paths.add(path)
            batch = replay.read_json(path)
            high = batch["rows"]
            require(batch["metadata"] == expected and batch["offset"] == offset and
                    batch["batch_seed"] == seed + offset, f"Run provenance mismatch at {path}")
            require(batch["gpu"]["name"] == env["gpu"] and batch["gpu"]["uuid"] and str(batch["slurm_job"]).isdigit(),
                    f"Missing or mismatched execution provenance at {path}")
            job = str(batch["slurm_job"])
            if job in pool_jobs:
                require(index in pool_jobs[job], f"Unrecorded pooled execution at {path}")
            require([r["lane"] for r in high] == lanes, f"Original lane mismatch at {path}")
            checksum = infer.digest(b"".join(map(infer.encoded_json, high)))
            require(batch["rows_sha256"] == checksum, f"Batch row checksum mismatch at {path}")
            for lane, high_row in zip(lanes, high):
                row = fixture[offset + lane]
                low_row = old[offset + lane - first]
                key = (seed, row["history_id"], row["phrasing"], row["semantics"], row["order"])
                require(key not in responses, f"Repeated target at {path}")
                results = {}
                for cap, output in zip(CAPS,(low_row, high_row)):
                    condition = replay.Condition("wording", "8b", "on", seed, cap)
                    results[cap] = replay.verify_prediction(output, row, condition, SPECIAL_TOKENS)
                responses[key] = results
                same[text_match(low_row, high_row)] += 1
                devices[env["gpu"]] += 1
    require(all_paths == set((root / "outputs").glob("*/*.json")), "Missing or unexpected batch paths")
    require(set(responses) == set(product(SEEDS, history_strata, FAMILIES, MEANINGS, ORDERS)),
            "Expected the complete 96-history, 3-seed, 8-variant design")
    metadata = dict(cutoff_prompts=768, completions_per_cap=len(responses), histories=len(history_strata),
                    seeds=list(SEEDS), original_batch_size=16, batches=len(all_paths),
                    completions_by_gpu_model=dict(sorted(devices.items())),
                    original_text_match={k:dict(matched=same[k,True],different=same[k,False]) for k in
                                         ("at_original_ceiling","finished_below_original_ceiling")})
    return responses, history_strata, metadata


def interval(draws):
    values = sorted(draws)
    def quantile(p):
        i = p * (len(values)-1)
        lower = int(i)
        return round(values[lower] + (i-lower)*(values[min(lower+1,len(values)-1)]-values[lower]), 4)
    return [quantile(.025),quantile(.975)]


def summarize(responses, strata, metadata):
    passes = Counter()
    possible = Counter()
    by_meaning = defaultdict(Counter)
    outcomes = defaultdict(Counter)
    transitions = defaultdict(Counter)
    for (seed, history, form, meaning, order), pair in responses.items():
        for cap, obs in pair.items():
            trial = (cap, history, form, seed)
            passes[trial] += obs.correct
            possible[trial] += obs.correct or obs.status != "valid"
            by_meaning[cap,form,meaning][seed,history] += obs.correct
            outcome = "correct" if obs.correct else "wrong_valid_label" if obs.status == "valid" else obs.status
            outcomes[cap,form][outcome] += 1
            if cap == CAP and pair[OLD].status == "thinking_truncated":
                transitions[form][outcome] += 1

    def complete(cap, history, form, seed):
        return passes[cap, history, form, seed] == 4

    cells = {}
    for cap in CAPS:
        cells[cap] = {}
        for form in FAMILIES:
            counts = [sum(complete(cap,h,form,s) for h in strata) for s in SEEDS]
            cells[cap][form] = dict(passes_by_seed=counts, passes=sum(counts),
                                    history_seed_evaluations=len(SEEDS)*len(strata),
                                    cutoff_answers=dict(sorted(outcomes[cap,form].items())),
                                    ceiling_if_all_invalid_correct=sum(possible[cap,h,form,s] == 4
                                                                       for h in strata for s in SEEDS),
                                    two_order_passes_by_meaning={
                                        m:sum(n == 2 for n in by_meaning[cap,form,m].values()) for m in MEANINGS
                                    })
    groups = []
    for s in STRATA:
        group = []
        for h in sorted(h for h in strata if strata[h] == s):
            group.append(tuple(sum(complete(c,h,"attached",seed)-complete(c,h,"sentence",seed)
                                   for seed in SEEDS) for c in CAPS))
        require(len(group) == 32, f"Wrong stratum size for {s}")
        groups.append(group)
    n = len(SEEDS) * len(strata)
    low, high = (sum(v[i] for g in groups for v in g) for i in range(2))
    samples = {k:[] for k in ("gap_1536","gap_4096","gap_change")}
    rng = Random(886)
    for _ in range(STRATIFIED_DRAWS):
        lo = hi = 0
        for group in groups:
            for _ in range(len(group)):
                a,b = rng.choice(group)
                lo += a
                hi += b
        for key, value in zip(samples,(lo,hi,hi-lo)):
            samples[key].append(100*value/n)
    contrasts = {key:dict(difference_pp=round(100*cnt/n,4), ci95_pp=interval(samples[key]))
                 for key,cnt in zip(samples,(low,high,high-low))}
    return dict(verification=metadata, four_answer_cutoff_passes=cells,
                attached_minus_sentence=contrasts, original_thinking_truncations_at_4096={
                    f:dict(sorted(transitions[f].items())) for f in FAMILIES},
                bootstrap=dict(draws=STRATIFIED_DRAWS,seed=886,unit="history", strata=list(STRATA)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="extracted higher-cap archive")
    parser.add_argument("--wording-root", type=Path, required=True, help="extracted original wording archive")
    parser.add_argument("--report-dir", type=Path, required=True)
    args = parser.parse_args()
    report = summarize(*read_paired(args.root, args.wording_root))
    args.report_dir.mkdir(parents=True, exist_ok=True)
    destination = args.report_dir / "summary.json"
    infer.write_atomic(destination,(json.dumps(report,indent=2,sort_keys=True)+"\n").encode())
    print(f"Verified {report['verification']['completions_per_cap']} matched cutoff completions at each cap: {destination}")


if __name__ == "__main__":
    main()
