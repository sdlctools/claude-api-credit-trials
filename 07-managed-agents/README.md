<!-- date: 2026-12-05 -->
# Trial 07: Managed Agents, a hosted agent with its own sandbox

**Question.** The credit covers Managed Agents: Anthropic runs the agent loop and a container where its tools run.
What does a session cost, tokens plus runtime? How does it compare with `claude -p` on the same task? And what
happens to cost and state when a session sits idle?

**Short answer.** It cost about the same as `claude -p` on the same task, and runtime billing is negligible for this
kind of work.
- **Turn 1, trial 02's bug fix:** **$0.065** on Opus 5.5, against $0.0715 for `claude -p` in trial 02, in 10.6 s.
- **Turn 2, a warm follow-up:** **1¢**.
- **Runtime:** $0.08 per hour, counted only while the agent works. That was 17 s for the whole session, **$0.0004**.
  Five and a half idle minutes added nothing.
- **The catch is the cache:** it lives 5 minutes. A one-line follow-up after that rewrote the whole context, 9.7K
  tokens, for **5¢**, five times the warm turn.
- **State:** the sandbox restarted while idle. Files in `/workspace` were kept, the shell state was not.
- **Total:** $0.13 for one session of three turns. Billing went from $62.31 to $62.18, exactly the session's
  `list_cost`.

## Setup

- **Sign-in:** the Python SDK (`anthropic` 2.17.0 via `uv run --with anthropic`) with `ANTHROPIC_PROFILE=maxcredits`
  set on the one command, under `env -i`. The SDK picks up the `ant` profile without a key.
- **Once:** [`ma.py setup`](ma.py) created:
  - an environment `env_01WLA7QALyxiCSsiGxADYHbq`: cloud, networking `limited` with nothing allowed, so the sandbox
    has no internet;
  - an agent `agent_01TYnYTC22B6VsenwpmscT2A`, version 1: Opus 5.5 at its default effort `medium`, the built-in
    toolset with web search and web fetch off, and `always_allow`. That's acceptable because the sandbox has no
    network and no secrets, and nobody watched to answer a pause.
  - The IDs are in [`state.json`](state.json). Both objects stay in the org for later trials. Creating them is free.
- **Session A**, `sesn_01H2s8YTVacet2qKxHSXHbNA`, with a hard budget of $1 (`budget.max_list_cost` = `"100"` cents):
  - Trial 02's `stats.py` and `test_stats.py` were uploaded with the Files API and mounted read-only under
    `/mnt/session/uploads/`.
  - The agent works in `/workspace` and writes results to `/mnt/session/outputs/`.
  - Three turns: the fix, a follow-up 1 s later (cache warm), and a follow-up after 5.5 idle minutes (cache cold).

```mermaid
sequenceDiagram
    participant Me as ma.py (here)
    participant API as Managed Agents API
    participant SB as Sandbox (container)
    Me->>API: upload 2 files, create session (budget $1)
    Me->>API: open event stream, send turn 1
    API->>SB: bash, read, write (8 tool calls in 2 turns)
    API-->>Me: events: tool_use/result, span.model_request_end (usage), status_idle
    Me->>API: turn 2 (1 s later): cache warm, 1¢
    Note over API,SB: 5.5 min idle: active_seconds unchanged, sandbox restarted
    Me->>API: turn 3: cache cold, 5¢
    Me->>API: files.list(scope_id=session): outputs + copies of the inputs
```

## Commands

```bash
R="env -i HOME=$HOME PATH=$PATH ANTHROPIC_PROFILE=maxcredits uv run -q --no-project --with anthropic python ma.py"
$R setup                 # once: environment + agent -> state.json
$R run A                 # session, turns 1 and 2, outputs -> outputs/A/
$R usage A               # after 5.5 min idle: usage unchanged?
$R followup A turn3-cold "Run the tests in /workspace once more and say in one line how many pass."
ant --profile maxcredits beta:sessions list --transform '{id,title,status,created_at}' --format jsonl
```

Each turn opens the event stream before sending, and logs every event with its time
([`raw/A-events.jsonl`](raw/A-events.jsonl)). It stops at `session.status_idle` unless the reason is
`requires_action`. The session's usage is read after each turn ([`raw/A-marks.json`](raw/A-marks.json)).

## Results

| Turn | Time to idle | Model requests | Cache write | Cache read | Output | Cost |
| ---- | ------------ | -------------- | ----------- | ---------- | ------ | ---- |
| 1: fix `stats.py`, run tests | 10.6 s (first tool at 2.6 s) | 3 | 8,989 | 15,741 | 855 | $0.065 |
| 2: add a test, 1 s later (cache warm) | 3.9 s | 2 | 634 | 18,311 | 290 | $0.013 |
| 3: rerun tests after 5.5 min idle (cache cold) | 2.9 s | 2 | 10,111 | 9,723 | 125 | $0.055 |
| Runtime | `active_seconds` 17.2 of 428 s wall | | | | | $0.0004 |
| **Session** | | **7** | **19,734** | **43,775** | **1,270** | **13¢** (`list_cost`; Billing −$0.13) |

