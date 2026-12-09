#!/bin/bash
#SBATCH --job-name=886-wcap
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=2
#SBATCH --mem=24G
#SBATCH --time=01:30:00
#SBATCH --requeue
#SBATCH --output=logs/%A_%a.out
#SBATCH --open-mode=append
set -eo pipefail
cd "${SLURM_SUBMIT_DIR:-$PWD}"
source preference_expiry/runtime/job_env.sh
python -B -u -m experiments.wording_cap.run "${SLURM_ARRAY_TASK_ID:?supply a frozen unit index}"
