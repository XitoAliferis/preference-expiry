#!/bin/bash
#SBATCH --job-name=cs886-rollover
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=2
#SBATCH --mem=12G
#SBATCH --time=00:35:00
#SBATCH --array=0-3
#SBATCH --output=logs/slurm-%A_%a.out
set -eo pipefail
scope_dir=experiments/pilot/calendar
output_dir=${1:?"Pass a fresh output directory"}
source preference_expiry/runtime/job_env.sh
case "$SLURM_ARRAY_TASK_ID" in
  0) checkpoint=4b; mode=on ;;
  1) checkpoint=1.7b; mode=on ;;
  2) checkpoint=4b; mode=off ;;
  3) checkpoint=1.7b; mode=off ;;
esac
for seed in 886 1886; do
  python -B -u -m experiments.pilot.calendar.run \
    --fixture "$scope_dir/calendar.jsonl" \
    --checkpoint "$checkpoint" --mode "$mode" --seed "$seed" \
    --output "$output_dir/$checkpoint-$mode-$seed"
done
