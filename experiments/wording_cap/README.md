# Higher token ceiling on the 8B wording test

The [frozen protocol](PROTOCOL.txt) specifies a sensitivity analysis on all 96 wording histories. The 768 distinct cutoff-day prompts are sampled at three seeds. Each original 16-lane batch is reconstructed before decoding to preserve prompt padding, lane positions and batch RNG. The companion rows from other dates keep the original 1,536-token ceiling and are discarded. The ceiling for each scored row is 4,096. Device models and package versions are matched to the corresponding archived shard. The verifier measures how often the 1,536-token text is reproduced.

Run from the repository root with both raw archives extracted:

```sh
python3 -m experiments.wording_cap.verify --root build/raw/wording-cap \
    --wording-root build/raw/wording --report-dir build/reports/wording-cap
```

The output includes per-seed four-answer passes, cutoff-day answer statuses by form, transitions of originally truncated responses, and a paired history bootstrap of the change in the attached-minus-separate difference. A pass requires the correct label on inclusive and exclusive versions in both note orders.

For a new GPU run, use the [shared environment and pinned checkpoint](../../docs/generation.md). Each index in [plan.json](plan.json) specifies one GPU model and one 96-row range from the full fixture. Submit the indices as Slurm arrays on the listed GPU classes using `experiments/wording_cap/run.sbatch`. The worker rejects device/precision/software mismatches. Output goes to `experiments/wording_cap/outputs/`. Each batch is committed atomically so the same index can resume after interruption. Retain `PROTOCOL.txt`, `plan.json`, and `freeze.json` beside the `outputs/` folder for verification.

On WatGPU the following commands group the frozen units by the original GPU class. From the repository root, create the log folder and submit each array once.

```sh
mkdir -p logs
sbatch --partition=ALL --constraint=H200 --array=0-2 experiments/wording_cap/run.sbatch
sbatch --partition=ALL --nodelist=watgpu1109 --array=3-8,21-29,42-53,66-68 experiments/wording_cap/run.sbatch
sbatch --partition=ALL --constraint=ADA6000 --array=9-20,30-41,54-65,69-71 experiments/wording_cap/run.sbatch
```

The original execution used H200 NVL, RTX PRO 6000 Blackwell Server Edition and RTX 6000 Ada Generation. The `ALL` partition is an option for all three classes. The original Ada run also used the owner's RCOHEN partition for eligible jobs. Actual GPU UUIDs and Slurm job IDs are in each archived higher-cap batch.

The three H200 units may also use spare time inside an existing allocation. After activating the same environment, invoke the following in its Slurm array task. The first argument selects the task's original primary unit. This optional wrapper runs the identical frozen generator. Per-unit filesystem locks are released by the operating system on termination, and the generator resumes from each atomically saved batch. It leaves the other tasks eligible. Every batch records the actual Slurm job and device UUID.

```sh
python -B -u -m experiments.wording_cap.pool "$SLURM_ARRAY_TASK_ID" 0 1 2
```
