#!/bin/bash
#SBATCH --job-name=886-word
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=2
#SBATCH --mem=24G
#SBATCH --time=01:30:00
#SBATCH --requeue
#SBATCH --output=logs/%A_%a.out
#SBATCH --open-mode=append
# Supply bundle indices for pooling, or submit the array of all 48 bundles.
set -eo pipefail
cd "${SLURM_SUBMIT_DIR:-$PWD}"
source preference_expiry/runtime/job_env.sh
if (( $# == 0 )); then
    set -- "${SLURM_ARRAY_TASK_ID:?Supply an array task or bundle indices}"
fi
python -B -u -m experiments.wording.dispatch "$@"
