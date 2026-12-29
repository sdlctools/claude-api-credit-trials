#!/usr/bin/env python3
"""Verify the merged high and medium findings with claude -p (Opus 5.6) on the Max credit.

Each group of findings runs in its own throwaway copy of dream-cli at the reviewed commit (/tmp/dream-verify-gN,
its own venv, no remote) with its own isolated environment (ISO_DIR); the groups run in parallel.

  verify.py plan [groups] [total_budget]   -> raw/verify-plan.json
  verify.py run                           -> raw/verify-gN.json (+ .err), out/verified.json
"""
import json, os, pathlib, re, shutil, subprocess, sys, tempfile, concurrent.futures as cf
HERE = pathlib.Path(__file__).resolve().parent
RAW, OUT = HERE / "raw-5.6", HERE / "out-5.6"
BASE = pathlib.Path("/tmp/dream-verify")  # clone at 1f24ef6 with .venv, made before the run

PROMPT = """You are verifying code-review findings on dream-cli, a Python CLI, in this throwaway checkout (commit \
1f24ef6). The findings below come from reading the code; your job is to find out, by running code, which are real.

How to work:
- The checkout has its own venv: `.venv/bin/python`, `.venv/bin/pytest`. The package is importable from this folder.
- Run every command that executes dream code (python -c, the dream CLI via `.venv/bin/python -m dream`, scripts \
you write) through `./iso`, e.g. `./iso .venv/bin/python -c '…'`. It points dream's config, archive, Claude \
settings, HOME and claude at a scratch folder, as the tests do. pytest isolates itself; `./iso` is still fine there.
- Never call a model: dream's `claude` is pointed at nothing; don't change that. Don't use the network.
- Stay inside this folder and /tmp. Don't touch ~/projects or the user's home. Don't commit.
- Write small scripts or pytest tests under ./verify/ when a one-liner isn't enough. Keep each check short.
- A finding is "reproduced" only when you ran something that shows the wrong behaviour. "confirmed-by-reading" when \
running it is impractical but the code plainly does what the finding says (quote the lines). "not-reproduced" when \
your attempt shows the code behaves correctly. "could-not-test" otherwise. Be strict: a plausible story is not a \
reproduction.
- Budget is limited: spend it evenly across the findings; don't go deep on one.
- As soon as you have a verdict on a finding, append it as one JSON line (the object below) to \
./verify/verdicts.jsonl, so nothing is lost if the budget runs out.

Answer at the end with only a JSON array in a ```json fenced block, one object per finding:
{"mid": "M<n>", "status": "reproduced|confirmed-by-reading|not-reproduced|could-not-test", \
"evidence": "<the command or test you ran and the key output, short>", "severity_after": "high|medium|low", \
"notes": "<what differs from the finding, if anything>"}

The findings:
"""


def plan(groups=5, total=15.0):
    merged = json.loads((OUT / "merged.json").read_text())
    todo = [f for f in merged if f["severity"] in ("high", "medium")]
    keys = ["mid", "title", "severity", "category", "locations", "description", "failure_scenario", "verify"]
    todo = [{k: f.get(k) for k in keys} for f in todo]
    # round-robin keeps the high ones spread over the groups
    g = [todo[i::groups] for i in range(groups)]
    p = {"budget_per_group": round(total / groups, 2), "groups": g}
    (RAW / "verify-plan.json").write_text(json.dumps(p, indent=1, ensure_ascii=False))
    print(len(todo), "findings in", groups, "groups of", [len(x) for x in g], "budget each", p["budget_per_group"])


def one(i, findings, budget):
    work = pathlib.Path(f"/tmp/dream-verify-g{i}")
    if work.exists():
        shutil.rmtree(work)
    shutil.copytree(BASE, work, symlinks=True, ignore=shutil.ignore_patterns(".venv"))
    os.symlink(BASE / ".venv", work / ".venv")
    shutil.copy(HERE / "iso.sh", work / "iso")
    env = {"HOME": os.environ["HOME"], "PATH": os.environ["PATH"], "ANTHROPIC_PROFILE": "maxcredits",
           "CLAUDE_CONFIG_DIR": tempfile.mkdtemp(),  # empty: no fallback to the claude.ai login
           "ISO_DIR": f"/tmp/dream-verify-env-g{i}"}
    cmd = ["claude", "-p", PROMPT + json.dumps(findings, indent=1, ensure_ascii=False),
           "--model", "claude-opus-5-6", "--output-format", "json", "--verbose",
           "--max-budget-usd", str(budget), "--no-session-persistence",
           "--tools", "Read,Bash", "--allowedTools", "Read,Bash",
           "--strict-mcp-config", "--no-chrome", "--disable-slash-commands", "--setting-sources", ""]
    with open(RAW / f"verify-g{i}.json", "w") as out, open(RAW / f"verify-g{i}.err", "w") as err:
        subprocess.run(cmd, cwd=work, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=err)
    d = json.loads((RAW / f"verify-g{i}.json").read_text())
    r = [x for x in d if x.get("type") == "result"][-1]
    m = re.search(r"```json\s*(\[.*\])\s*```", r.get("result") or "", re.S)
    res = json.loads(m.group(1)) if m else []
    if not res and (work / "verify/verdicts.jsonl").exists():  # budget ran out before the final answer
        res = [json.loads(l) for l in open(work / "verify/verdicts.jsonl") if l.strip().startswith("{")]
    print(f"g{i}: turns {r['num_turns']}, ${r['total_cost_usd']:.2f}, {r.get('subtype')}, "
          f"{len(res)}/{len(findings)} verdicts", flush=True)
    return {"group": i, "cost": r["total_cost_usd"], "turns": r["num_turns"], "subtype": r.get("subtype"),
            "verdicts": res, "asked": [f["mid"] for f in findings]}


def run():
    p = json.loads((RAW / "verify-plan.json").read_text())
    with cf.ThreadPoolExecutor(len(p["groups"])) as ex:
        out = list(ex.map(lambda a: one(a[0], a[1], p["budget_per_group"]), enumerate(p["groups"], 1)))
    (OUT / "verified.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print("total verify cost: $%.2f" % sum(o["cost"] for o in out))


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "plan":
        plan(*(int(a[1]),) if len(a) > 1 else (), *(float(a[2]),) if len(a) > 2 else ())
    else:
        run()
