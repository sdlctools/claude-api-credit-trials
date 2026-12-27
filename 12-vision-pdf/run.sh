#!/usr/bin/env bash
# Runs vision.py on the Max credit. env -i keeps this session's variables out; ANTHROPIC_PROFILE is set on this one
# command only, never exported (see CLAUDE.md). No Claude Code child here, so no CLAUDE_CONFIG_DIR is needed.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
cd "$here"
exec env -i HOME="$HOME" PATH="$PATH" ANTHROPIC_PROFILE=maxcredits \
  uv run -q --no-project --with anthropic --with img2pdf --with matplotlib python vision.py "$@"
