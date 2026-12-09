# Development and calendar pilots

These studies preceded the main benchmark. The development set crosses update scope, query phase and note order in 100 histories of 12 prompts and adds 100 one-note controls. Four Qwen3 checkpoints ran 14 output protocols. The held-out set moves the expiry by one day at a fixed query date in 100 new within-month histories.

## Replay

From the repository root, use Python 3.10+ and a new output directory. CPU replay uses the standard library, verifies archived source fingerprints and rebuilds 16 reports plus a digest.

```bash
python3 -m experiments.pilot.replay --output reproduced/pilot
```

Compare with [results/pilot/](../../results/pilot/). All ten JSON reports match as parsed data. The six Markdown reports preserve the numbers with minor formatting or label differences. The development endpoint requires four correct post-window answers. The held-out endpoint requires correct answers at both expiries in both note orders. Invalid first-line answers count as errors.

| Inputs | Contents |
| --- | --- |
| [data/](data/) | Development and held-out prompts, reference answers and matching fields |
| [Recorded predictions](../../data/pilot/predictions/) | Predictions and manifests for `dev-886`, `scale-886`, `scale-4b-886` and `scale-8b-886` in ascending checkpoint size, plus the held-out 4B run `end-dates-887` |
| [provenance/](provenance/) | Source snapshots named in the historical manifests |

Individual diagnostics and tests:

```bash
python3 -m experiments.pilot.generate
python3 -m experiments.pilot.generate_end_dates
python3 -m experiments.pilot.analyze scale-4b-886 --output reproduced/pilot-4b
python3 -m experiments.pilot.format_diagnostics scale-4b-886 --output reproduced/pilot-4b/format_diagnostics.json
python3 -m experiments.pilot.paper_analysis
python3 -m unittest discover -s tests
```

## Calendar, component and sampler controls

```bash
python3 -m experiments.pilot.calendar.generate
python3 -m experiments.pilot.calendar.analyze experiments/pilot/calendar/calendar.jsonl experiments/pilot/calendar/runs --seeds 886 1886
python3 -m experiments.pilot.calendar.components --replay experiments/pilot/calendar/component-runs
python3 -m experiments.pilot.calendar.sampler --verify
```

The calendar test requires all six answers per seed across three expiry dates and both note orders. Its 32 month- and year-boundary histories ran on 1.7B and 4B under seeds 886 and 1886. The verifier checks each cell’s RTX 6000 Ada GPU class. Earlier H200 results live in `calendar/other-gpu/`. The component probe covers 16 month- or year-only histories. The sampler comparison uses the 100 held-out histories.

The earliest calendar runs archived final answers, token counts, truncation flags and first-line grades. For missing final answers, the preceding raw generation is unavailable. Development manifests identify all four checkpoint revisions, but their source digests refer to a launcher hardcoded to 0.6B. The driver for the three larger checkpoints is unavailable.

## Fresh inference

Use the [GPU environment and checkpoint guide](../../docs/generation.md) and a fresh run ID or output directory. On WATGPU, start from the repository root:

```bash
mkdir -p logs
sbatch --gres=none experiments/pilot/run.sbatch 0.6b cache-small download
sbatch --gres=none experiments/pilot/run.sbatch 4b cache-4b download
# After both downloads finish
sbatch experiments/pilot/run.sbatch 4b pilot-smoke smoke
sbatch --array=0-13 experiments/pilot/run.sbatch 4b fresh-dev run
sbatch --array=9-10 experiments/pilot/run.sbatch 4b fresh-expiry run --dataset experiments/pilot/data/end_dates.jsonl
```

Predictions go to `experiments/pilot/outputs/<run-id>/` and record the checkpoint and shared runtime. To split the thinking protocol across four workers, run the other protocols with `--array=0-9,11-13`, submit `shard --workers 4` as a four-job array, then run `python3 -m experiments.pilot.main 4b fresh-dev merge --workers 4`.

With all required weights cached (including 1.7B), these jobs request the historical GPU classes:

```bash
sbatch --constraint=ADA6000 experiments/pilot/calendar/run_calendar.sbatch reproduced/new-calendar
sbatch --constraint=ADA6000 experiments/pilot/calendar/run_components.sbatch reproduced/new-components
sbatch --constraint=H200 experiments/pilot/calendar/run_sampler.sbatch reproduced/new-sampler
```

The calendar and component protocols fix seeds and batch order. GPU class and software can still affect generations. Each job's `runtime/<job-id>/` cache can be removed once the job and its logs are complete.
