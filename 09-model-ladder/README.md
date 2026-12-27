<!-- date: 2026-12-05 -->
# Trial 09: the model and effort ladder

**Question.** How far down the models and effort levels can a task go and still pass? Where does Haiku 5.5 stop
being enough, and is Fable 5.2 worth its price over Opus 5.5? The answer guides the model choice for every later
trial and for the code fixes that trial 06 started.

**Short answer.** For anything well specified, go to the bottom. On judgment over real code, take Opus 5.5 at high
effort, not a bigger model or a lower effort.
- **12 of 13 tasks didn't separate the models.** These included code from a tricky spec checked by 35 hidden tests,
  exact arithmetic over 150 CSV rows, combinatorics, and 7 seeded bugs among 5 decoys. On them, **Haiku 5.5 at low
  effort** scored 0.99 for **$0.021 for all 13**, 3% of what Opus 5.5 at high effort costs ($0.82) and 1% of
  Fable 5.2's ($2.23).
- **The real code review separated them.** The task was `archive.py` from trial 05's
  [example project](../05-code-review/README.md#the-example-project), against 5 findings that trial 05 reproduced.

  | Config | Recall | Cost per review |
  | ------ | ------ | --------------- |
  | Opus 5.5 high | 1.00 (3 of 3 runs perfect) | $0.20 |
  | Opus 5.5 medium | 0.93 | $0.18 |
  | Fable 5.2 high | 0.87 | $0.68 |
  | Sonnet 5.5 high | 0.87 | $0.12 |
  | Haiku 5.5 high | 0.80 | **$0.008** |
  | Opus 5.5 low | 0.60 | $0.05 |

- **Effort matters more than the model for judgment.** Opus at low effort did worse than Haiku at high effort (0.60
  against 0.80) and missed the same two findings every time. All three low-effort configs made about 2 wrong
  reports per review.
- **Fable 5.2 wasn't worth it here.** It cost 3.3× Opus high per review and found less, though it made no wrong
  reports.
- **Sonnet 5.5 at low effort refused a plain logic puzzle** in 2 of 3 runs (`stop_reason: refusal`, category
  `reasoning_extraction`). It wrote a wrong answer first and was billed for it. No other config refused anything.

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
- **8 configs:** Haiku 5.5 low/high, Sonnet 5.5 low/high, Opus 5.5 low/medium/high, Fable 5.2 high.
  - Plain Messages API, no tools, adaptive thinking, `output_config.effort`, and structured outputs for the JSON
    tasks. Streaming, `max_tokens` 32K, same short system prompt for all. No refusal fallbacks, so every answer
    comes from the model named.
- **Reps:** 1 per task per config (2 for Haiku). review-real got 3 per config (4 for Haiku), because it was the only
  task that separated them.
- **Judge:** Opus 5.5 at medium effort, with structured output, for the bug hunts, review-real and the summary.
  It gets the answer key and must name any report it counts as wrong. The other tasks are graded by code.
- [`ladder.py`](ladder.py) runs, grades and reports. [`run.sh`](run.sh) runs it under `env -i` with
  `ANTHROPIC_PROFILE=maxcredits` on the one command.
  - Runs that already have a result are skipped.
  - `--budget` stops new runs once all the runs together reach the cap ($9 for runs only).

```mermaid
flowchart LR
    T[tasks.py<br/>13 tasks + hidden keys] --> L[ladder.py run<br/>8 configs, streaming]
    L -->|maxcredits profile| API[Claude API]
    L --> R[raw/runs/config/task-rN.json]
    R --> G{ladder.py grade}
    G -->|code| C[grade_code.py<br/>hidden cases, own process]
    G -->|JSON| E[exact answers]
    G -->|review, summary| J[judge: Opus 5.5 medium]
    G --> S[raw/grades.jsonl] --> P[ladder.py report]
```

## Commands

```bash
./run.sh run --configs haiku-low --reps 1                    # pilot: 8 routine tasks, $0.006, all passed
./run.sh run --configs haiku-low --tasks cron,bughunt-hard,count,csv-hard,review-real --reps 1   # pilot, hard tier
./run.sh run --configs haiku-low,haiku-high --reps 2
./run.sh run --configs sonnet-low,sonnet-high --reps 1
./run.sh run --configs opus-low,opus-medium,opus-high --reps 1 --workers 8
./run.sh run --configs fable-high --reps 1 --workers 7
./run.sh run --configs sonnet-low,...,fable-high --tasks review-real --reps 3   # plus Haiku --reps 4
./run.sh run --configs sonnet-low --tasks puzzle --reps 3     # does the refusal repeat?
./run.sh grade --workers 8 && ./run.sh report > raw/report.md
```

## Results

**One pass over all 13 tasks (rep 0):**

| Config | Cost, 13 tasks | vs Opus high | Mean latency | Score, 12 synthetic tasks | review-real recall |
| ------ | -------------- | ------------ | ------------ | ------------------------- | ------------------ |
| Haiku 5.5 low | $0.021 | 0.03× | 13 s | 0.99 | 0.65 |
| Haiku 5.5 high | $0.038 | 0.05× | 22 s | 1.00 | 0.80 |
| Sonnet 5.5 low | $0.231 | 0.28× | 10 s | 0.89 (puzzle refused) | 0.80 |
| Sonnet 5.5 high | $0.429 | 0.52× | 20 s | 1.00 | 0.87 |
| Opus 5.5 low | $0.385 | 0.47× | 10 s | 0.97 | 0.60 |
| Opus 5.5 medium | $0.685 | 0.83× | 20 s | 1.00 | 0.93 |
| Opus 5.5 high | $0.822 | 1.00× | 25 s | 1.00 | **1.00** |
| Fable 5.2 high | $2.230 | 2.71× | 37 s | 1.00 | 0.87 |

The recall column is the mean over 3 runs (4 for Haiku). Below 1.00 on the synthetic tasks:
- **Haiku low:** summary 0.86, no recommendation for the manager.
- **Haiku high:** summary 0.71 in one of its two runs (left out the empty `CLAUDE_CONFIG_DIR`).
- **Sonnet low:** the puzzle (refused, wrong), bughunt-hard 0.71 (missed the token bucket's double refill, plus 2
  wrong reports), bughunt 0.93.
- **Opus low:** the summary 0.71 and bughunt-hard 0.93 (1 wrong report).

**review-real, per config:**

| Config | Runs | Recall | M6 | M9 | M27 | M28 | M48 | Wrong reports / run | Items / run | Cost / run | Latency |
| ------ | ---- | ------ | -- | -- | --- | --- | --- | ------------------- | ----------- | ---------- | ------- |
| Haiku low | 4 | 0.65 | 0/4 | 4/4 | 1/4 | 4/4 | 4/4 | 2.0 | 8.8 | $0.0035 | 30 s |
| Haiku high | 4 | 0.80 | 1/4 | 4/4 | 3/4 | 4/4 | 4/4 | 0.2 | 9.0 | $0.0084 | 74 s |
| Sonnet low | 3 | 0.80 | 0/3 | 3/3 | 3/3 | 3/3 | 3/3 | 2.0 | 10.0 | $0.030 | 15 s |
| Sonnet high | 3 | 0.87 | 1/3 | 3/3 | 3/3 | 3/3 | 3/3 | 1.0 | 10.3 | $0.124 | 90 s |
| Opus low | 3 | 0.60 | 0/3 | 3/3 | 0/3 | 3/3 | 3/3 | 2.0 | 10.0 | $0.051 | 14 s |
| Opus medium | 3 | 0.93 | 2/3 | 3/3 | 3/3 | 3/3 | 3/3 | 0.7 | 10.0 | $0.176 | 78 s |
| **Opus high** | 3 | **1.00** | **3/3** | 3/3 | 3/3 | 3/3 | 3/3 | 0.3 | 9.3 | $0.205 | 92 s |
| Fable high | 3 | 0.87 | 1/3 | 3/3 | 3/3 | 3/3 | 3/3 | 0.0 | 7.3 | $0.684 | 174 s |

- **M6** was the hard one. The secret patterns start with `\b` and run on the raw JSON line, so a secret right
  after an escaped `\n` follows the letter `n` and isn't matched. Finding it takes reading `text.py` against how
  `archive.py` calls it. Most misses named the right line but blamed a different cause (JSON quoting), and the
  judge didn't credit those.
- **M27**, a `forget` undone by the next collect, is the one low effort misses on Opus every time.
- Full tables, output tokens per task included, are in [`raw/report.md`](raw/report.md). Every response is in
  `raw/runs/`, and every grade, with the judge's notes, is in `raw/grades.jsonl`.

## Findings

1. **Haiku 5.5 is enough for well-specified work.** It handles code from a precise spec with tests, extraction,
   arithmetic, puzzles, and seeded bugs. At $0.10/$0.50 per million tokens even its long thinking is nearly free:
   it wrote 2–5× the output tokens of Opus and still cost about 1/40 as much.
2. **For judgment over real code, use Opus 5.5 at high effort.** It was the only config that found every finding in
   every run, at $0.20 a review. Medium is 14% cheaper and missed M6 once. For the remaining code fixes, Opus 5.5
   high stays the choice.
3. **Don't use low effort for reviews.** At low effort Haiku, Sonnet and Opus all missed M6 every time, and Haiku
   and Opus also missed M27 in nearly every run. Each made about 2 wrong reports per run. Opus low does well on
   tasks with a spec, but on a review it's the worst config.
4. **Fable 5.2 at high effort didn't beat Opus high on this review**, at 3.3× the cost and 1.9× the time. It reported
   the fewest items with no wrong ones, so it leans toward precision. Keep Fable for problems shown to need it.
5. **Haiku 5.5 at high effort is a cheap reviewer:** 0.80 recall and the fewest wrong reports after Fable, for 4% of
   Opus high's price. Running it several times and merging the results (about 5 Haiku reviews for one Opus review)
   is untested and could be worth a trial.
6. **Sonnet 5.5 at low effort had false refusals.** It refused the logic puzzle twice in three runs, as
   `reasoning_extraction`, after writing a (wrong) answer, and the output was billed. At high effort it didn't.
   Opus and Haiku never refused. Without fallbacks, check `stop_reason` before using an answer.
7. **The judge took 20% of the cost:** $1.89 of $9.42. Each review-real grade cost about $0.05, since the judge
   reads the whole module. A cheaper judge (Haiku high, given finding 5) would cut that; it hasn't been tested.
8. **Latency:** Sonnet low and Opus low are fastest (about 10 s a task); Fable is slowest (37 s a task, 174 s on the
   review). Haiku high thinks long: on the review it took 74 s, about as long as Opus medium (78 s).

**Limits.** These are small samples: one run per synthetic task for Sonnet, Opus and Fable, and 3–4 per config
on the review. The review is one file with 5 findings. The judge is Opus 5.5 and may prefer its own wording. I
(Opus 5.5) wrote the synthetic tasks, so they may sit inside what models of this generation find easy. No tools
were used, so agentic work with tools might rank differently.

## Spend

| Item | Cost |
| ---- | ---- |
| Runs: 148 requests over 8 configs | $7.537 |
| Judge: 56 of the 148 grades (Opus 5.5 medium) | $1.887 |
| **Trial total** | **$9.42** |

- Per config, all runs: Haiku low $0.05, Haiku high $0.09, Sonnet low $0.30, Sonnet high $0.66, Opus low $0.49,
  Opus medium $1.03, Opus high $1.23, Fable high $3.69.
- **Billing confirms it:** $62.12 before, **$52.70 after**, the same as the runs' own $9.42 to the cent
  ([screenshot](screenshots/01-billing-after-ladder.jpg)). Spent so far in the research: **$47.30**.

## Next

- [Trial 10](../10-web-research/), web search + web fetch. Per this trial, the research job runs on Sonnet 5.5 high or Opus 5.5
  medium, and anything mechanical on Haiku.
- A follow-up: N × Haiku 5.5 high reviews merged, against one Opus 5.5 high review, on a larger part of the example
  project. That became [trial 13](../13-haiku-merge/).
