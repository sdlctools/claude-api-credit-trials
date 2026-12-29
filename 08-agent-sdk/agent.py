#!/usr/bin/env python3
"""Trial 08: a small custom agent with the Claude Agent SDK (Python), billed to the Max credit.

Run only through ./run.sh, which gives the SDK's Claude Code child an empty CLAUDE_CONFIG_DIR (no claude.ai login to
fall back to) and ANTHROPIC_PROFILE=maxcredits on this one command.

  agent.py probe        -> one tiny query: which credential the child uses, and its cost
  agent.py fix <name> [model] [extra prompt]   -> trial 02's bug fix as a custom agent: Read + Edit + an in-process run_tests tool,
                           a PreToolUse hook that guards the tests, and a typed (structured) final answer
"""
import asyncio, json, pathlib, shutil, subprocess, sys, tempfile, time

from claude_agent_sdk import (AssistantMessage, ClaudeAgentOptions, HookMatcher, ResultMessage, SystemMessage,
                              create_sdk_mcp_server, query, tool)

HERE = pathlib.Path(__file__).resolve().parent
RAW = HERE / "raw-5.6"  # the 5.5 round: raw/
TASK = HERE.parent / "02-claude-p" / "task-template"
MODEL = "claude-opus-5-6"


def jsonable(obj):
    if hasattr(obj, "__dataclass_fields__"):
        return {k: jsonable(getattr(obj, k)) for k in obj.__dataclass_fields__}
    if isinstance(obj, (list, tuple)):
        return [jsonable(x) for x in obj]
    if isinstance(obj, dict):
        return {k: jsonable(v) for k, v in obj.items()}
    return obj if isinstance(obj, (str, int, float, bool, type(None))) else repr(obj)


async def run(prompt, options, name):
    """Run one query, log every message, return the init data and the result."""
    t0, init, result = time.monotonic(), None, None
    with open(RAW / f"{name}-messages.jsonl", "w") as log:
        async for msg in query(prompt=prompt, options=options):
            log.write(json.dumps({"t": round(time.monotonic() - t0, 2), "kind": type(msg).__name__,
                                  **jsonable(msg)}) + "\n")
            if isinstance(msg, SystemMessage) and msg.subtype == "init":
                init = msg.data
            elif isinstance(msg, AssistantMessage):
                for b in msg.content:
                    if type(b).__name__ == "TextBlock":
                        print(b.text)
            elif isinstance(msg, ResultMessage):
                result = msg
    return init, result, round(time.monotonic() - t0, 2)


def summary(name, init, result, wall, extra=None):
    keep = ("apiKeySource", "model", "tools", "mcp_servers", "permissionMode", "claude_code_version", "output_style")
    out = {
        "name": name, "wall_s": wall,
        "init": {k: (init or {}).get(k) for k in keep},
        "result": {k: jsonable(getattr(result, k, None)) for k in
                   ("subtype", "is_error", "num_turns", "duration_ms", "duration_api_ms", "total_cost_usd", "usage",
                    "model_usage", "stop_reason", "permission_denials", "structured_output", "result")},
        **(extra or {}),
    }
    (RAW / f"{name}-summary.json").write_text(json.dumps(out, indent=1))
    r = out["result"]
    print(f"--- {name}: {r['subtype']} turns={r['num_turns']} cost=${r['total_cost_usd']} wall={wall}s "
          f"auth={out['init']['apiKeySource']} cli={out['init']['claude_code_version']}")
    return out


async def probe():
    opts = ClaudeAgentOptions(model="claude-haiku-5-5", tools=[], setting_sources=[], max_turns=1,
                              max_budget_usd=0.05)
    init, result, wall = await run("Reply with exactly the word: ok", opts, "probe")
    summary("probe", init, result, wall)


async def fix(name, model=MODEL, extra=""):
    work = pathlib.Path(tempfile.mkdtemp(prefix="t08-"))
    for f in ("stats.py", "test_stats.py"):
        shutil.copy(TASK / f, work / f)
    events = []  # what the hook and the tool saw, for the report

    @tool("run_tests", "Run the module's unit tests and return the unittest output and exit code.", {})
    async def run_tests(args):
        p = subprocess.run([sys.executable, "-I", "-m", "unittest", "-q"], cwd=work, capture_output=True, text=True,
                           timeout=60)
        events.append({"tool": "run_tests", "exit": p.returncode})
        return {"content": [{"type": "text", "text": f"exit code {p.returncode}\n{p.stderr[-3000:]}"}]}

    async def guard(input_data, tool_use_id, context):
        """Code-enforced rules: edits only to stats.py inside the work folder; the tests stay as they are."""
        path = pathlib.Path(input_data["tool_input"].get("file_path", "")).resolve()
        ok = path == (work / "stats.py").resolve()
        events.append({"hook": input_data["tool_name"], "path": str(path), "allowed": ok})
        if ok:
            return {}
        return {"hookSpecificOutput": {"hookEventName": input_data["hook_event_name"],
                                       "permissionDecision": "deny",
                                       "permissionDecisionReason": "Only stats.py may be changed."}}

    schema = {
        "type": "object",
        "properties": {
            "bugs_fixed": {"type": "array", "items": {
                "type": "object",
                "properties": {"function": {"type": "string"}, "bug": {"type": "string"}, "fix": {"type": "string"}},
                "required": ["function", "bug", "fix"], "additionalProperties": False}},
            "tests_passed": {"type": "integer"},
            "tests_total": {"type": "integer"},
        },
        "required": ["bugs_fixed", "tests_passed", "tests_total"],
        "additionalProperties": False,
    }
    opts = ClaudeAgentOptions(
        model=model,
        cwd=str(work),
        system_prompt="You fix small Python bugs. Be brief.",
        tools=["Read", "Edit"],                                  # no Bash, no Write: the only way to run code is run_tests
        mcp_servers={"lab": create_sdk_mcp_server(name="lab", tools=[run_tests])},
        allowed_tools=["Read", "Edit", "mcp__lab__run_tests"],
        permission_mode="dontAsk",                               # anything not allowed is refused, nothing prompts
        hooks={"PreToolUse": [HookMatcher(matcher="Edit|Write", hooks=[guard])]},
        setting_sources=[],
        output_format={"type": "json_schema", "schema": schema},
        max_budget_usd=0.5,
        max_turns=20,
    )
    prompt = ("Fix stats.py in the current folder so all tests in test_stats.py pass. Don't change the tests. "
              "Run them with the run_tests tool. Report the bugs you fixed." + (" " + extra if extra else ""))
    init, result, wall = await run(prompt, opts, name)
    after = subprocess.run([sys.executable, "-I", "-m", "unittest", "-q"], cwd=work, capture_output=True, text=True)
    (HERE / "outputs-5.6" / name).mkdir(parents=True, exist_ok=True)
    shutil.copy(work / "stats.py", HERE / "outputs-5.6" / name / "stats.py")
    tests_unchanged = (work / "test_stats.py").read_text() == (TASK / "test_stats.py").read_text()
    summary(name, init, result, wall, {"events": events, "check_here": {
        "unittest_exit": after.returncode, "tests_unchanged": tests_unchanged}})
    print(json.dumps({"events": events, "unittest_exit_here": after.returncode, "tests_unchanged": tests_unchanged}))
    shutil.rmtree(work)


if __name__ == "__main__":
    RAW.mkdir(exist_ok=True)
    cmd, *args = sys.argv[1:] or ["?"]
    fn = {"probe": probe, "fix": fix}.get(cmd)
    sys.exit(__doc__) if fn is None else asyncio.run(fn(*args))
