#!/usr/bin/env bash
# Runs research.py on the Max credit. env -i keeps this session's variables out; ANTHROPIC_PROFILE is set on this one
# command only, never exported (see CLAUDE.md).
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
cd "$here"
exec env -i HOME="$HOME" PATH="$PATH" ANTHROPIC_PROFILE=maxcredits \
  uv run -q --no-project --with anthropic python research.py "$@"
