<!-- date: 2026-12-05 -->
# Trial 13: several Haiku 5.5 reviews merged, against one Opus 5.5 review

**Question.** Trial 09 found that only Opus 5.5 high finds everything in a real code review ($0.20 a run), while
one Haiku 5.5 high run misses some. Do several Haiku runs, merged, find as much for less? And does the same hold
for web research?

**Short answer.** Yes, on both reviews. Six Haiku 5.5 high reviews merged by Haiku found **every** verified finding
for **$0.15**. Opus 5.5 high found 7–8 of 9 for **$0.45–0.52 a run**. The catch is a longer list (21 items against
12) and a run that needs a 64K output cap. Of the merged list's 9 items that no earlier review knew, I tested 3 and
all 3 are real bugs. Trial 10's research data points the same way: separate cheap runs find different things.

| Review B: `check.py` + `memory.py`, 1,203 lines, 9 verified findings | Found | Items | Cost |
| ---------------------------------------------------------------------- | ----- | ----- | ---- |
| Haiku 5.5 high, one run (mean of 6) | 5.5 of 9 (0.61) | 9–12 | $0.024 |
| Opus 5.5 high, one run (2 runs) | 7 and 8 of 9 (0.83) | 12 | $0.49 |
| Union of 3 Haiku runs (mean over all 20 triples) | 0.84 | — | $0.07 |
| **6 Haiku runs + a Haiku 5.5 high merge** | **9 of 9** | 21 | **$0.15** |
| 6 Haiku runs + an Opus 5.5 medium merge | 9 of 9 | 21 | $0.38 |

| Review A: trial 09's `archive.py`, 5 verified findings (runs reused) | Found | Items | Cost |
| --------------------------------------------------------------------- | ----- | ----- | ---- |
| Haiku 5.5 high, one run (mean of 4) | 0.80 | 8–10 | $0.008 |
| Opus 5.5 high, one run (3 runs) | 1.00 every run | 9–10 | $0.20 |
| **4 Haiku runs + a Haiku merge** | **5 of 5** | 17 | **$0.039** |
| 4 Haiku runs + an Opus medium merge | 5 of 5 | 14 | $0.17 |

- **Recall climbs steadily with the number of runs, because each Haiku run misses different findings.** On B the
  mean over subsets goes 0.61 → 0.76 → 0.84 → 0.91 → 0.96 → 1.00 for 1 to 6 runs. Three runs match one Opus
  run at 15% of its price; six beat it at 30%.
- **A Haiku merge is enough.** Haiku high and Opus medium produced the same 21 items from B's 64 raw reports, and
  both kept all 9 findings. The Haiku merge cost $0.008, Opus's $0.23.
- **The longer list isn't mostly noise.** I matched every item against all 33 findings that trial 05's $35 review
  had in these two files. Opus's runs: 11 known of 12 items, 1 unknown. The merges: 12 known (9 key + 3 others) of
  21, 9 unknown. I tested 3 of the 9 unknown at the reviewed commit, and **all 3 are real bugs trial 05 missed**:
  - `_rank` crashes on a JSON `Infinity`, an `OverflowError` the `except` doesn't catch;
  - `_without_script_sentence`'s regex backtracks exponentially (26 blank lines take 2.2 s, doubling with each
    one);
  - a lone surrogate in a kept script crashes the check with `UnicodeEncodeError`.
- **Haiku high needs room.** On the 26K-token review it thought for 34–49K output tokens; trial 09's 32K cap cut
  the first run off mid-JSON ($0.02 wasted, kept in `raw/capped/`). Use `max_tokens` 64K. Opus high used 17–21K.
- **Research: the same pattern, from trial 10's data (no new runs).** Two Haiku 5.5 high surveys found 24 real
  tools for $0.20, and two Opus 5.5 medium surveys 22 for $1.59. Haiku's and Opus's tool sets overlap on only 10
  of 36. Each extra run finds new tools, so for breadth, more cheap runs beat fewer strong ones.

## Setup

- [`merge.py`](merge.py), run by [`run.sh`](run.sh) under `env -i` with `ANTHROPIC_PROFILE=maxcredits` on the one
  command. Every call goes through trial 09's `ladder.call` for identical requests: streaming, adaptive thinking,
  `output_config.effort`, a JSON schema, and the system prompt "You are a careful senior engineer. Be exact."
  `max_tokens` is 64K here.
