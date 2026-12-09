# Generating new model outputs

To check the published results on CPU, use the [offline replay](../README.md#reproduce-the-results). To sample new outputs, use CUDA and Slurm with the [Qwen3 runtime](../preference_expiry/runtime/). Hardware, tokenizer and library versions can affect answers. Shard manifests record the checkpoint, software, GPU class, batch seeds and generation settings.

## Environment and checkpoints

Activate a Python 3.11 Conda environment (`cs886` by default, configurable with `CS886_ENV`). The recorded runs used FP16, PyTorch 2.11.0+cu128, CUDA 12.8 and Transformers 5.23.0. Install the CUDA wheel first, then the [remaining pins](../preference_expiry/runtime/requirements-gpu.txt). Run both commands from the repository root.

```sh
python -m pip install --index-url https://download.pytorch.org/whl/cu128 'torch==2.11.0+cu128'
python -m pip install -r preference_expiry/runtime/requirements-gpu.txt
```

The release contains fixtures, outputs and code. Cache the model weights on a networked machine with storage shared by the compute nodes.

```sh
python -c 'from preference_expiry.runtime.checkpoints import REVISIONS, download; [download(size) for size in REVISIONS]'
```

The four pinned Qwen3 snapshots are [0.6B](https://huggingface.co/Qwen/Qwen3-0.6B/tree/c1899de289a04d12100db370d81485cdf75e47ca) · [1.7B](https://huggingface.co/Qwen/Qwen3-1.7B/tree/70d244cc86ccca08cf5af4e1e306ecf908b1ad5e) · [4B](https://huggingface.co/Qwen/Qwen3-4B/tree/1cfa9a7208912126459214e8b04321603b3df60c) · [8B](https://huggingface.co/Qwen/Qwen3-8B/tree/b968826d9c46dd6066d109eabc6255188de91218).

The final studies use temperature 0.6, top-p 0.95, top-k 20, min-p 0, batch size 16 and a 1,536-token ceiling. The 4B pilot cap comparison and 8B cutoff-day rerun use 4,096 tokens.

## Check the design and run a study

Each guide gives the commands to run from the repository root. Adjust Slurm resource selectors for your cluster. On WATGPU, `ADA6000` selects an NVIDIA RTX 6000 Ada.

- [Main](../experiments/main/README.md) — reconstruct fixtures and run matched placements, field controls and the legacy cap comparison.
- [Wording](../experiments/wording/README.md) — run the two clause forms as arrays or pooled bundles and verify completed coverage.
- [8B cutoff-day rerun](../experiments/wording_cap/README.md) — raise the token ceiling while preserving the original 16-lane batches and GPU classes.
- [Pilots](../experiments/pilot/README.md) — reproduce protocol selection, checkpoint comparisons, and calendar, sampler and field controls.
