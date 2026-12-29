<!-- date: 2026-12-05 -->
<!-- updated: 2026-12-29 -->
# Trial 13: several Haiku 5.5 reviews merged, against one Opus review

First run 2026-12-05 against Opus 5.5. Opus repeated 2026-12-29 on Opus 5.6, and Sonnet 5.6 added. The Haiku 5.5 reviews
and merges are the first run's (that model hasn't changed), and the same judge graded both rounds.

**Question.** One Haiku 5.5 high run misses some findings in a real code review, and a stronger model costs far more. Do
several Haiku runs, merged, find as much for less? And does the same hold for web research?

**Short answer.** Yes, and it still holds against Opus 5.6, though the gap has narrowed. Six Haiku 5.5 high reviews merged
by Haiku found **every** verified finding for **$0.15**. One Opus 5.6 run found 8 or 9 of 9 for **$0.30**, up from 7–8 for
$0.49 on Opus 5.5. The catch with Haiku is a longer list (21 items against 12) and a run that needs a 64K output cap. Of
the merged list's 9 items that no earlier review knew, I tested 3 and all 3 are real bugs. **Sonnet 5.6 isn't enough
here:** it found 6–7 of 9.

| Review B: `check.py` + `memory.py`, 1,203 lines, 9 verified findings | Found | Items | Cost |
| ---------------------------------------------------------------------- | ----- | ----- | ---- |
| Haiku 5.5 high, one run (mean of 6) | 5.5 of 9 (0.61) | 9–12 | $0.024 |
| Sonnet 5.6 low, one run (3 runs) | 6, 7, 6 (0.70) | 11–12 | $0.115 |
| Sonnet 5.6 high, one run (3 runs) | 7, 7, 6 (0.74) | 12 | $0.20 |
| **Opus 5.6 medium, one run (3 runs)** | 9, 8, 8 (**0.93**) | 12 | **$0.30** |
| Opus 5.6 high, one run (3 runs) | 9, 8, 8 (0.93) | 12 | $0.36 |
| Opus 5.5 high, one run (2 runs) | 7, 8 (0.83) | 12 | $0.49 |
| Union of 3 Haiku runs (mean over all 20 triples) | 0.84 | — | $0.07 |
| **6 Haiku runs + a Haiku 5.5 high merge** | **9 of 9** | 21 | **$0.15** |
| 6 Haiku runs + an Opus 5.6 medium merge | 9 of 9 | 21 | $0.43 |

| Review A: trial 09's `archive.py`, 5 verified findings (runs reused) | Found | Items | Cost |
| --------------------------------------------------------------------- | ----- | ----- | ---- |
| Haiku 5.5 high, one run (mean of 4) | 0.80 | 8–10 | $0.008 |
| **Sonnet 5.6 low, one run** (3 runs here, 6 in trial 09) | **1.00 every run** | 8–9 | **$0.058** |
| Opus 5.6 high, one run (3 runs here, 6 in trial 09) | 0.93 (0.90 over the 6) | 7–9 | $0.14 |
| **4 Haiku runs + a Haiku merge** | **5 of 5** | 17 | **$0.039** |
| 4 Haiku runs + an Opus 5.6 medium merge | 5 of 5 | 16 | $0.19 |

- **How big the review is decides which model you need.** On A's 300 lines Sonnet 5.6 low found everything, every time. On
  B's 1,200 lines it missed two or three findings a run, and mostly the same ones: M14 and M31 in all three. Repeating it
  doesn't fix that: its three runs together reach 7 of 9.
- **Opus 5.6 is better and cheaper than Opus 5.5** here: 8.3 findings a run against 7.5, for 26% less at `high`, because it
  writes 11.9–13.6K output tokens instead of 17–21K. **`medium` found as much as `high`** for 15% less.
- **Recall climbs steadily with the number of Haiku runs, because each misses different findings.** On B the
  mean over subsets goes 0.61 → 0.76 → 0.84 → 0.91 → 0.96 → 1.00 for 1 to 6 runs. Between four and five runs match one
  Opus 5.6 run (0.93), at a third of its price; three were enough to match Opus 5.5.
- **A Haiku merge is enough.** Haiku high, Opus 5.5 and Opus 5.6 each made 21 items from B's 64 raw reports, and
  all kept the 9 findings. The Haiku merge cost $0.008, Opus 5.6's $0.28.
