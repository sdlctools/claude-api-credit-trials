<!-- date: 2026-12-05 -->
# 03 — A leaner `claude -p`: cutting the fixed context

Date: 2026-12-05. Question: trial 02 found ~20K tokens of fixed context in every `claude -p` run. Which flags cut it,
and does a lean run still do the job, for less?

**Answer: limiting the built-in tools is what matters.** Five flags cut the context from 20K to 6.4K tokens, and
a bug-fix task got **~40% cheaper with the same result**. Replacing the system prompt too brings it to **~50% cheaper**.

## Setup

[`run.sh`](run.sh) runs one `claude -p` on the credit (profile `maxcredits`, `env -i`, a throwaway temp folder,
`--verbose` so the JSON is always a list, stdin from `/dev/null`) and prints one line: turns, context tokens, cost,
how many tools / MCP servers / skills were loaded. With `TASK_DIR` set it copies the task in and runs the tests after.

Context = input + cache-write + cache-read tokens of the whole run.

## Part 1: what each flag removes (prompt: "Reply with exactly the word: ok", Haiku 5.5)

| Variant | Flags | Tools | Skills | Context | vs baseline |
| ------- | ----- | ----- | ------ | ------- | ----------- |
| V0 baseline | — | 26 | 27 | 19,987 | — |
| V1 | `--tools "Read,Edit,Bash"` | 5 | 27 | 7,440 | −63% |
| V2 | `--strict-mcp-config --no-chrome` | 24 | 27 | 19,953 | 0% |
| V3 | `--disable-slash-commands` | 25 | 0 | 21,527 | **+8%** (repeatable) |
| V4 | `--setting-sources ""` | 24 | 19 | 18,285 | −9% |
| V7 | `--tools ""` | 2 | 27 | 4,783 | −76% |
| **V5 lean** | V1 + V2 + V3 + V4 | 3 | 0 | **6,416** | **−68%** |
| **V6 lean + own prompt** | V5 + `--system-prompt "<one line>"` | 3 | 0 | **3,486** | **−83%** |

```mermaid
xychart-beta
    title "claude -p fixed context (tokens)"
    x-axis ["baseline", "no MCP", "no settings", "no skills", "3 tools", "lean", "lean+prompt"]
    y-axis "tokens" 0 --> 22000
    bar [19987, 19953, 18285, 21527, 7440, 6416, 3486]
```

Notes:

- **Tool definitions are the bulk** (~12.5K of the 20K). MCP servers cost nothing here: the Chrome tools are deferred.
- **Disabling skills made it bigger**, in two runs out of two. Our guess (not verified): without the skill tool,
  something else gets loaded inline. It's harmless inside the lean set.
- `--setting-sources ""` also changes the JSON output from a list to one object (a user setting makes it a list);
  `--verbose` makes it consistent.
- An own `--system-prompt` drops Claude Code's guidance (how to use the tools, how to write and check code). That's
  fine for small, well-specified jobs; it's a risk for open-ended ones.

## Part 2: the trial 02 bug fix with each setup (Sonnet 5.5, 2 runs each)

Same task as trial 02 ([`task-template`](../02-claude-p/task-template/): 3 bugs, 5 tests, 4 failing).

**Attempt 1** ([`raw/attempt1-narrow-allowlist/`](raw/attempt1-narrow-allowlist/)): with only `Bash(python3 -m unittest*)`
allowed and no test command in the prompt, the models tried `python` (not installed here), `pytest` and pipes, were
denied 1–4 times per run, and four of six runs reported "I couldn't run the tests", though their fixes were right.
**A narrow allowlist without naming the command costs turns and makes the report wrong.**

**Attempt 2**: the prompt names the command (`python3 -m unittest -v`) and both `python` and `python3` forms are allowed.

| Setup | Run | Turns | Context | Output | Cost | Tests after |
| ----- | --- | ----- | ------- | ------ | ---- | ----------- |
| baseline | 1 | 8 | 106,048 | 1,216 | $0.0479 | OK |
| baseline | 2 | 8 | 125,312 | 1,182 | $0.0488 | OK |
| lean | 1 | 8 | 29,236 | 1,159 | $0.0273 | OK |
| lean | 2 | 9 | 52,354 | 1,314 | $0.0313 | OK |
| lean + own prompt | 1 | 9 | 25,239 | 1,218 | $0.0236 | OK |
| lean + own prompt | 2 | 9 | 31,604 | 1,243 | $0.0246 | OK |

| Setup | Average cost | Saving |
| ----- | ------------ | ------ |
| baseline | $0.048 | — |
| lean | $0.029 | **−39%** |
| lean + own prompt | $0.024 | **−50%** |

All six fixed all four problems; their summaries were equally correct. One permission denial was left per run, the
same in all: the model first tried to edit with a `python3 - <<EOF` script, was denied, and used the Edit tool.

## Findings

1. **For headless jobs, always pass `--tools` with only the tools the job needs.** That alone removes ~63% of the fixed
   context.
2. The lean set for our runs:
   ```sh
   --tools "Read,Edit,Bash" --strict-mcp-config --no-chrome --disable-slash-commands --setting-sources ""
   ```
   It also makes runs independent of whatever is in `~/.claude` (plugins, hooks, settings): reproducible.
3. A one-line `--system-prompt` saves a further ~15%; use it only for well-specified jobs.
4. **Name the exact commands in the prompt** and allow them; denied commands burn turns and give wrong reports.
5. With the lean set, a small coding task costs ~$0.03, so **$100 ≈ 3,000+ such tasks**. Output tokens (~1.2K) are
   now a large part of the cost; asking for terse output is the next lever.

## Spend

| Trial | Spend |
| ----- | ----- |
| 01 + 02 | $0.149 |
| 03 | $0.434 (22 runs recorded, ~$0.007 of reruns not recorded) |
| Total | ≈ $0.58 |

## Next

Trial 04: the Batch API, the same bulk job run normally and as a batch.
