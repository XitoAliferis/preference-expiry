#!/bin/bash
#SBATCH --job-name=cs886-components
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=2
#SBATCH --mem=12G
#SBATCH --time=00:30:00
#SBATCH --output=logs/components-%j.out
set -eo pipefail
scope_dir=experiments/pilot/calendar
output_dir=${1:?"Pass a fresh output directory"}
source preference_expiry/runtime/job_env.sh
for mode in off on; do
  python -B -u -m experiments.pilot.calendar.run \
    --fixture "$scope_dir/component.jsonl" \
    --checkpoint 4b --mode "$mode" --seed 886 \
    --output "$output_dir/4b-$mode-886"
done