- **The longer list isn't mostly noise.** I matched every item against all 33 findings that trial 05's first review
  had in these two files. Opus 5.6's runs: 10–11 known of 12 items, 1–2 unknown. The merges: 12 known (9 key + 3 others) of
  21, 9 unknown. I tested 3 of the 9 unknown at the reviewed commit, and **all 3 are real bugs that review missed**:
  - `_rank` crashes on a JSON `Infinity`, an `OverflowError` the `except` doesn't catch;
  - `_without_script_sentence`'s regex backtracks exponentially (26 blank lines take 2.2 s, doubling with each
    one);
  - a lone surrogate in a kept script crashes the check with `UnicodeEncodeError`.
- **Haiku high needs room.** On the 26K-token review it thought for 34–49K output tokens; trial 09's 32K cap cut
  the first run off mid-JSON ($0.02 wasted, kept in `raw/capped/`). Use `max_tokens` 64K.
- **Research was the same pattern in the first round, and isn't as clear now.** See [trial 10](../10-web-research/).

## Setup

- [`merge.py`](merge.py), run by [`run.sh`](run.sh) under `env -i` with `ANTHROPIC_PROFILE=maxcredits` on the one
  command. Every call goes through trial 09's `ladder.call` for identical requests: streaming, adaptive thinking,
  `output_config.effort`, a JSON schema, and the system prompt "You are a careful senior engineer. Be exact."
  `max_tokens` is 64K here.
