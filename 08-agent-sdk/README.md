<!-- date: 2026-12-05 -->
# Trial 08: the Agent SDK (Python) on the credit

**Question.** The Claude Agent SDK is Claude Code as a library: a custom agent in code, with in-process tools, hooks
and typed output. Does it bill the Max credit through the `ant` profile, as `claude -p` does? Can it be kept off
this machine's claude.ai (Pro) login for certain? And what does a small custom agent cost?

**Short answer.** Yes on both counts, and it was the cheapest of the three ways to run trial 02's fix.
- **The credit pays.** With `ANTHROPIC_PROFILE=maxcredits` on the one command, the SDK's Claude Code child bills the
  credit. Billing went from $62.18 to $62.12, matching the runs' $0.057.
- **The Pro login is out of reach.** An empty `CLAUDE_CONFIG_DIR` leaves the child no claude.ai login to fall back
  to. Without the profile it fails with "Not logged in" (tested) rather than billing the Pro plan.
- **Opus 5.5:** trial 02's fix cost **$0.055**, against $0.065 on Managed Agents and $0.0715 with `claude -p`.
- **Haiku 5.5:** the same task cost **$0.0015** and passed too.
- **Code, not the prompt, enforced the rules.** Only an in-process `run_tests` tool could run code, a `PreToolUse` hook
  blocked an edit to the tests, and the answer came back as typed JSON.

## Setup

- `claude-agent-sdk` 0.2.190, through `uv run --no-project --with claude-agent-sdk==0.2.190`. It bundles its own
  Claude Code CLI, 2.1.337, the same version as this machine's.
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
    S[agent.py<br/>query + options] --> C[Claude Code child<br/>bundled CLI 2.1.337]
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
  --with claude-agent-sdk==0.2.190 python agent.py probe          # "Not logged in · Please run /login", exit 1
./run.sh probe                                                     # Haiku, "ok"
./run.sh fix B                                                     # Opus 5.5
./run.sh fix C claude-haiku-5-5 "Also add a test to test_stats.py that checks mean([2]) == 2."   # the hook must refuse
```

## Results

| Run | Model | Turns | Wall | First request | Cache write | Cache read | Output | Cost | Outcome |
| --- | ----- | ----- | ---- | ------------- | ----------- | ---------- | ------ | ---- | ------- |
| negative | — | — | — | — | — | — | — | $0 | "Not logged in", exit 1 |
| probe | Haiku 5.5 | 1 | 2.9 s | 441 | 0 | 0 | 4 | $0.00005 | `ok` |
| B: fix | Opus 5.5 | 10 | 17.5 s | 2,234 | 4,956 | 18,995 | 1,318 | **$0.0550** (+ Haiku side call $0.0001) | 5/5 tests, 4 bugs in typed JSON, tests unchanged |
| C: fix + forbidden edit | Haiku 5.5 | 8 | 9.6 s | — | 4,453 | 9,440 | 1,514 | **$0.0015** | 5/5 tests; edit to `test_stats.py` denied by the hook |
| **Total** | | | | | | | | **$0.057** (Billing −$0.06) | |

Trial 02's fix, all on Opus 5.5:

| Way | Context of the first request | Cost | Wall |
| --- | ---------------------------- | ---- | ---- |
| `claude -p`, default setup (trial 02) | ~20K | $0.0715 | 13 s |
| Managed Agents, effort medium (trial 07) | 7,186 | $0.065 | 10.6 s |
| **Agent SDK, custom agent (this trial)** | **2,234** | **$0.055** | 17.5 s |

Raw: every message of each run (`raw/*-messages.jsonl`), the summaries with `model_usage` (`raw/*-summary.json`),
the negative test's output, and the billing figures. The fixed files are in [`outputs/`](outputs/).

## Findings

- **The profile works for the SDK as it does for `claude -p`.** The SDK starts a Claude Code child, and that child
  reads `ANTHROPIC_PROFILE`. `apiKeySource` in the init message says `none` even then. The profile is an OAuth
  credential, not a key, so that field doesn't show it.
- **Make the Pro login unreachable rather than trusting precedence.** On this machine `~/.claude` holds a claude.ai
  login. An empty `CLAUDE_CONFIG_DIR` removes it from the child's view, so a missing or broken profile fails loudly
  ("Not logged in") instead of falling back. The same setting also keeps the user's plugins, skills and hooks out.
  Use this pattern for any `claude -p` or SDK run on the credit.
- **The leanest context so far.** Without the `claude_code` system prompt preset, the SDK sends only a short system
  prompt and the tools you name. That was 2.2K tokens in the first request, against ~20K for default `claude -p` and
  6.4K for trial 03's lean flags. The context grew to 4.8K by the last request.
- **More turns but cheaper.** Opus took 10 turns, against 4 in trial 02, because it had to read the files and call
  `run_tests` without a shell to chain commands. Each turn was small, so the total was still lowest.
- **Rules in code hold where rules in a prompt don't.** In run C the prompt itself asked for a forbidden change. The
  hook denied it, the denial is listed in `ResultMessage.permission_denials`, the agent said "I won't try to get
  around it", and the test file was unchanged. In run B the model never tried, and the hook let 3 edits to
  `stats.py` through.
- **Structured output is a tool call.** `output_format` adds a `StructuredOutput` tool, the result's `stop_reason` is
  `tool_use`, and `ResultMessage.structured_output` holds the parsed JSON. Haiku merged the two `mean` bugs into one
  entry, so the fields are reliable but how the content is split is up to the model.
- **Haiku 5.5 is enough for this kind of task:** 5/5 tests at 1/37 of Opus's cost. [Trial 09](../09-model-ladder/) (the model ladder)
  should measure where that stops being true.
- **A hidden side call:** Claude Code made one small Haiku request in run B, 1.2K tokens, $0.0001. It shows in
  `model_usage`, not in `usage`, so read `model_usage` or `total_cost_usd` for the cost.
- **Cost reporting:** `total_cost_usd` matched Billing; the three runs came to $0.057 and Billing moved $0.06.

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
| This trial | $0.06 |
| Total so far | $37.88 of $100 |
| Left (Billing, 2026-12-05) | **$62.12** |

## Next

Next: [trial 09](../09-model-ladder/), the model and effort ladder. Run C hints that Haiku covers small fixes.
