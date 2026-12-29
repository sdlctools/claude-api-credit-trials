#!/usr/bin/env bash
# Usage: run.sh <name> <model> <prompt> [extra claude flags...]
# Runs claude -p on the Max credit (ant profile maxcredits) from a scratch dir; prints one summary line.
# RAW_DIR / RUNS_DIR: where the output goes (default raw-5.6/ and runs-5.6/; the 5.5 round is in raw/ and runs/).
set -u
name=$1 model=$2 prompt=$3; shift 3
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
cfg=$(mktemp -d)  # empty config dir: no fallback to the claude.ai login (trial 08)
raw=${RAW_DIR:-$here/raw-5.6} runs=${RUNS_DIR:-$here/runs-5.6}; mkdir -p "$raw"
[ -n "${TASK_DIR:-}" ] && cp "$TASK_DIR"/*.py "$work"/
cd "$work"
start=$(date +%s)
env -i HOME="$HOME" PATH="$PATH" ANTHROPIC_PROFILE=maxcredits CLAUDE_CONFIG_DIR="$cfg" \
  claude -p "$prompt" --model "$model" --output-format json --max-budget-usd "${BUDGET:-0.3}" \
  --no-session-persistence --verbose "$@" < /dev/null > "$raw/$name.json" 2> "$raw/$name.err"
rc=$?
python3 - "$raw/$name.json" "$name" "$rc" "$(( $(date +%s) - start ))" <<'PY'
import json, sys
path, name, rc, wall = sys.argv[1:]
d = json.load(open(path))
r = [x for x in d if x.get("type") == "result"][-1]
init = [x for x in d if x.get("type") == "system"][0]
u = r["usage"]
ctx = u["input_tokens"] + u["cache_creation_input_tokens"] + u["cache_read_input_tokens"]
print(f"{name:24} rc={rc} ok={not r['is_error']} turns={r['num_turns']} wall={wall}s ctx={ctx} "
      f"in={u['input_tokens']} cw={u['cache_creation_input_tokens']} cr={u['cache_read_input_tokens']} "
      f"out={u['output_tokens']} cost=${r['total_cost_usd']:.4f} tools={len(init.get('tools', []))} "
      f"mcp={len(init.get('mcp_servers', []))} skills={len(init.get('skills', []) or [])} "
      f"slash={len(init.get('slash_commands', []) or [])} result={r['result'][:40]!r}")
PY
[ -n "${TASK_DIR:-}" ] && { printf "  tests: "; python3 -m unittest -q 2>&1 | tail -1; mkdir -p "$runs/$name"; cp "$work"/*.py "$runs/$name/"; }
rm -rf "$work" "$cfg"
