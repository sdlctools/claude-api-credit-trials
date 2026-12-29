<!-- date: 2026-12-05 -->
<!-- updated: 2026-12-29 -->
# 02 — Headless Claude Code (`claude -p`) on the credits

First run 2026-12-05 on the 5.5 models, repeated 2026-12-29 on Sonnet 5.6 and Opus 5.6. Questions: can `claude -p` run
on the Max credit without an API key, using the `ant` profile? Is it paid from the credit? What does a small real
coding task cost?

**Answers: yes, yes, and about $0.03–$0.10.** With `ANTHROPIC_PROFILE=maxcredits` set for that one command,
`claude -p` signs in to the Console org instead of the claude.ai login, and the promotional credit pays.
**No API key was needed.** A small bug fix costs **$0.03–0.04 on Sonnet 5.6** and **$0.096 on Opus 5.6**, or $0.079
with one more sentence in the prompt. Opus 5.6 was dearer than Opus 5.5 here ($0.064), at the same price per token:
it took twice as many turns.

## How Claude Code picks its credential

`claude auth status`, run with a clean environment (`env -i HOME=$HOME PATH=$PATH`):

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
env -i HOME=$HOME PATH=$PATH ANTHROPIC_PROFILE=maxcredits CLAUDE_CONFIG_DIR=$(mktemp -d) \
  claude -p "<task>" --model claude-opus-5-6 --output-format json \
  --max-budget-usd 0.3 --no-session-persistence \
  --permission-mode acceptEdits --allowedTools "Read,Edit,Bash(python3 -m unittest*),Bash(python -m unittest*)"
```

- `env -i` keeps the calling session's own variables (`CLAUDECODE`, session ids) out of the child run.
- The empty `CLAUDE_CONFIG_DIR` (added after [trial 08](../08-agent-sdk/)) makes a missing profile fail instead of
  falling back to the claude.ai login, and keeps user plugins and hooks out.
- `--max-budget-usd` caps one run; `--allowedTools` and `acceptEdits` let it edit and test without prompts, nothing else.
- `--output-format json` returns the token usage and `total_cost_usd` for each run.

## Run A: smallest possible call

`"Reply with exactly the word: ok"` on Sonnet 5.6 → `ok`, 1.6 s, **$0.0162** ([raw](raw-5.6/A-ok.json)).

Nearly all of it is Claude Code's own context: 5,975 tokens written to the cache and 12,025 read, for a 2-token answer.
**Fixed overhead per `claude -p` run: about 18K tokens of context** on Claude Code 2.1.358 with an empty config folder
(20K on 2.1.337 with the user's own `~/.claude`).

In the first run, Billing went from $99.99 to **$99.97** within minutes:

![Billing after claude -p](screenshots/01-billing-after-claude-p.jpg)

The Console's *Claude Code usage* page still showed "No data" (it lags like *Cost*).

## Run B: a real bug fix

[`task-template/`](task-template/) is a small module with four bugs in three functions, plus five tests: 4 failing, 1
passing. Prompt: *fix `stats.py` so all tests pass, don't change the tests, run them with `python3 -m unittest -v`, list
the bugs fixed.* Two runs per model, each on its own copy ([`runs-5.6/`](runs-5.6/)). The 5.5 models ran again the same
day, on the same Claude Code (2.1.358), so the difference is the model's.

| Model      | Result, both runs | Turns | API time | Cache write | Cache read | Output | Cost per run |
| ---------- | ---------------- | ----- | --------- | ----------- | ---------- | ------ | ----------- |
| **Sonnet 5.6** | 5/5 tests pass | 6, 3 | 16, 9 s | 9.2K, 8.2K | 90K, 50K | 1,269, 676 | **$0.045, $0.032** |
| **Opus 5.6** | 5/5 tests pass | 8, 8 | 15, 19 s | 9.2K, 9.1K | 110K, 110K | 1,415, 1,406 | **$0.096, $0.096** |
| Sonnet 5.5 | 5/5 tests pass | 8, 8 | 14, 14 s | 8.7K, 8.7K | 87K, 107K | 1,227, 1,216 | $0.043, $0.045 |
| Opus 5.5 | 5/5 tests pass | 4, 4 | 9, 12 s | 7.5K, 7.5K | 49K, 49K | 853, 861 | $0.064, $0.064 |

Every run found all four problems (the `- 1` in `mean`, empty input in `mean`, the even-length `median`, `min` instead of
`max` in `mode`) and left the tests alone. Opus 5.6 also pointed out a gap the tests don't cover: `median([])` raises
`IndexError` where `mode([])` raises `ValueError`.

### Why Opus 5.6 took twice the turns

The transcripts show it. Opus 5.5 rewrote the file in one `Write` call. Opus 5.6 tried to edit it with a
`python3 - <<EOF` script, which the allowlist denies, then read the file again and made three separate `Edit` calls.
Sonnet does the same in both versions; its cheap run (3 turns, $0.032) is the one that wrote the file in one shell
command.

One more sentence in the prompt, *"Change files only with the Edit tool."*, removes the denied call:

| Model | Without the sentence | With it (2 runs) |
| ----- | -------------------- | ------- |
| Opus 5.6 | $0.096, 8 turns, 1 denial | **$0.079**, 7 turns, 0 denials |
| Sonnet 5.6 | $0.032–0.045 | $0.040 and $0.067 (the second paid for a cold cache: 20.5K tokens written, not 9K) |

So it saves Opus 5.6 18%, and still doesn't bring it down to Opus 5.5 on this task.

## Findings

1. **No API key needed**: `ANTHROPIC_PROFILE=maxcredits` for one command moves `claude -p` onto the credit, though
   the support article only names API keys. (The billing rule could change, so watch the balance on bigger runs.)
2. **Never export `ANTHROPIC_PROFILE`** in a shell that starts interactive Claude Code: that session would leave its own
   plan and bill the Console org.
3. A small, well-defined coding task costs **~$0.03–$0.10**: $100 ≈ 1,000–3,000 such tasks.
4. **The same price per token isn't the same price per task.** Opus 5.6 and 5.5 share a price list, and this task cost
   1.5× as much on 5.6. The turns decide it: every turn rereads the context. Measure per task when you change models.
5. **Say how to edit, not only how to test.** A denied command costs a turn and what it wrote. Name the tool to edit
   with, as well as the test command ([trial 03](../03-lean-claude-p/) found the same for test commands).
6. Fixed overhead is ~18K context tokens per run, so tiny tasks are better batched into one run or sent to the plain
   API.
7. **Two runs of one small task.** This says how these models handle this fix under this allowlist, not which is cheaper
   in general: on the larger fix of [trial 06](../06-code-fix-pilot/) the comparison is a different one.

## Spend

| Run | Spend |
| ----- | -------- |
| 2026-12-05: 3 runs | $0.145 |
| 2026-12-29: A, 8 × B, 4 with the extra sentence | $0.765 |

## Next

- Lower the fixed overhead: [trial 03](../03-lean-claude-p/).
- A bigger real task with `--max-budget-usd`: [trial 06](../06-code-fix-pilot/).
- The Agent SDK through the same profile: [trial 08](../08-agent-sdk/).
