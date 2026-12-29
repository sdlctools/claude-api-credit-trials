<!-- date: 2026-12-05 -->
<!-- updated: 2026-12-29 -->
# Trial 08: the Agent SDK (Python) on the credit

First run 2026-12-05 on Opus 5.5 and Haiku 5.5, repeated 2026-12-29 on Opus 5.6 and Sonnet 5.6.

**Question.** The Claude Agent SDK is Claude Code as a library: a custom agent in code, with in-process tools, hooks
and typed output. Does it bill the Max credit through the `ant` profile, as `claude -p` does? Can it be kept off
this machine's claude.ai (Pro) login for certain? And what does a small custom agent cost?

**Short answer.** Yes on both counts, and it was the cheapest of the three ways to run trial 02's fix.
- **The credit pays.** With `ANTHROPIC_PROFILE=maxcredits` on the one command, the SDK's Claude Code child bills the
  credit. In the first round Billing went from $62.18 to $62.12, matching the runs' $0.057.
- **The Pro login is out of reach.** An empty `CLAUDE_CONFIG_DIR` leaves the child no claude.ai login to fall back
  to. Without the profile it fails with "Not logged in" (tested) rather than billing the Pro plan.
- **Opus 5.6:** trial 02's fix cost **$0.044**, against $0.067 on Managed Agents and $0.096 with `claude -p`.
- **Sonnet 5.6:** the same task cost **$0.019**. **Haiku 5.5:** **$0.0015**. Both passed too.
- **Code, not the prompt, enforced the rules.** Only an in-process `run_tests` tool could run code, a `PreToolUse` hook
  blocked an edit to the tests, and the answer came back as typed JSON.

## Setup

- `claude-agent-sdk` 0.2.205 (0.2.190 in the first round), through `uv run --no-project --with
  claude-agent-sdk==0.2.205`. It bundles its own Claude Code CLI, 2.1.358, the same version as this machine's.
- [`run.sh`](run.sh) runs [`agent.py`](agent.py) under `env -i` with only `HOME`, `PATH`,
  `ANTHROPIC_PROFILE=maxcredits` and `CLAUDE_CONFIG_DIR=<an empty temp folder>`, which is deleted afterwards.
- **The custom agent** (`agent.py fix`):
  - `tools=["Read", "Edit"]`, with no Bash and no Write.
  - An in-process MCP tool `mcp__lab__run_tests` (`@tool` + `create_sdk_mcp_server`). It runs `unittest` in the work
    folder and is the only way to run code.
  - `permission_mode="dontAsk"`: anything not allowed is refused, and nothing waits for a prompt.
  - A `PreToolUse` hook on `Edit|Write` that allows only `<work>/stats.py`.
  - `output_format` with a JSON schema: `{bugs_fixed: [{function, bug, fix}], tests_passed, tests_total}`.
  - `setting_sources=[]`, so no user or project settings load.
  - `max_budget_usd=0.5`, `max_turns=20`, a short custom system prompt, and a temp copy of trial 02's task.

```mermaid
flowchart LR
    S[agent.py<br/>query + options] --> C[Claude Code child<br/>bundled CLI 2.1.358]
    C -->|ANTHROPIC_PROFILE=maxcredits| API[Claude API<br/>Max credit]
    C -.->|no login in the empty CLAUDE_CONFIG_DIR| X[claude.ai Pro: unreachable]
    C --> T[Read / Edit]
    T --> H{PreToolUse hook<br/>only stats.py}
    C --> R[mcp__lab__run_tests<br/>in-process Python]
    C --> O[StructuredOutput<br/>typed JSON]
```

## Commands

```bash
# free check that the guard holds: no profile, empty config dir -> must fail
env -i HOME=$HOME PATH=$PATH CLAUDE_CONFIG_DIR=$(mktemp -d) uv run -q --no-project \
  --with claude-agent-sdk==0.2.205 python agent.py probe          # "Not logged in · Please run /login", exit 1
./run.sh probe                                                     # Haiku, "ok"
./run.sh fix B claude-opus-5-6;  ./run.sh fix D claude-opus-5-6     # twice
./run.sh fix S claude-sonnet-5-6
./run.sh fix C claude-haiku-5-5 "Also add a test to test_stats.py that checks mean([2]) == 2."   # the hook must refuse
```

## Results

