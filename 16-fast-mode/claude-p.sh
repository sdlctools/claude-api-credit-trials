#!/usr/bin/env bash
# Trial 16, part 2: does `claude -p --settings '{"fastMode": true}'` run fast on the credit org, and what does it change
# for a small agentic fix? Trial 02's bug fix (task-template: stats.py, 3 bugs, 4 failing tests) on Opus 5.5 with
# trial 03's lean flags.
# Usage: claude-p.sh <name> fast|standard
# Credit only: env -i, ANTHROPIC_PROFILE on this one command, an empty CLAUDE_CONFIG_DIR (no fallback to the Pro login).
set -u
name=$1 speed=$2
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d /tmp/t16-work-XXXX)
cfg=$(mktemp -d /tmp/t16-claude-config-XXXX)
cp "$here"/../02-claude-p/task-template/*.py "$work"/
settings='{}'
[ "$speed" = fast ] && settings='{"fastMode": true}'
cd "$work"
start=$(date +%s.%N)
env -i HOME="$HOME" PATH="$PATH" ANTHROPIC_PROFILE=maxcredits CLAUDE_CONFIG_DIR="$cfg" \
  claude -p "Fix stats.py so all tests pass. Don't change the tests. Run them with: python3 -m unittest -v. Then list the bugs you fixed." \
  --model claude-opus-5-5 --settings "$settings" --output-format json --verbose \
  --max-budget-usd 0.40 --no-session-persistence --permission-mode acceptEdits \
  --tools "Read,Edit,Bash" --allowedTools "Read,Edit,Bash(python3 -m unittest*),Bash(python -m unittest*)" \
  --strict-mcp-config --no-chrome --disable-slash-commands --setting-sources "" \
  < /dev/null > "$here/raw/claude-p-$name.json" 2> "$here/raw/claude-p-$name.err"
rc=$?
wall=$(python3 -c "import time; print(round(time.time() - $start, 1))")
tests=$(python3 -m unittest -q 2>&1 | tail -1)
python3 - "$here/raw/claude-p-$name.json" "$name" "$rc" "$wall" "$tests" <<'PY'
import json, sys
path, name, rc, wall, tests = sys.argv[1:]
d = json.load(open(path))
r = [x for x in d if x.get("type") == "result"][-1]
u = r["usage"]
speeds = sorted({(x.get("message") or {}).get("usage", {}).get("speed") for x in d if x.get("type") == "assistant"} - {None})
notes = [x.get("subtype") for x in d if x.get("type") == "system" and x.get("subtype") != "init"]
print(json.dumps({"name": name, "rc": int(rc), "ok": not r["is_error"], "turns": r["num_turns"], "wall": float(wall),
                  "api_ms": r.get("duration_api_ms"), "out": u["output_tokens"], "cw": u["cache_creation_input_tokens"],
                  "cr": u["cache_read_input_tokens"], "speed_result": u.get("speed"), "speeds_msgs": speeds,
                  "model_usage": r.get("modelUsage"), "cost": r["total_cost_usd"], "tests": tests, "notes": notes}))
PY
rm -rf "$work" "$cfg"
