#!/bin/bash

conda_bin=${CONDA_EXE:-conda}
if ! command -v "$conda_bin" >/dev/null; then
    conda_bin=/opt/anaconda3/bin/conda
fi
if ! command -v "$conda_bin" >/dev/null; then
    echo "Conda is unavailable. Put conda on PATH or set CONDA_EXE." >&2
    return 1
fi
conda_base=$("$conda_bin" info --base)
source "$conda_base/etc/profile.d/conda.sh"
conda activate "${CS886_ENV:-cs886}"

run_tmp="$PWD/runtime/${SLURM_JOB_ID:-manual-$$}"
mkdir -p "$run_tmp/tmp"
export TMPDIR="$run_tmp/tmp"
export XDG_CACHE_HOME="$run_tmp/xdg"
export HF_HOME="$run_tmp/hf"
export HF_HUB_CACHE="$HF_HOME/hub"
export HF_XET_CACHE="$HF_HOME/xet"
export TORCH_HOME="$run_tmp/torch"
export TRITON_CACHE_DIR="$run_tmp/triton"
export CUDA_CACHE_PATH="$run_tmp/cuda"
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1
export PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false
unset TRANSFORMERS_CACHE PYTORCH_TRANSFORMERS_CACHE PYTORCH_PRETRAINED_BERT_CACHE
