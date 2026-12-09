#!/bin/bash
#SBATCH --job-name=cs886-sampler
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=2
#SBATCH --mem=16G
#SBATCH --time=00:30:00
#SBATCH --output=sampler-%j.out
set -eo pipefail

output_dir=${1:?"Pass a fresh output directory"}
source preference_expiry/runtime/job_env.sh
exec python -B -u -m experiments.pilot.calendar.sampler --output "$output_dir"
