# Paired wording evaluation

On 96 fresh histories, the model sees an inclusive or exclusive deadline with the qualifier either attached to the date or expressed in a separate sentence. Each history crosses both meanings, both note orders and three query dates. The four-answer primary endpoint concerns the cutoff day. The [protocol](PROTOCOL.txt) designates Qwen3-4B as primary and Qwen3-8B as its replication.

## Check the design on CPU

From the repository root:

```sh
python -m experiments.wording.generate --verify
python -m experiments.wording.lock_run
python -m experiments.wording.dispatch --check-only 0 2
```

The generator compares all 2,304 reconstructed prompts with the shipped fixture. The registry covers 48 bundles. The dispatcher accepts one bundle or several that use the same checkpoint. The current run lock identifies the shared Python package used for a new run. The original prelaunch lock and exact source accompany the recorded outputs inside the raw wording archive. The verifier recognizes both layouts and checks their source hashes.

## Regenerate predictions

Prepare the common GPU environment, then submit from the repository root:

```sh
mkdir -p logs
sbatch --array=0-47 experiments/wording/run.sbatch
```

The jobs write under `experiments/wording/outputs/`. For a pooled worker, pass the bundle indices as arguments to the same script, e.g. `sbatch experiments/wording/run.sbatch 0 2`. Schedule each bundle once. After generation, run `python -m experiments.wording.verify --root experiments/wording --report-dir work/wording-reports` to check the raw answers, inventory, provenance and paired estimates. The root replay command recreates the [reference reports](../../results/wording/) directly from the recorded outputs.
