<!-- date: 2026-12-05 -->
<!-- updated: 2026-12-29 -->
# 03 — A leaner `claude -p`: cutting the fixed context

First run 2026-12-05 on Sonnet 5.5, repeated 2026-12-29 on Sonnet 5.6 and a newer Claude Code (2.1.358). Question:
trial 02 found about 18K tokens of fixed context in every `claude -p` run. Which flags cut it, and does a lean run still
do the job, for less?

**Answer: limiting the built-in tools is what matters.** `--tools` with the three tools the job needs cuts the context
from 18.4K to 6.6K tokens, and a bug-fix task gets **about 30% cheaper with the same result**. Replacing the system prompt
too brings it to **about 43% cheaper**. In the first round the same steps saved 39% and 50%: Claude Code's default context
has shrunk a little since, so there is less left to cut.

## Setup

[`run.sh`](run.sh) runs one `claude -p` on the credit (profile `maxcredits`, `env -i`, an empty `CLAUDE_CONFIG_DIR`, a
throwaway work folder, `--verbose` so the JSON is always a list, stdin from `/dev/null`) and prints one line: turns,
context tokens, cost, how many tools / MCP servers / skills were loaded. With `TASK_DIR` set it copies the task in and
runs the tests after. [`round-5.6.sh`](round-5.6.sh) holds every command of the second round.

Context = input + cache-write + cache-read tokens of the whole run.

## Part 1: what each flag removes (prompt: "Reply with exactly the word: ok", Haiku 5.5)

| Variant | Flags | Tools | Skills | Context | vs baseline | First round (2.1.337) |
| ------- | ----- | ----- | ------ | ------- | ----------- | --------------------- |
| V0 baseline | — | 23 | 18 | 18,399 | — | 19,987 |
| V1 | `--tools "Read,Edit,Bash"` | 3 | 18 | 6,580 | −64% | 7,440 |
| V2 | `--strict-mcp-config --no-chrome` | 23 | 18 | 18,406 | 0% | 19,953 |
| V3 | `--disable-slash-commands` | 21 | 0 | 21,332 | **+16%** | 21,527 |
| V4 | `--setting-sources ""` | 22 | 17 | 17,754 | −4% | 18,285 |
| V7 | `--tools ""` | 0 | 18 | 3,512 | −81% | 4,783 |
| **V5 lean** | V1 + V2 + V3 + V4 | 3 | 0 | **6,581** | **−64%** | 6,416 |
| **V6 lean + own prompt** | V5 + `--system-prompt "<one line>"` | 3 | 0 | **3,569** | **−81%** | 3,486 |

```mermaid
xychart-beta
    title "claude -p fixed context (tokens)"
    x-axis ["baseline", "no MCP", "no settings", "no skills", "3 tools", "lean", "lean+prompt"]
    y-axis "tokens" 0 --> 22000
    bar [18399, 18406, 17754, 21332, 6580, 6581, 3569]
```

The fixed context barely depends on the model: 18,000 tokens on Sonnet 5.6 and 17,006 on Opus 5.6 by default, 6,177 and
5,824 lean.

Notes:

- **Tool definitions are the bulk** (~12K of the 18K). MCP servers cost nothing here: their tools are deferred.
- **With an empty `CLAUDE_CONFIG_DIR`, `--tools` alone does all the work.** V1 and V5 are the same size, because there are
  no user settings, plugins or MCP servers to leave out. In the first round, which ran with the user's own `~/.claude`,
  the other flags removed another 1K. Without the empty folder, keep all of them.
- **Disabling skills makes it bigger**, in three runs out of three over both rounds. Our guess (not verified): without
  the skill tool, something else gets loaded inline. It's harmless inside the lean set.
- An own `--system-prompt` drops Claude Code's guidance (how to use the tools, how to write and check code). That's
  fine for small, well-specified jobs; it's a risk for open-ended ones.

## Part 2: the trial 02 bug fix with each setup (2 runs each)

Same task as trial 02 ([`task-template`](../02-claude-p/task-template/): four bugs, 5 tests, 4 failing). The prompt names
the test command (`python3 -m unittest -v`), and both `python` and `python3` forms are allowed. Sonnet 5.5 ran again the
same day as a control.

| Setup | Sonnet 5.6, 2 runs | Average | Saving | Sonnet 5.5, same day | Saving |
| ----- | ------------------ | ------- | ------ | -------------------- | ------ |
| baseline | $0.0463, $0.0447 | $0.046 | — | $0.045 | — |
| lean | $0.0321, $0.0304 | $0.031 | **−31%** | $0.030 | −33% |
| lean + own prompt | $0.0297, $0.0219 | $0.026 | **−43%** | $0.026 | −42% |

| Setup, Sonnet 5.6 | Turns | Context over the run | Output |
| ----- | ----- | ------- | ------ |
| baseline | 8, 6 | 99.6K, 99.5K | 1,387, 1,264 |
| lean | 8, 6 | 40.8K, 40.2K | 1,322, 1,232 |
| lean + own prompt | 6, 6 | 26.9K, 26.5K | 1,095, 1,121 |

All 12 runs ended with 5 of 5 tests passing. **Sonnet 5.6 costs the same as Sonnet 5.5** on this task in every setup.

**An earlier attempt failed usefully** ([`raw/attempt1-narrow-allowlist/`](raw/attempt1-narrow-allowlist/), first round):
with only `Bash(python3 -m unittest*)` allowed and no test command in the prompt, the models tried `python`, `pytest` and
pipes, were denied 1–4 times per run, and four of six runs reported "I couldn't run the tests", though their fixes were
right. **A narrow allowlist without naming the command costs turns and makes the report wrong.**

## Findings

1. **For headless jobs, always pass `--tools` with only the tools the job needs.** That alone removes ~64% of the fixed
   context.
2. The lean set for our runs:
   ```sh
   --tools "Read,Edit,Bash" --strict-mcp-config --no-chrome --disable-slash-commands --setting-sources ""
   ```
   It also makes runs independent of whatever is in `~/.claude` (plugins, hooks, settings): reproducible. An empty
   `CLAUDE_CONFIG_DIR` does the same job from the outside; we use both.
3. A one-line `--system-prompt` saves a further ~18%; use it only for well-specified jobs.
4. **Name the exact commands in the prompt** and allow them; denied commands burn turns and give wrong reports. On Opus
   5.6, name the edit tool too ([trial 02](../02-claude-p/)).
5. With the lean set, a small coding task costs ~$0.03 on Sonnet 5.6, so **$100 ≈ 3,000 such tasks**. Output tokens (~1.2K)
   are now a large part of the cost; asking for terse output is the next lever.
6. **Recheck these numbers after a Claude Code update.** The default context moved by 1.6K tokens in three weeks, with no
   change on our side.

## Spend

| Round | Spend |
| ----- | ----- |
| 2026-12-05 | $0.434 (22 runs recorded, ~$0.007 of reruns not recorded) |
| 2026-12-29 | $0.480 (24 runs) |

## Next

[Trial 04](../04-batch-api/): the Batch API, the same bulk job run normally and as a batch.
