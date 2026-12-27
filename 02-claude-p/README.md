<!-- date: 2026-12-05 -->
# 02 — Headless Claude Code (`claude -p`) on the credits

Date: 2026-12-05. Questions: can `claude -p` run on the Max credit without an API key, using the `ant` profile? Is it
paid from the credit? What does a small real coding task cost?

**Answers: yes, yes, and about $0.05–$0.07.** With `ANTHROPIC_PROFILE=maxcredits` set for that one command,
`claude -p` signs in to the Console org instead of the Pro claude.ai login, and the promotional credit pays.
**No API key was needed.**

## How Claude Code picks its credential

`claude auth status` (Claude Code 2.1.337), run with a clean environment (`env -i HOME=$HOME PATH=$PATH`):

| Environment                    | `authMethod`   | Who pays                                   |
| ------------------------------ | -------------- | ------------------------------------------ |
| Nothing set                    | `claude.ai`    | Pro plan (`subscriptionType: pro`)         |
| `ANTHROPIC_PROFILE=maxcredits` | `oauth_token`  | The Console org, so the Max API credit     |
| `ANTHROPIC_API_KEY=…`          | API key        | The key's Console org (not tested; not needed) |
| `--bare`                       | API key only   | Ignores OAuth and profiles entirely        |

```mermaid
flowchart TD
    S[claude -p ...] --> Q1{ANTHROPIC_API_KEY set?}
    Q1 -- yes --> K[API key's org]
    Q1 -- no --> Q2{ANTHROPIC_PROFILE set?}
    Q2 -- "yes: maxcredits" --> P[Console org<br/>of the Max plan]
    Q2 -- no --> L[claude.ai login<br/>Pro plan limits]
    K --> C[(Max API credit)]
    P --> C
```

When the profile is used, Claude Code prints a warning to stderr: *claude.ai connectors are disabled because … another
auth source is set*. Expected, and harmless here.

The command (run from a scratch folder):

```sh
env -i HOME=$HOME PATH=$PATH ANTHROPIC_PROFILE=maxcredits \
  claude -p "<task>" --model claude-sonnet-5-5 --output-format json \
  --max-budget-usd 1 --no-session-persistence \
  --permission-mode acceptEdits --allowedTools "Read,Edit,Bash(python3 -m unittest*)"
```

- `env -i` keeps this session's own variables (`CLAUDECODE`, session ids) out of the child run.
- `--max-budget-usd` caps one run; `--allowedTools` and `acceptEdits` let it edit and test without prompts, nothing else.
- `--output-format json` returns the token usage and `total_cost_usd` for each run.

## Run A: smallest possible call

`"Reply with exactly the word: ok"` on Sonnet 5.5 → `ok`, 1.7 s, **$0.0215** ([raw](raw/A-profile-oauth.json)).

Nearly all of it is Claude Code's own context: 8,096 tokens written to the cache and 11,962 read, for a 2-token
prompt. **Fixed overhead per `claude -p` run: about 20K tokens of context**, which includes the tools, skills and
plugins configured in `~/.claude`.

Billing went from $99.99 to **$99.97** within minutes:

![Billing after claude -p](screenshots/01-billing-after-claude-p.jpg)

The Console's *Claude Code usage* page still showed "No data" (it lags like *Cost*).

## Run B: a real bug fix, Sonnet 5.5 vs Opus 5.5

[`task-template/`](task-template/) is a small module with three bugs, plus five tests: 4 failing, 1 passing.
Prompt: *fix `stats.py` so all tests pass, don't change the tests, run them, list the bugs fixed.* Each model ran on its
own copy ([`runs/`](runs/)), in parallel.

| Model      | Result           | Turns | Wall time | Cache write | Cache read | Output (thinking) | Cost        |
| ---------- | ---------------- | ----- | --------- | ----------- | ---------- | ----------------- | ----------- |
| Sonnet 5.5 | 5/5 tests pass   | 10    | 20 s      | 10,163      | 136,509    | 1,320 (80)        | **$0.0523** |
| Opus 5.5   | 5/5 tests pass   | 4     | 13 s      | 9,023       | 51,673     | 802 (53)          | **$0.0715** |

Both found all four problems (the `- 1` in `mean`, empty input in `mean`, the even-length `median`, `min` instead of `max` in
`mode`), and wrote the same fix except for one error message. Raw: [`raw/B-claude-sonnet-5-5.json`](raw/B-claude-sonnet-5-5.json),
[`raw/B-claude-opus-5-5.json`](raw/B-claude-opus-5-5.json).

- **Opus did it in fewer turns** (4 vs 10) and faster, so its cost was only 1.4× Sonnet's despite 2× the price.
- **Cache reads dominate.** Every turn re-reads the ~20K-token context; at 10% of the input price that's cheap, but it
  grows with turns. Fewer turns save money.

## Findings

1. **No API key needed**: `ANTHROPIC_PROFILE=maxcredits` for one command moves `claude -p` onto the credit, though
   the support article only names API keys. (Observed 2026-12-05; the billing rule could change, so watch the
   balance on bigger runs.)
2. **Never export `ANTHROPIC_PROFILE`** in a shell that starts interactive Claude Code: that session would leave Pro and
   bill the Console org.
3. A small, well-defined coding task costs **~$0.05–$0.07**: $100 ≈ 1,500+ such tasks.
4. Fixed overhead is ~20K context tokens per run, so tiny tasks are better batched into one run or sent to the plain
   API.
5. Opus 5.5 can be the cheaper choice on multi-step tasks because it needs fewer turns. Measure per task, not per token.

## Spend so far

| Trial | Spend    |
| ----- | -------- |
| 01    | $0.0035  |
| 02    | $0.1453  |
| Total | ≈ $0.15, so the balance should read ≈ $99.85 (it showed $99.97 after run A, before run B) |

## Open for later trials

- Lower the fixed overhead: `--setting-sources`, `--strict-mcp-config`, or `--bare` (needs an API key).
- A bigger real task on one of our repos, with `--max-budget-usd`.
- Agent SDK through the same profile.
