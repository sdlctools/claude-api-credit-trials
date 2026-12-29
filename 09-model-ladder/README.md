<!-- date: 2026-12-05 -->
<!-- updated: 2026-12-29 -->
# Trial 09: the model and effort ladder

First run 2026-12-05 on the 5.5 models. Sonnet and Opus repeated 2026-12-29 on 5.6, with the same tasks and the same
judge; Haiku 5.5 and Fable 5.2 haven't changed, so their rows are the first run's.

**Question.** How far down the models and effort levels can a task go and still pass? Where does Haiku 5.5 stop
being enough, and are Opus 5.6 and Fable 5.2 worth their price? The answer guides the model choice for every other trial.

**Short answer.** For anything well specified, go to the bottom: Haiku 5.5 at low effort. For reviewing a small module of
real code, **Sonnet 5.6 at low effort** is enough. In the 5.5 generation that took Opus at high effort, at 3.5 times the
price.
- **12 of 13 tasks didn't separate the models.** These included code from a tricky spec checked by 35 hidden tests,
  exact arithmetic over 150 CSV rows, combinatorics, and 7 seeded bugs among 5 decoys. On them, **Haiku 5.5 at low
  effort** scored 0.99 for **$0.021 for all 13**, 4% of what Opus 5.6 at high effort costs ($0.58) and 1% of
  Fable 5.2's ($2.23).
- **The real code review did separate the 5.5 models. It hardly separates the 5.6 ones.** The task was `archive.py` from
  trial 05's [example project](../05-code-review/README.md#the-example-project), against 5 findings that trial 05
  reproduced. Recall is the share of the 5 found; 5.6 models ran it 6 times each, the others 3 or 4 times.

  | Config | Recall, 5.6 | Cost per review | Recall, 5.5 | Cost per review |
  | ------ | ------ | --------------- | ------ | --------------- |
  | **Sonnet low** | **1.00 (6 of 6 runs perfect)** | **$0.058** | 0.80 | $0.030 |
  | Sonnet high | 1.00 (6 of 6) | $0.106 | 0.87 | $0.124 |
  | Opus low | 0.93 (4 of 6) | $0.104 | 0.60 | $0.051 |
  | Opus medium | 0.97 (5 of 6) | $0.117 | 0.93 | $0.176 |
  | Opus high | 0.90 (3 of 6) | $0.144 | 1.00 (3 of 3) | $0.205 |
  | Haiku 5.5 high | | | 0.80 | **$0.008** |
  | Fable 5.2 high | | | 0.87 | $0.684 |

- **Low effort is no longer the bad choice.** On 5.5 every low-effort config missed findings each time and made about 2
  wrong reports per review. On 5.6 the judge counted **no wrong report in any of the 30 reviews**, at any effort.
- **Effort levels moved.** Opus 5.6 at `low` thinks about three times as much as Opus 5.5 did, and costs twice as much; at
  `high` it writes a third less and costs 30% less. A level's name doesn't mean the same amount of work on a new model.
- **No refusals.** Sonnet 5.5 at low effort had refused a plain logic puzzle in 2 of 3 runs. Sonnet 5.6 solved it 3 of 3.
- **Don't stretch this to bigger reviews.** The five findings here are now too easy to rank the 5.6 models. On
  [trial 13](../13-haiku-merge/)'s larger review, Opus 5.6 finds 0.93 and Sonnet 5.6 0.70–0.74.

## Setup

- 13 tasks in [`tasks.py`](tasks.py), each graded automatically to a score from 0 to 1. Inputs are in [`tasks/`](tasks/).
  - **Routine (8):** trial 02's bug fix (9 hidden cases), a duration parser from a spec (28 hidden cases), an exact
    arithmetic evaluator from a spec (38 cases), a 7-bug hunt in a small shop module, a logic puzzle (unique
    solution checked by brute force), 5 questions over a 40-row CSV, action items with relative dates from an email
    thread, and a 120-word summary of trial 08 for a manager.
  - **Hard (5), added after the pilot:** Haiku at low effort aced all 8 routine tasks, so I added these:
    - a cron `next_fire` with Vixie day-OR rules (35 cases);
    - a 7-bug hunt with 5 correct decoys, where a wrong report costs half a point;
    - an exact count of strings with three constraints (8201);
    - 6 multi-step questions over 150 CSV rows;
    - **review-real:** the example project's `archive.py` + `text.py` at commit `ac85599`, against trial 05's
      merged and reproduced findings M6, M9, M27, M28 and M48. Recall only, because an unlisted report on real
      code may be true.
  - Every hidden test set and answer key was checked first: reference solutions in [`ref/`](ref/) pass 110 of 110
    cases. Each seeded bug was reproduced and each decoy tested correct. The check also found a real bug in a decoy,
    which I fixed.
- **8 configs:** Haiku 5.5 low/high, Sonnet 5.6 low/high, Opus 5.6 low/medium/high, Fable 5.2 high (and Sonnet 5.5 and
  Opus 5.5 at the same levels in the first round).
  - Plain Messages API, no tools, adaptive thinking, `output_config.effort`, and structured outputs for the JSON
    tasks. Streaming, `max_tokens` 64K (32K in the first round), same short system prompt for all. No refusal fallbacks, so every answer
    comes from the model named.
