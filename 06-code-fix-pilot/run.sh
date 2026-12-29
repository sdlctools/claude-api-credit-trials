#!/usr/bin/env bash
# Runs the fix pilot: claude -p Opus 5.6 on the Max credit, in the throwaway clone /tmp/dream-fix-pilot.
# Usage: run.sh [budget_usd]   (default 3)
set -u
here=$(cd "$(dirname "$0")" && pwd)
cfg=$(mktemp -d)  # empty config dir: no fallback to the claude.ai login (trial 08)
cd /tmp/dream-fix-pilot || exit 1
start=$(date +%s)
env -i HOME="$HOME" PATH="$PATH" ANTHROPIC_PROFILE=maxcredits CLAUDE_CONFIG_DIR="$cfg" ISO_DIR=/tmp/dream-fix-env-pilot \
  claude -p "$(cat .fix/prompt.md)" --model claude-opus-5-6 --output-format json --verbose \
  --max-budget-usd "${1:-3}" --no-session-persistence \
  --tools "Read,Edit,Write,Bash,Grep,Glob" --allowedTools "Read,Edit,Write,Bash,Grep,Glob" \
  --strict-mcp-config --no-chrome --disable-slash-commands --setting-sources "" \
  < /dev/null > "$here/raw-5.6/run.json" 2> "$here/raw-5.6/run.err"
echo "rc=$? wall=$(( $(date +%s) - start ))s" | tee "$here/raw-5.6/run.rc"