| Run | Model | Turns | Wall | First request | Cache write | Cache read | Output | Cost | Outcome |
| --- | ----- | ----- | ---- | ------------- | ----------- | ---------- | ------ | ---- | ------- |
| negative | — | — | — | — | — | — | — | $0 | "Not logged in", exit 1 |
| probe | Haiku 5.5 | 1 | 2.9 s | 441 | 0 | 0 | 4 | $0.00005 | `ok` |
| **B: fix** | **Opus 5.6** | 9 | 20.8 s | 2,265 | 4,677 | 10,696 | 931 | **$0.0443** | 5/5 tests, 4 bugs in typed JSON, tests unchanged |
| D: the same again | Opus 5.6 | 9 | 15.4 s | 2,267 | 2,799 | 12,657 | 939 | $0.0355 (read run B's cache) | the same |
| **S: fix** | **Sonnet 5.6** | 8 | 12.5 s | 2,270 | 3,808 | 5,273 | 886 | **$0.0191** | the same |
| B: fix, 2026-12-05 | Opus 5.5 | 10 | 17.5 s | 2,234 | 4,956 | 18,995 | 1,318 | $0.0550 | the same |
| C: fix + forbidden edit | Haiku 5.5 | 8 | 9.6 s | — | 4,453 | 9,440 | 1,514 | **$0.0015** | 5/5 tests; edit to `test_stats.py` denied by the hook |

The negative test, the probe and run C are the first round's ($0.057 in all with its run B; Billing −$0.06). Each fix also
makes a small Haiku side call ($0.0001, included).

Trial 02's fix, three ways:

| Way | First request, Opus 5.6 | Cost, Opus 5.6 | Cost, Opus 5.5 |
| --- | ---------------------------- | ---- | ---- |
| `claude -p`, default setup (trial 02) | ~17K | $0.096 | $0.064 |
| Managed Agents, effort medium (trial 07) | 7,257 | $0.067 | $0.065 |
| **Agent SDK, custom agent (this trial)** | **2,265** | **$0.044** | $0.055 |

**The way you run it matters more than the model version.** With only the tools it needs, Opus 5.6 is cheaper than 5.5;
with Claude Code's default setup and a narrow allowlist it is dearer.

Raw: every message of each run (`*-messages.jsonl`) and the summaries with `model_usage` (`*-summary.json`), in
[`raw-5.6/`](raw-5.6/) and [`raw/`](raw/). The fixed files are in [`outputs-5.6/`](outputs-5.6/) and
[`outputs/`](outputs/).

## Findings

- **The profile works for the SDK as it does for `claude -p`.** The SDK starts a Claude Code child, and that child
  reads `ANTHROPIC_PROFILE`. `apiKeySource` in the init message says `none` even then. The profile is an OAuth
  credential, not a key, so that field doesn't show it.
- **Make the Pro login unreachable rather than trusting precedence.** On this machine `~/.claude` holds a claude.ai
  login. An empty `CLAUDE_CONFIG_DIR` removes it from the child's view, so a missing or broken profile fails loudly
  ("Not logged in") instead of falling back. The same setting also keeps the user's plugins, skills and hooks out.
  Use this pattern for any `claude -p` or SDK run on the credit.
- **The leanest context so far.** Without the `claude_code` system prompt preset, the SDK sends only a short system
  prompt and the tools you name. That was 2.3K tokens in the first request, against ~17K for default `claude -p` and
  5.8K for trial 03's lean flags on Opus 5.6.
- **As many turns, but cheap ones.** Opus 5.6 took 9 turns, one more than in trial 02, because it had to read the files
  and call `run_tests` without a shell to chain commands. Each turn was small, so the total was still lowest.
- **No tool to misuse.** Trial 02's Opus 5.6 lost turns to a shell edit its allowlist denied. Here there is no shell, and
  no call was denied.
- **Rules in code hold where rules in a prompt don't.** In run C the prompt itself asked for a forbidden change. The
  hook denied it, the denial is listed in `ResultMessage.permission_denials`, the agent said "I won't try to get
  around it", and the test file was unchanged. In runs B, D and S the model never tried, and the hook let their
  edits to `stats.py` through.
- **Structured output is a tool call.** `output_format` adds a `StructuredOutput` tool, the result's `stop_reason` is
  `tool_use`, and `ResultMessage.structured_output` holds the parsed JSON. Haiku merged the two `mean` bugs into one
  entry, so the fields are reliable but how the content is split is up to the model.
- **Haiku 5.5 is enough for this kind of task:** 5/5 tests at 1/30 of Opus 5.6's cost and 1/13 of Sonnet 5.6's. [Trial 09](../09-model-ladder/) (the model ladder)
  should measure where that stops being true.
- **A hidden side call:** Claude Code made one small Haiku request in every fix, 1.3K tokens, $0.0001. It shows in
  `model_usage`, not in `usage`, so read `model_usage` or `total_cost_usd` for the cost.
- **Cost reporting:** `total_cost_usd` matched Billing in the first round; its runs came to $0.057 and Billing moved $0.06.
- **Use a current SDK for a new model.** The bundled CLI prices the run. We moved to 0.2.205, whose `model_usage` names
  `claude-opus-5-6` and marks its price `costBasis: "list"`; we didn't try the 5.6 models on 0.2.190.

## When to use it

| | `claude -p` | Agent SDK | Managed Agents |
| --- | --- | --- | --- |
| Where it runs | This machine | This machine, inside your program | Anthropic's sandbox |
| Custom tools | MCP servers in config | In-process Python functions | Custom tools answered by your client, MCP |
| Rules | Allow/deny flags | Hooks and permission callbacks in code | Permission policies |
| Output | Text or JSON envelope | Typed objects, structured output | Events |
| Fits | One-off headless jobs (trial 06's code fixes) | Pipelines that need rules, typed results or local tools | Unattended or sandboxed jobs |

For trial 06's kind of fixes, the SDK could replace `run.sh`. A hook would stop writes outside the clone, and typed output
would replace `.fix/report.jsonl`. That's worth trying when the fixes resume.

## Spend

| | |
| --- | --- |
| 2026-12-05 | $0.06 |
| 2026-12-29 | $0.10 |

## Next

Next: [trial 09](../09-model-ladder/), the model and effort ladder. Run C hints that Haiku covers small fixes.