- **Reps:** 1 per task per config (2 for Haiku). review-real got 3 per config (4 for Haiku) in the first round, because it was
  the only task that separated them, and 6 per config on 5.6.
- **Judge:** Opus 5.5 at medium effort in both rounds, so that the scores compare, with structured output, for the bug hunts, review-real and the summary.
  It gets the answer key and must name any report it counts as wrong. The other tasks are graded by code.
- [`ladder.py`](ladder.py) runs, grades and reports. [`run.sh`](run.sh) runs it under `env -i` with
  `ANTHROPIC_PROFILE=maxcredits` on the one command.
  - Runs that already have a result are skipped.
  - `--budget` stops new runs once all the runs together reach the cap ($9 for runs only).

```mermaid
flowchart LR
    T[tasks.py<br/>13 tasks + hidden keys] --> L[ladder.py run<br/>8 configs, streaming]
    L -->|maxcredits profile| API[Claude API]
    L --> R[raw-5.6/runs/config/task-rN.json]
    R --> G{ladder.py grade}
    G -->|code| C[grade_code.py<br/>hidden cases, own process]
    G -->|JSON| E[exact answers]
    G -->|review, summary| J[judge: Opus 5.5 medium]
    G --> S[raw-5.6/grades.jsonl] --> P[ladder.py report]
```

## Commands

```bash
./round-5.6.sh        # the whole second round: runs, grades, report
# what it does:
./run.sh run --configs sonnet-low,sonnet-high,opus-low,opus-medium,opus-high --tasks <the 12> --reps 1
./run.sh run --configs sonnet-low,sonnet-high,opus-low,opus-medium,opus-high --tasks review-real --reps 6
./run.sh run --configs sonnet-low --tasks puzzle --reps 3     # does the old refusal come back?
./run.sh grade && ./run.sh report > raw-5.6/report.md
```

## Results

**One pass over all 13 tasks (rep 0):**

| Config | Cost, 13 tasks | vs Opus 5.6 high | Mean latency | Score, 12 synthetic tasks | review-real recall |
| ------ | -------------- | ------------ | ------------ | ------------------------- | ------------------ |
| Haiku 5.5 low | $0.021 | 0.04× | 13 s | 0.99 | 0.65 |
| Haiku 5.5 high | $0.038 | 0.07× | 22 s | 1.00 | 0.80 |
| **Sonnet 5.6 low** | $0.246 | 0.42× | 10 s | 1.00 | **1.00** |
| Sonnet 5.6 high | $0.383 | 0.66× | 16 s | 1.00 | **1.00** |
| Opus 5.6 low | $0.477 | 0.82× | 12 s | 0.99 | 0.93 |
| Opus 5.6 medium | $0.517 | 0.89× | 14 s | 0.98 | 0.97 |
| Opus 5.6 high | $0.581 | 1.00× | 15 s | 0.98 | 0.90 |
| Fable 5.2 high | $2.230 | 3.84× | 37 s | 1.00 | 0.87 |

The recall column is the mean over all runs of that task. **The same table for 5.5:**

| Config | Cost, 13 tasks | Mean latency | Score, 12 synthetic tasks | review-real recall |
| ------ | -------------- | ------------ | ------------------------- | ------------------ |
| Sonnet 5.5 low | $0.231 | 10 s | 0.89 (puzzle refused) | 0.80 |
| Sonnet 5.5 high | $0.429 | 20 s | 1.00 | 0.87 |
| Opus 5.5 low | $0.385 | 10 s | 0.97 | 0.60 |
| Opus 5.5 medium | $0.685 | 20 s | 1.00 | 0.93 |
| Opus 5.5 high | $0.822 | 25 s | 1.00 | 1.00 |

The only synthetic points the 5.6 models lost were on the **summary for a manager**: Opus 5.6 scored 0.86, 0.71 and 0.71 at
low, medium and high. Its summaries were accurate but left out a detail the key asks for (how the other login is kept out
of reach). It writes shorter than 5.5 did; if a summary must cover certain points, name them.

**review-real, per config:**

