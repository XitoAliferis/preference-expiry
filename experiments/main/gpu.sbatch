#!/bin/bash
#SBATCH --job-name=pref-main
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=2
#SBATCH --mem=24G
#SBATCH --time=02:00:00
#SBATCH --requeue
#SBATCH --output=logs/%A_%a.out

# Submit from the repository root, e.g. sbatch --array=0-353 experiments/main/gpu.sbatch main
set -eo pipefail
cd "${SLURM_SUBMIT_DIR:-$PWD}"
registry=${1:?Pass main or legacy}
source preference_expiry/runtime/job_env.sh
python -B -u -m experiments.main.dispatch --registry "$registry" --index "${SLURM_ARRAY_TASK_ID:?}"
