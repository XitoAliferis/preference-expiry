#!/bin/bash
#SBATCH --job-name=cs886
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=2
#SBATCH --mem=24G
#SBATCH --time=02:00:00
#SBATCH --output=logs/test-%A_%a.out

set -eo pipefail
source preference_expiry/runtime/job_env.sh
if [[ "${3:-}" == download ]]; then
    unset HF_HUB_OFFLINE TRANSFORMERS_OFFLINE
    export HF_HUB_DISABLE_IMPLICIT_TOKEN=1
fi
exec python -B -u -m experiments.pilot.main "$@"
