#!/bin/bash
#SBATCH --job-name=cs886-match-gpu
#SBATCH --constraint=ADA6000
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=2
#SBATCH --mem=12G
#SBATCH --time=00:12:00
#SBATCH --output=logs/match-%j.out
set -eo pipefail
scope_dir=experiments/pilot/calendar
output_dir=${1:?"Pass a fresh output directory"}
source preference_expiry/runtime/job_env.sh
for checkpoint in 1.7b 4b; do
  for seed in 886 1886; do
    python -B -u -m experiments.pilot.calendar.run \
      --fixture "$scope_dir/calendar.jsonl" \
      --checkpoint "$checkpoint" --mode off --seed "$seed" \
      --output "$output_dir/$checkpoint-off-$seed"
  done
done