- **Review A** is trial 09's `review-real`: `archive.py` + `text.py` from trial 05's
  [example project](../05-code-review/README.md#the-example-project) (dream-cli) at `ac85599` (6.5K tokens), with
  key findings M6, M9, M27, M28 and M48. Its 4 Haiku high and 3 Opus high runs are copied from trial 09, with no
  new calls.
- **Review B** is new: `dream/check.py` + `dream/memory.py` at `ac85599` (`data/`, 25.7K tokens with the prompt).
  - A context paragraph, written in the style of trial 09's, describes what dream does, that these checks are a
    security boundary, and that MEMORY.md is @-imported. It doesn't hint at any finding beyond what review A's
    paragraph did.
  - The key is the 9 findings trial 05 placed first in `check.py` and its verifiers reproduced: M2, M14, M15, M16,
    M17, M21, M29, M31, M32. Each is in `KEY_B`, one or two sentences.
  - The reviewer may report at most 12 items, each with file, function, line and problem.
- **Merge:** one call with all of a target's Haiku reviews, then the same code. It asks for one item per distinct
  cause, drops what isn't real after reading the code, keeps single-run finds, has no limit on the count, and gives
  each item `runs` (how many reviews had it). Mergers: Haiku 5.5 high and Opus 5.5 medium.
- **Judge:** Opus 5.5 medium, given the key and the review but **not the code**, so a grade costs 1.5–3¢ instead
  of trial 09's 5¢.
  - It marks each key finding found or not: right place and same problem.
  - It also counts the review's items, and how many of them match the key.
  - It re-graded review A's 7 old runs and agreed with trial 09's judge, which had the code, on all 7.
- **Precision check** (`extjudge`): the same judge maps every item of B's two Opus runs and two merges onto trial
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
./run.sh judge && ./run.sh extjudge && ./run.sh report > raw/report.txt
```

## Results

**Review B, single runs** (all `end_turn`; the six Haiku runs ran in parallel):

| Run | Found (M2 M14 M15 M16 M17 M21 M29 M31 M32) | Items | Output tokens | Time | Cost |
| --- | ------------------------------------------ | ----- | ------------- | ---- | ---- |
| Haiku high r0 | x x x x x . x x . (7) | 12 | 41.7K | 191 s | $0.023 |
| Haiku high r1 | x x x . x x x . . (6) | 12 | 42.4K | 198 s | $0.024 |
| Haiku high r2 | . x x . x . x . x (5) | 10 | 44.7K | 207 s | $0.025 |
| Haiku high r3 | x . x . x . x . x (5) | 11 | 49.4K | 222 s | $0.027 |
| Haiku high r4 | x x x . x . x . . (5) | 10 | 45.0K | 209 s | $0.025 |
| Haiku high r5 | . x x . x . x x . (5) | 9 | 33.9K | 157 s | $0.020 |
| Opus high r0 | x x x . x x x . x (7) | 12 | 17.2K | 173 s | $0.447 |
| Opus high r1 | x x x x x . x x x (8) | 12 | 21.1K | 211 s | $0.524 |

Every finding was caught by at least one Haiku run. M16 (the script skips control-character cleaning) and M21 (the
@-import) were each caught by only one Haiku run, and each was missed by one Opus run.

**Merges:**

| Target | Merger | Input | Output | Time | Cost | Items | Found |
| ------ | ------ | ----- | ------ | ---- | ---- | ----- | ----- |
| A (4 reviews) | Haiku high | 12.9K | 7.4K | 33 s | $0.005 | 17 | 5/5 |
| A | Opus medium | 12.9K | 4.3K | 39 s | $0.137 | 14 | 5/5 |
| B (6 reviews, 64 raw items) | Haiku high | 34.7K | 9.3K | 42 s | $0.008 | 21 | 9/9 |
| B | Opus medium | 34.7K | 4.7K | 43 s | $0.234 | 21 | 9/9 |

The Haiku merge of B orders items by `runs`. The key findings sit at items 1, 2, 3, 5, 8, 13, 14, 16 and 17: the
ones few runs caught (M16, M21, M31, M32) land in the lower half, beside the singletons (`runs` 1), which include
the three bugs confirmed below. So `runs` ranks by agreement, not by importance; don't stop at the top of the list.

**Against all 33 of trial 05's findings in these files:**

| List | Items | Key (9) | Other known (24) | Distinct known | Unknown |
| ---- | ----- | ------- | ---------------- | -------------- | ------- |
| Opus high r0 | 12 | 7 | 4 | 11 | 1 |
| Opus high r1 | 12 | 8 | 3 | 11 | 1 |
| Haiku ×6 + Haiku merge | 21 | 9 | 3 | 12 | 9 |
| Haiku ×6 + Opus merge | 21 | 9 | 3 | 12 | 9 |

The merges' 9 unknown items were the same in both merges:
- **Tested at `ac85599`, all real:** `_rank` + `Infinity`, the backtracking regex, and the lone surrogate.
- **Not tested:**
  - a retire silently deletes the note's script;
  - candidates past `MAX_CANDIDATES` are cut without a word;
  - `read_dir` follows symlinks out of the memory;
  - a kept script isn't checked against the order patterns;
  - `apply_changes` removes the human's own index lines;
  - `ground` counts sessions outside the selection.

**Research** (trial 10's data, checked against GitHub there):

| Runs | Real tools | Cost |
| ---- | ---------- | ---- |
| Haiku 5.5 high + Haiku 5.5 high, no cache | 19 + 10 → **24** | $0.196 |
| Opus 5.5 medium + Opus 5.5 medium, direct search | 15 + 13 → **22** | $1.591 |
| All four | 36 (only 10 found by both models) | $1.79 |

## Findings

1. **For a review, run Haiku 5.5 high several times and merge with Haiku.** On a 1,200-line review, 6 runs + a
   Haiku merge found all 9 verified findings for $0.15, where one Opus 5.5 high run found 7–8 for $0.45–0.52.
   - On trial 09's smaller review, 4 runs + merge matched Opus's 5/5 for $0.04 against $0.20.
   - Three runs already match one Opus run on recall.
2. **The merge step needs no strong model.** Haiku and Opus merged the same 64 reports into the same 21 items.
   Opus costs 30× more there and adds nothing.
3. **A merged list is longer, and its extra items are worth reading.** The 21 items against Opus's 12 are not
   padding: 3 of the 9 items no earlier review knew are bugs I reproduced. The cost moves downstream, to verifying
   more items. Don't cut the list by `runs`: the findings few runs caught, and the new bugs, sit in its lower half.
4. **Give Haiku high a 64K output cap on big inputs.** It thinks 2× longer than Opus high, and that's still 20× cheaper.
5. **This changes the review cost of the code fix plan, not its fix cost.** The deferred fixes ($33–60) were
   planned on Opus 5.5 high for judgment. Re-reviewing each fix with 4–6 Haiku runs + a merge would cost cents.
   Writing the fixes is untested on Haiku for this code; trial 09 says Haiku handles well-specified fixes.
6. **For research breadth, more runs beat a bigger model** (trial 10's data). The overlap between runs is small,
   so the union grows with each run.

**Limits.** Two review targets from one codebase and one earlier review. Recall is graded only against findings
trial 05 reproduced, so an Opus item outside the key may be real too; Opus had only 1 unknown per run. Opus high ran
twice on B. The judge had no code, but it agreed with trial 09's code-reading judge on 7 of 7. I tested 3 of the 9
unknown merged items, not all.

## Spend

| Item | Cost |
| ---- | ---- |
| Review B: 6 Haiku high runs | $0.145 |
| Review B: 2 Opus high runs | $0.971 |
| Capped first Haiku run (32K, unusable) | $0.019 |
| 4 merges (A, B × Haiku, Opus) | $0.384 |
| Judge: 19 grades (7 A runs, 8 B runs, 4 merges) | $0.357 |
| Precision check: 4 calls | $0.166 |
| **By the runs' own token counts** | **$2.04** |
| **Billing:** $46.22 → $44.18 ([screenshot](screenshots/01-billing-after-merge.jpg); header badge $44.19) | **$2.04** |

- **Slightly over the $1–2 estimate.** The overrun is the precision check (17¢), which I added mid-trial after the
  merges came back longer. Grading (52¢) was half of everything except the Opus runs; a real job wouldn't pay it.
- Spent so far in the research: **$55.82**, with **$44.18** left.

## Next

- Optional, about $0.05: test the 6 untested unknown items, for example by asking a Haiku merge to write a
  reproduction for each. Or leave them to the project's fix plan.
- The 3 confirmed new bugs go to the project's own fix plan.
- Next: [trial 14](../14-haiku-scale/), Haiku at scale.
