#!/usr/bin/env bash
# The 5.6 round of trials 02 and 03: every run in one go, with 5.5 controls on the same Claude Code version.
# Usage: round-5.6.sh 02 | context | fix
set -u
here=$(cd "$(dirname "$0")" && pwd); cd "$here"
ALLOW="Read,Edit,Bash(python3 -m unittest*),Bash(python -m unittest*)"
LEAN=(--tools "Read,Edit,Bash" --strict-mcp-config --no-chrome --disable-slash-commands --setting-sources "")
FIX="Fix stats.py so all tests pass. Don't change the tests. Run them with: python3 -m unittest -v. Then list the bugs you fixed."
OK="Reply with exactly the word: ok"
OWN="You are a careful Python developer working in the current folder. Be brief."
T=../02-claude-p/task-template
case $1 in
02) export RAW_DIR=$here/../02-claude-p/raw-5.6 RUNS_DIR=$here/../02-claude-p/runs-5.6
  ./run.sh A-ok claude-sonnet-5-6 "$OK"
  for r in 1 2; do for m in claude-sonnet-5-6 claude-opus-5-6 claude-sonnet-5-5 claude-opus-5-5; do
    TASK_DIR=$T ./run.sh "B-$m-$r" $m "$FIX" --permission-mode acceptEdits --allowedTools "$ALLOW" & done; wait; done;;
context) h=claude-haiku-5-5
  ./run.sh V0-baseline $h "$OK"
  ./run.sh V1-tools-3 $h "$OK" --tools "Read,Edit,Bash"
  ./run.sh V2-no-mcp $h "$OK" --strict-mcp-config --no-chrome
  ./run.sh V3-no-skills $h "$OK" --disable-slash-commands
  ./run.sh V4-no-settings $h "$OK" --setting-sources ""
  ./run.sh V7-no-tools $h "$OK" --tools ""
  ./run.sh V5-all-four $h "$OK" "${LEAN[@]}"
  ./run.sh V6-all+own-sysprompt $h "$OK" "${LEAN[@]}" --system-prompt "$OWN"
  for m in claude-sonnet-5-6 claude-opus-5-6; do ./run.sh "V0-$m" $m "$OK"; ./run.sh "V5-$m" $m "$OK" "${LEAN[@]}"; done;;
fix) for r in 1 2; do for m in claude-sonnet-5-6 claude-sonnet-5-5; do s=${m#claude-sonnet-}
    TASK_DIR=$T ./run.sh "T-baseline-$s-$r" $m "$FIX" --permission-mode acceptEdits --allowedTools "$ALLOW"
    TASK_DIR=$T ./run.sh "T-lean-$s-$r" $m "$FIX" --permission-mode acceptEdits --allowedTools "$ALLOW" "${LEAN[@]}"
    TASK_DIR=$T ./run.sh "T-lean+sysprompt-$s-$r" $m "$FIX" --permission-mode acceptEdits --allowedTools "$ALLOW" "${LEAN[@]}" --system-prompt "$OWN"
  done; done;;
esac
