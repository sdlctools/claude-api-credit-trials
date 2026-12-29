#!/usr/bin/env bash
# A chat paid by the credit. Usage: run.sh cli|sdk <name> [options]   (see cli_chat.py, sdk_chat.py)
# env -i keeps the calling session's variables out; ANTHROPIC_PROFILE is set for this one command, never exported. Each
# session keeps its own config folder under ~/.local/state/credit-chat/, which starts empty: no claude.ai login in reach.
set -euo pipefail
here="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
# Called as `credit-chat` (a link to this file): the Agent SDK chat, in the folder you are in.
if [ "$(basename "$0")" = credit-chat ]; then set -- sdk "$@"; fi
tool=${1:?cli or sdk}; shift
E=(env -i HOME="$HOME" PATH="$PATH" TERM="${TERM:-dumb}" ANTHROPIC_PROFILE=maxcredits PYTHONPATH="$here")
case $tool in
  cli) exec "${E[@]}" uv run -q --no-project --with prompt_toolkit python "$here/cli_chat.py" "$@";;
  sdk) exec "${E[@]}" uv run -q --no-project --with claude-agent-sdk==0.2.205 --with prompt_toolkit python "$here/sdk_chat.py" "$@";;
  *) echo "cli or sdk" >&2; exit 2;;
esac
