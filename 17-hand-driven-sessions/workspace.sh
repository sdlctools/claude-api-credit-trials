#!/usr/bin/env bash
# A fresh folder for the task: a git repo with copies of two trials' raw outputs. Usage: workspace.sh <dir>
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"; d=$1; rm -rf "$d"; mkdir -p "$d/data/trial-02" "$d/data/trial-08"
cp "$here"/../02-claude-p/raw-5.6/*.json "$d/data/trial-02/"; cp "$here"/../08-agent-sdk/raw-5.6/*-summary.json "$d/data/trial-08/"
cd "$d"; git init -q -b main; git config user.name trial; git config user.email trial@example.invalid
echo 'data/' > .gitignore; git add .gitignore; git commit -qm "Start"
