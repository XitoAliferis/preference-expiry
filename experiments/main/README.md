# Matched deadline evaluation

The main fixture crosses an expiry-date edit, three query dates and two note orders. Each of the 768 histories has 12 variants. The component, inclusive-cutoff and supplied-status fixtures test more specific hypotheses. The legacy fixture repeats the earlier calendar experiment at a higher token ceiling. The frozen [protocol](PROTOCOL.txt) records the design and sampling settings.

## Check the design on CPU

Run from the repository root with Python 3.10 or later.

```sh
python -m experiments.main.generate_fixtures --verify
python -m experiments.main.plan
python -m experiments.main.dispatch --registry main --index 0 --check-only
```

The first command reconstructs the four new fixtures and compares their bytes with the distributed JSONL files. The second verifies the plan, including the historical calendar fixture. The dispatcher checks its selected bundle and fixture digests before loading a model.

To trace a reported rate, start with [the scoring functions](scoring.py). `history_passes` defines a pass, `breakdowns` splits results by experimental factor, and `compare_conditions` pairs histories across conditions and seeds. The [verifier](verify_results.py) checks the fixtures and regrades archived predictions before passing observations to these functions. The [report writer](reporting.py) defines the CSV columns and writes the JSON and Markdown summaries.

## Regenerate predictions

The [shared runtime](../../preference_expiry/runtime/) supplies checkpoints, prompts, decoding and grading. Its GPU requirements and the root README cover the environment. From a Slurm cluster, run the arrays from the repository root:

```sh
mkdir -p logs
sbatch --array=0-353 experiments/main/gpu.sbatch main
sbatch --constraint=ADA6000 --array=0-1 experiments/main/gpu.sbatch legacy
```

The legacy constraint selects the GPU class used in the original higher-cap comparison. The arrays write resumable shards under `experiments/main/outputs/`. Once both complete, verify them with `python -m experiments.main.verify_results --root experiments/main --report-dir work/main-reports`. The [reference reports](../../results/main/) were generated from the recorded raw outputs. GPU type and software version can affect sampled generations.