- **Review A** is trial 09's `review-real`: `archive.py` + `text.py` from trial 05's
  [example project](../05-code-review/README.md#the-example-project) (dream-cli) at `ac85599` (6.5K tokens), with
  key findings M6, M9, M27, M28 and M48. Its Haiku, Sonnet and Opus runs come from trial 09, with no
  new calls.
- **Review B** is new: `dream/check.py` + `dream/memory.py` at `ac85599` (`data/`, 25.7K tokens with the prompt).
  - A context paragraph, written in the style of trial 09's, describes what dream does, that these checks are a
    security boundary, and that MEMORY.md is @-imported. It doesn't hint at any finding beyond what review A's
    paragraph did.
  - The key is the 9 findings trial 05 placed first in `check.py` and its verifiers reproduced: M2, M14, M15, M16,
    M17, M21, M29, M31, M32. Each is in `KEY_B`, one or two sentences.
  - The reviewer may report at most 12 items, each with file, function, line and problem.
- **Second round:** Opus 5.6 high and medium, and Sonnet 5.6 low and high, three runs each on B; Opus 5.6 medium as a
  merger over the same Haiku reviews. Trial 09's new runs stand in for A.
- **Merge:** one call with all of a target's Haiku reviews, then the same code. It asks for one item per distinct
  cause, drops what isn't real after reading the code, keeps single-run finds, has no limit on the count, and gives
  each item `runs` (how many reviews had it). Mergers: Haiku 5.5 high and Opus medium.
- **Judge:** Opus 5.5 medium in both rounds, given the key and the review but **not the code**, so a grade costs 1.5–3¢ instead
  of trial 09's 5¢.
  - It marks each key finding found or not: right place and same problem.
  - It also counts the review's items, and how many of them match the key.
  - It re-graded review A's 7 old runs and agreed with trial 09's judge, which had the code, on all 7.
- **Precision check** (`extjudge`): the same judge maps every item of B's Opus and Sonnet runs and the merges onto trial
  05's 33 findings that touch `check.py` or `memory.py` (title + 300 characters each), or "none".
- **Local probes**, which used no credit: three "none" items were tested at `ac85599` from a `git archive` copy in
  `/tmp`, which leaves the project's repo untouched.

```mermaid
flowchart LR
    C[code at ac85599] --> H1[Haiku high r0] & H2[r1] & H3[...] & H6[r5]
    C --> O1[Opus high r0] & O2[r1]
    H1 & H2 & H3 & H6 --> M[merge: Haiku high or Opus medium<br/>dedupe, drop unreal, count runs]
    C --> M
    M --> J{judge: Opus medium<br/>key only}
    O1 & O2 --> J
    H1 & H2 & H3 & H6 --> J
    J --> R[recall, union curves, items]
```

## Commands

```bash
./run.sh prep                                  # data/ from the example project at ac85599; review A's runs from trial 09
./run.sh run B haiku-high 0                    # pilot (first try hit the 32K cap; see raw/capped/)
printf 'haiku-high 1\nhaiku-high 2\nhaiku-high 3\nhaiku-high 4\nhaiku-high 5\nopus-high 0\n' |
  xargs -P 6 -L 1 sh -c './run.sh run B $0 $1'
./run.sh run B opus-high 1
./run.sh merge A haiku-high; ./run.sh merge A opus-medium; ./run.sh merge B haiku-high; ./run.sh merge B opus-medium
for c in opus-high opus-medium sonnet-low sonnet-high; do for r in 0 1 2; do ./run.sh run B $c $r; done; done   # 5.6
./run.sh judge && ./run.sh extjudge && ./run.sh report > raw-5.6/report.txt
```

## Results

**Review B, single runs** (all `end_turn`; six at a time):

| Run | Found (M2 M14 M15 M16 M17 M21 M29 M31 M32) | Items | Output tokens | Time | Cost |
| --- | ------------------------------------------ | ----- | ------------- | ---- | ---- |
| Haiku high r0 | x x x x x . x x . (7) | 12 | 41.7K | 191 s | $0.023 |
| Haiku high r1 | x x x . x x x . . (6) | 12 | 42.4K | 198 s | $0.024 |
| Haiku high r2 | . x x . x . x . x (5) | 10 | 44.7K | 207 s | $0.025 |
| Haiku high r3 | x . x . x . x . x (5) | 11 | 49.4K | 222 s | $0.027 |
| Haiku high r4 | x x x . x . x . . (5) | 10 | 45.0K | 209 s | $0.025 |
| Haiku high r5 | . x x . x . x x . (5) | 9 | 33.9K | 157 s | $0.020 |
| **Opus 5.6 high** r0 | x x x x x x x x x (9) | 12 | 11.9K | 105 s | $0.341 |
| Opus 5.6 high r1 | x x x x x x x . x (8) | 12 | 13.0K | 114 s | $0.363 |
| Opus 5.6 high r2 | x x x x x x x . x (8) | 12 | 13.6K | 124 s | $0.375 |
| **Opus 5.6 medium** r0 | x x x x x x x x x (9) | 12 | 9.1K | 83 s | $0.286 |
| Opus 5.6 medium r1 | x . x x x x x x x (8) | 12 | 9.9K | 90 s | $0.302 |
| Opus 5.6 medium r2 | x x x x x x x . x (8) | 12 | 11.1K | 101 s | $0.326 |
| **Sonnet 5.6 high** r0 | x x x x x . x . x (7) | 12 | 12.6K | 83 s | $0.178 |
| Sonnet 5.6 high r1 | x x x x x x . . x (7) | 12 | 16.5K | 109 s | $0.216 |
| Sonnet 5.6 high r2 | x . x x x . x . x (6) | 12 | 16.2K | 107 s | $0.213 |
| **Sonnet 5.6 low** r0 | x . x x x . x . x (6) | 12 | 6.5K | 47 s | $0.116 |
| Sonnet 5.6 low r1 | x . x x x x x . x (7) | 12 | 6.4K | 47 s | $0.116 |
| Sonnet 5.6 low r2 | x . x . x x x . x (6) | 11 | 6.1K | 44 s | $0.113 |
| Opus 5.5 high r0 | x x x . x x x . x (7) | 12 | 17.2K | 173 s | $0.447 |
| Opus 5.5 high r1 | x x x x x . x x x (8) | 12 | 21.1K | 211 s | $0.524 |

Every finding was caught by at least one Haiku run. M16 (the script skips control-character cleaning) and M21 (the
@-import) were each caught by only one Haiku run. **M31** (a script with CR line endings is flagged from the start) is the
hard one for the others: no Sonnet run found it, and Opus 5.6 did in 3 of 6.

**Merges:**

| Target | Merger | Input | Output | Time | Cost | Items | Found |
| ------ | ------ | ----- | ------ | ---- | ---- | ----- | ----- |
| A (4 reviews) | Haiku high | 12.9K | 7.4K | 33 s | $0.005 | 17 | 5/5 |
| A | Opus 5.6 medium | 13.0K | 5.3K | 48 s | $0.157 | 16 | 5/5 |
| A | Opus 5.5 medium | 12.9K | 4.3K | 39 s | $0.137 | 14 | 5/5 |
| B (6 reviews, 64 raw items) | Haiku high | 34.7K | 9.3K | 42 s | $0.008 | 21 | 9/9 |
| B | Opus 5.6 medium | 34.8K | 7.3K | 65 s | $0.285 | 21 | 9/9 |
| B | Opus 5.5 medium | 34.7K | 4.7K | 43 s | $0.234 | 21 | 9/9 |

The Haiku merge of B orders items by `runs`. The key findings sit at items 1, 2, 3, 5, 8, 13, 14, 16 and 17: the
ones few runs caught (M16, M21, M31, M32) land in the lower half, beside the singletons (`runs` 1), which include
the three bugs confirmed below. So `runs` ranks by agreement, not by importance; don't stop at the top of the list.

**Against all 33 of trial 05's findings in these files:**

| List | Items | Key (9) | Other known (24) | Distinct known | Unknown |
| ---- | ----- | ------- | ---------------- | -------------- | ------- |
| Opus 5.6 high, 3 runs | 12 each | 9, 8, 8 | 1, 2, 3 | 10, 10, 11 | 2, 2, 1 |
| Sonnet 5.6 high, 3 runs | 12 each | 7, 7, 6 | 2, 3, 2 | 9, 10, 8 | 3, 2, 4 |
| Sonnet 5.6 low, 3 runs | 12, 12, 11 | 6, 6, 6 | 3, 3, 3 | 9, 9, 9 | 3, 3, 2 |
| Opus 5.5 high, 2 runs | 12 each | 7, 8 | 4, 3 | 11, 11 | 1, 1 |
| Haiku ×6 + Haiku merge | 21 | 9 | 3 | 12 | 9 |
| Haiku ×6 + Opus 5.6 merge | 21 | 9 | 3 | 12 | 9 |
| Haiku ×6 + Opus 5.5 merge | 21 | 9 | 3 | 12 | 9 |

The 9 unknown items were the same in the first round's two merges:
- **Tested at `ac85599`, all real:** `_rank` + `Infinity`, the backtracking regex, and the lone surrogate.
- **Not tested:**
  - a retire silently deletes the note's script;
  - candidates past `MAX_CANDIDATES` are cut without a word;
  - `read_dir` follows symlinks out of the memory;
  - a kept script isn't checked against the order patterns;
  - `apply_changes` removes the human's own index lines;
  - `ground` counts sessions outside the selection.

## Findings

1. **For breadth, run Haiku 5.5 high several times and merge with Haiku.** On a 1,200-line review, 6 runs + a
   Haiku merge found all 9 verified findings for $0.15, where one Opus 5.6 run found 8 or 9 for $0.30.
   - On trial 09's smaller review, 4 runs + merge matched Sonnet 5.6 low's 5/5 for $0.04 against $0.06.
2. **For one run and a short list, use Opus 5.6 at medium effort.** It misses at most one of the nine, gives 12 items to
   read instead of 21, and takes a minute and a half. If a person has to check every item, that can be cheaper than the
   longer list. High effort added nothing.
3. **Sonnet 5.6 is for small reviews.** It was perfect on 300 lines and stopped at 0.70–0.74 on 1,200, with the same
   blind spots each time.
4. **The merge step needs no strong model.** Haiku and both Opus versions made the same number of items from the same 64
   reports and kept every finding. Opus 5.6 costs 35× more there and adds nothing.
5. **A merged list is longer, and its extra items are worth reading.** The 21 items against Opus's 12 are not
   padding: 3 of the 9 items no earlier review knew are bugs I reproduced. The cost moves downstream, to verifying
   more items. Don't cut the list by `runs`: the findings few runs caught, and the new bugs, sit in its lower half.
6. **Give Haiku high a 64K output cap on big inputs.** It wrote about 3.3× the output of Opus 5.6 high, and that's still 15×
   cheaper.

**Limits.** Two review targets from one codebase and one earlier review. Recall is graded only against findings
trial 05 reproduced, so an item outside the key may be real too. Three runs per 5.6 config on B. The judge had no code, but
it agreed with trial 09's code-reading judge on 7 of 7. I tested 3 of the 9 unknown merged items, not all.

## Spend

| Item | Cost |
| ---- | ---- |
| First round: 6 Haiku and 2 Opus 5.5 reviews, 4 merges, judging (Billing: the same) | $2.04 |
| Second round: 12 reviews of B | $2.944 |
| Second round: 2 Opus 5.6 merges | $0.442 |
| Second round: judge, 20 grades + the match against the 33 findings | $0.764 |
| **Second round** | **$4.15** |

## Next

- The 3 confirmed new bugs go to the project's own fix plan.
- Next: [trial 14](../14-haiku-scale/), Haiku at scale.