| Config | Runs | Recall | M6 | M9 | M27 | M28 | M48 | Wrong reports / run | Items / run | Cost / run | Latency |
| ------ | ---- | ------ | -- | -- | --- | --- | --- | ------------------- | ----------- | ---------- | ------- |
| Haiku 5.5 low | 4 | 0.65 | 0/4 | 4/4 | 1/4 | 4/4 | 4/4 | 2.0 | 8.8 | $0.0035 | 30 s |
| Haiku 5.5 high | 4 | 0.80 | 1/4 | 4/4 | 3/4 | 4/4 | 4/4 | 0.2 | 9.0 | $0.0084 | 74 s |
| **Sonnet 5.6 low** | 6 | **1.00** | **6/6** | 6/6 | 6/6 | 6/6 | 6/6 | 0.0 | 8.7 | $0.058 | 33 s |
| Sonnet 5.6 high | 6 | 1.00 | 6/6 | 6/6 | 6/6 | 6/6 | 6/6 | 0.0 | 8.5 | $0.106 | 66 s |
| Opus 5.6 low | 6 | 0.93 | 4/6 | 6/6 | 6/6 | 6/6 | 6/6 | 0.0 | 8.0 | $0.104 | 36 s |
| Opus 5.6 medium | 6 | 0.97 | 5/6 | 6/6 | 6/6 | 6/6 | 6/6 | 0.0 | 8.3 | $0.117 | 43 s |
| Opus 5.6 high | 6 | 0.90 | 3/6 | 6/6 | 6/6 | 6/6 | 6/6 | 0.0 | 7.8 | $0.144 | 54 s |
| Fable 5.2 high | 3 | 0.87 | 1/3 | 3/3 | 3/3 | 3/3 | 3/3 | 0.0 | 7.3 | $0.684 | 174 s |
| Sonnet 5.5 low | 3 | 0.80 | 0/3 | 3/3 | 3/3 | 3/3 | 3/3 | 2.0 | 10.0 | $0.030 | 15 s |
| Sonnet 5.5 high | 3 | 0.87 | 1/3 | 3/3 | 3/3 | 3/3 | 3/3 | 1.0 | 10.3 | $0.124 | 90 s |
| Opus 5.5 low | 3 | 0.60 | 0/3 | 3/3 | 0/3 | 3/3 | 3/3 | 2.0 | 10.0 | $0.051 | 14 s |
| Opus 5.5 medium | 3 | 0.93 | 2/3 | 3/3 | 3/3 | 3/3 | 3/3 | 0.7 | 10.0 | $0.176 | 78 s |
| Opus 5.5 high | 3 | 1.00 | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 | 0.3 | 9.3 | $0.205 | 92 s |

- **M6** is the hard one, and now the only one a 5.6 model misses. The secret patterns start with `\b` and run on the raw
  JSON line, so a secret right after an escaped `\n` follows the letter `n` and isn't matched. Finding it takes reading
  `text.py` against how `archive.py` calls it. The misses named the right line but blamed another gap in the patterns,
  and the judge didn't credit those.
- **M27**, a `forget` undone by the next collect, was the one low effort missed on Opus 5.5 every time. Every 5.6 run
  found it.
- **Opus 5.6 high isn't measurably worse than low or medium.** The three differ by one or two M6 finds in six runs.
- Full tables, output tokens per task included, are in [`raw-5.6/report.md`](raw-5.6/report.md) and, for 5.5,
  [`raw/report.md`](raw/report.md). Every response is in `raw-5.6/runs/` or `raw/runs/`, and every grade, with the judge's
  notes, in `grades.jsonl` beside them.

## Findings

1. **Haiku 5.5 is enough for well-specified work.** It handles code from a precise spec with tests, extraction,
   arithmetic, puzzles, and seeded bugs. At $0.10/$0.50 per million tokens even its long thinking is nearly free:
   it wrote 1.4–2.6× the output tokens of Opus 5.6 high and still cost 1/15 to 1/28 as much.
2. **For a review of a small module, use Sonnet 5.6 at low effort.** It found every finding in every run at $0.058, for 28%
   of what the first round's winner, Opus 5.5 high, cost. High effort added nothing but price here.
3. **More effort doesn't buy more on 5.6 for a job this size.** Start at the default, `medium`, or below, and raise it only
   when a measurement shows a gain.
4. **Rerun your effort choice when the model changes.** Our first-round rule, "never low effort for reviews", was right for
   5.5 and wrong three weeks later.
5. **Fable 5.2 at high effort isn't worth it on this review:** 5–12× the cost of the 5.6 configs, and less found.
6. **Haiku 5.5 at high effort is still the cheapest reviewer:** 0.80 recall for a seventh of Sonnet 5.6 low's price.
   [Trial 13](../13-haiku-merge/) runs it several times and merges the results.
7. **Check `stop_reason` before using an answer**, even though nothing was refused this time.

**Limits.** These are small samples: one run per synthetic task, and 3–6 per config on the review. The review is one file
with 5 findings, and at this level it no longer ranks the models. The judge is Opus 5.5. An Opus 5.5 session wrote the
synthetic tasks, so they may sit inside what these models find easy. No tools were used, so agentic work with tools might
rank differently: in [trial 02](../02-claude-p/) Opus 5.6 was dearer than 5.5.

## Spend

| Item | Cost |
| ---- | ---- |
| First round: 148 requests over 8 configs, $7.537, and the judge, $1.887 (Billing: the same) | $9.42 |
| Second round: 92 requests over 5 configs, $4.876, and the judge, $1.605 | $6.48 |

## Next

- [Trial 10](../10-web-research/), web search + web fetch.
- N × Haiku 5.5 high reviews merged, against one Opus review, on a larger part of the example project:
  [trial 13](../13-haiku-merge/).
