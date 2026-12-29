#!/usr/bin/env bash
# Runs agent.py on the Max credit. env -i keeps this session's variables out; ANTHROPIC_PROFILE is set on this one
# command only; CLAUDE_CONFIG_DIR is an empty folder, so the SDK's Claude Code child sees no claude.ai login and
# can't fall back to the Pro plan: without the profile it would fail, not bill elsewhere.
# Usage: run.sh probe | run.sh fix <name>
set -u
here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$here/raw-5.6"
cfg=$(mktemp -d /tmp/t08-claude-config-XXXX)
env -i HOME="$HOME" PATH="$PATH" ANTHROPIC_PROFILE=maxcredits CLAUDE_CONFIG_DIR="$cfg" \
  uv run -q --no-project --with claude-agent-sdk==0.2.205 python "$here/agent.py" "$@" 2> "$here/raw-5.6/${1}${2:+-$2}.err"
rc=$?
rm -rf "$cfg"
echo "rc=$rc"
