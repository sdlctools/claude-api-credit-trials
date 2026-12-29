#!/usr/bin/env bash
# The 5.6 round: same tasks and repeats as the 5.5 round, Sonnet and Opus only.
set -euo pipefail
cd "$(dirname "$0")"
C=sonnet-low,sonnet-high,opus-low,opus-medium,opus-high
./run.sh run --configs $C --tasks fix-stats,durations,expr,bughunt,puzzle,csv,extract,summary,cron,bughunt-hard,count,csv-hard --reps 1 --workers 8
./run.sh run --configs $C --tasks review-real --reps 3 --workers 8
./run.sh run --configs sonnet-low --tasks puzzle --reps 3
./run.sh grade
./run.sh report | tee raw-5.6/report.md
# Three more repeats of the review, because low effort now scores as well as high (ladder.py skips what exists)
./run.sh run --configs $C --tasks review-real --reps 6 --workers 12
./run.sh grade
./run.sh report | tee raw-5.6/report.md