Prices: Opus 5.5 at $4/$20, cache writes $5/M (5 minutes), cache reads $0.20/M, runtime $0.08 per hour.

| Same bug fix | Context of the first request | Cost | Wall time |
| ------------ | ---------------------------- | ---- | --------- |
| `claude -p`, Opus 5.5 (trial 02) | ~20K (Claude Code's own context) | $0.0715 | 13 s |
| Managed Agent, Opus 5.5, effort medium (this trial) | 7,186 | $0.065 | 10.6 s plus 1.9 s to create the session and upload the files |

- **Outputs:** the fixed `stats.py` (four fixes, the same as trial 02) and `test_stats.py` with the new test. Both
  are in [`outputs/A/`](outputs/A/), and all 6 tests pass when run here.
- **Raw:** [`raw/`](raw/): the session after each turn, the usage log, the stdout, and the billing figures.
- **Console:** every session has a trace page with tool calls, timings, a cost chart against the budget, and token
  totals:

![Session trace in the Console](screenshots/01-session-trace.jpg)

## Findings

- **Runtime is billed by working time, not by session lifetime.** `usage.active_seconds` grows only while a thread
  runs. 5.5 idle minutes added nothing, and a session that lived 7 minutes paid for 17 s ($0.0004). For short tool
  work the runtime fee is noise. It would matter only for hours of active work: $0.08 per hour, about 2 cents for 15
  minutes.
- **The prompt cache is the real cost of coming back later.** Managed Agents caches with the 5-minute TTL. A
  follow-up within it paid 1¢. After it, the same session paid 5¢ for a one-line answer, because the whole context
  (agent system prompt, toolset, history: 9.7K tokens) was written to the cache again. Keep follow-ups close
  together, or expect to pay one cache rewrite per return.
- **Its fixed context is lean:** 7.2K tokens in the first request, near trial 03's lean `claude -p` (6.4K) and far
  below the default `claude -p` (~20K). The agent's toolset is small, with no skills or plugins.
- **Effort defaults to medium on Opus 5.5.** This run used fewer turns (3 model requests) and less output than one
  might expect from Opus. Set `model: {id, effort}` on the agent when a job needs more.
- **The sandbox starts fast and restarts quietly.** The first tool ran 2.6 s after the message was sent. After the
  idle time the platform restarted the sandbox mid-session. Files on disk were kept, but the working directory,
  shell variables and background processes were not. The tool result says so, and the agent noted it.
- **Output files come with two gotchas:**
  - `files.list(scope_id=session)` also returns copies of the uploaded inputs, under the same names and new IDs.
  - A file written in the last turn can take more than 3 s to appear.
  - `ma.py` now waits 15 s and keeps the newest file per name.
- **Cost control is built in.** A session budget is a hard dollar cap, checked by the platform before each model
  request. The session reports its own `list_cost`, and that matched Billing to the cent. That's simpler than
  `claude -p`'s `--max-budget-usd`, because one cap covers the whole multi-turn session.
- **The Console shows each session** (Agents → Sessions) with the transcript, tool timings, a cost chart and token
  totals. Billing updated within minutes, as before.

## When to use it rather than `claude -p`

| | `claude -p` (trials 02–06) | Managed Agents |
| --- | --- | --- |
| Where tools run | This machine: the real repo, local tools | Anthropic's container: uploaded files or a cloned repo |
| Cost of a small fix | about the same | about the same, plus a negligible runtime fee |
| State between turns | `--resume` (session files on disk) | The session keeps history and disk; it's resumed by sending a message |
| Spend cap | per run (`--max-budget-usd`) | per session, enforced by the platform |
| Good for | Work on local code with local tests | Work that needs no local access, runs unattended or on a schedule, or must not touch this machine |

For fixes to a local repo like trial 06's, `claude -p` stays the better fit: the repo, its venv and the checks are local. Managed
Agents fits self-contained jobs, such as data analysis on uploaded files or scheduled reports. It also fits anything
that should run in a sandbox rather than on this machine.

## Spend

| | |
| --- | --- |
| This trial | $0.13 |
| Total so far | $37.82 of $100 |
| Left (Billing, 2026-12-05 17:25) | **$62.18** |

## Next

- The environment and agent stay for reuse. The session can be deleted later if wanted (`ant beta:sessions delete`);
  it costs nothing while idle.
- Next: [trial 08](../08-agent-sdk/), the Agent SDK through the same profile.
