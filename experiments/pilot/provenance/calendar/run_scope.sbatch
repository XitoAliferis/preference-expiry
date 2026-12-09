#!/bin/bash
#SBATCH --job-name=cs886-rollover
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=2
#SBATCH --mem=12G
#SBATCH --time=00:35:00
#SBATCH --array=0-3
#SBATCH --output=logs/slurm-%A_%a.out
set -eo pipefail
scope_dir=$PWD
testing_dir=${1:-"$scope_dir/.."}
source "$testing_dir/job_env.sh"
case "$SLURM_ARRAY_TASK_ID" in
  0) checkpoint=4b; mode=on ;;
  1) checkpoint=1.7b; mode=on ;;
  2) checkpoint=4b; mode=off ;;
  3) checkpoint=1.7b; mode=off ;;
esac
for seed in 886 1886; do
  python -B -u "$scope_dir/run_extension.py" \
    --testing "$testing_dir" --fixture "$scope_dir/extension.jsonl" \
    --checkpoint "$checkpoint" --mode "$mode" --seed "$seed" \
    --output "$scope_dir/runs/$checkpoint-$mode-$seed"
done
