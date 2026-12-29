#!/usr/bin/env bash
# A chat paid by the API credit. INSTALL.md has the setup.
#   run.sh sdk <name> [options]   the Agent SDK chat: asks before it edits or runs a command (sdk_chat.py)
#   run.sh cli <name> [options]   claude -p --resume, one run per message (cli_chat.py)
#   run.sh check                  is everything in place? Sends one tiny request (about $0.001)
# CREDIT_PROFILE names the `ant` profile that holds the credit (default: maxcredits).
# env -i keeps the calling session's variables out; ANTHROPIC_PROFILE is set for this one command, never exported. Each
# session keeps its own config folder under ~/.local/state/credit-chat/, which starts empty: no claude.ai login in reach.
set -euo pipefail
here="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
profile=${CREDIT_PROFILE:-maxcredits}
SDK=(--with claude-agent-sdk==0.2.205 --with prompt_toolkit)
# Called as `credit-chat` (a link to this file): the Agent SDK chat, in the folder you are in. `credit-chat check` works too.
if [ "$(basename "$0")" = credit-chat ] && [ "${1:-}" != check ]; then set -- sdk "$@"; fi
tool=${1:-}; [ $# -gt 0 ] && shift
E=(env -i HOME="$HOME" PATH="$PATH" TERM="${TERM:-dumb}" CREDIT_CHAT=1 ANTHROPIC_PROFILE="$profile" PYTHONPATH="$here" PYTHONDONTWRITEBYTECODE=1)
need_uv() { command -v uv >/dev/null || { echo "MISSING uv: https://docs.astral.sh/uv/getting-started/installation/" >&2; exit 1; }; }
case $tool in
  cli) need_uv; command -v claude >/dev/null || { echo "MISSING claude (Claude Code), needed for 'cli' only" >&2; exit 1; }
       exec "${E[@]}" uv run -q --no-project --with prompt_toolkit python "$here/cli_chat.py" "$@";;
  sdk) need_uv; exec "${E[@]}" uv run -q --no-project "${SDK[@]}" python "$here/sdk_chat.py" "$@";;
  check)
    need_uv; echo "ok uv"
    command -v claude >/dev/null && echo "ok claude (for 'cli')" || echo "no claude: 'sdk' works without it, 'cli' doesn't"
    conf="$HOME/.config/anthropic"
    [ -f "$conf/configs/$profile.json" ] || { echo "MISSING ant profile '$profile': a person runs: ant auth login --profile $profile"; exit 1; }
    echo "ok ant profile '$profile'"
    [ -f "$conf/active_config" ] && echo "WARNING: an ant profile is active; see INSTALL.md, step 3"
    name="check-$$"; state="$HOME/.local/state/credit-chat/sdk-$name"; tmp=$(mktemp -d); trap 'rm -rf "$state" "$tmp"' EXIT
    if "${E[@]}" uv run -q --no-project "${SDK[@]}" python "$here/sdk_chat.py" "$name" --cwd "$tmp" --model claude-haiku-5-5 \
        --say "Reply with exactly: ok" </dev/null; then echo "READY"; else echo "FAILED: see the message above"; exit 1; fi;;
  *) sed -n '2,6p' "$here/run.sh" | cut -c3-; exit 2;;
esac
