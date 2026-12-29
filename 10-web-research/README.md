<!-- date: 2026-12-05 -->
<!-- updated: 2026-12-29 -->
# Trial 10: web search and web fetch

First run 2026-12-05 on the 5.5 models. Repeated 2026-12-29 on Opus 5.6 and Sonnet 5.6, with Haiku 5.5 and Opus 5.5 run again
the same day, because the web had moved on by three weeks.

**Question.** What does a job that uses the web cost on the credit: a quick fact lookup, and a research report
with sources? Where does the money go (the search fee or tokens)? Which model is worth it? And does dynamic
filtering, on by default in the newest tool versions, save anything?

**Short answer.** It's cheap. For a list, Opus 5.6 finds the most in one run, and three Haiku runs find as much for less.
- **Fact lookup** (4 questions with known answers, 4–5 searches): every model answered 4 of 4. The cost was
  **$0.054 on Haiku 5.5**, $0.10 on Sonnet 5.6 and $0.21 on Opus 5.6. On Haiku, the search fee ($10 per 1,000) is
  93% of the bill.
- **Research survey:** open-source tools for Claude Code transcripts, checked against GitHub's API.

  | Model | Real tools per run | Cost per run | All its runs together |
  | ----- | ------------------ | ------------ | --------------------- |
  | **Opus 5.6 medium** | **29, 21** | $0.69 | 42 for $1.39 |
  | Opus 5.5 medium | 13, 13 | $0.48 | 17 for $0.96 |
  | Sonnet 5.6 high | 13, 14 | $0.35 | 20 for $0.70 |
  | **Haiku 5.5 high** | 14, 12, 11 | **$0.095** | **28 for $0.29** |

- **Opus 5.6 is much better at this than Opus 5.5:** about twice the tools, for 1.45× the cost. In the first round no model
  beat Haiku here.
- **No run finds more than about a third of what's there.** The 10 runs found 84 different real repositories, and only 23 of
  the first round's 41 are among them. More runs still add more than a pricier model does.
- **Links need checking.** 9 of 10 runs listed one repository that doesn't exist. None was invented: eight came from a stale
  search result, and one was a real name misspelled (`crubl` for `cruhl`).
- **Dynamic filtering removes the citations.** When the model searches from code (the default for the
  `_20260318` tools), it reads the code's output, and the answer comes back with **0 API citations**. Its links
  appear only as URLs in the text. With `allowed_callers: ["direct"]`, the same Opus 5.6 job returned 50 citations, in half
  the time, for $1.02, about 50% more.
- **Caching is the big lever.** In the server-side loop each step rereads the conversation; with top-level
  `cache_control`, 81–92% of the input was cache reads. Without caching the first Opus 5.6 run's tokens would have cost $1.67
  instead of $0.67.

## Setup

- [`research.py`](research.py), run by [`run.sh`](run.sh) under `env -i` with `ANTHROPIC_PROFILE=maxcredits` on the
  one command.
  - Messages API, streaming, with `web_search_20260318` and `web_fetch_20260318`. Fetch has citations on and
    `max_content_tokens` 15000.
  - Top-level `cache_control: {type: ephemeral}` (automatic caching) on every run but one, in the first round.
  - `pause_turn` is handled, passing the container ID on, though no run paused.
  - The run's cost is tokens plus $0.01 per search. Code execution is free with the web tools, and web fetch has no
    fee of its own.
- **Configs:**

  | Config | Model | Effort | Dynamic filtering | Caching |
  | ------ | ----- | ------ | ----------------- | ------- |
  | haiku-low | Haiku 5.5 | low | on | on |
  | haiku-high | Haiku 5.5 | high | on | on |
  | haiku-high-nocache | Haiku 5.5 | high | on | **off** |
  | sonnet-high | Sonnet 5.6 (first round 5.5) | high | on | on |
  | opus-medium | Opus 5.6 (first round 5.5) | medium | on | on |
  | opus-medium-direct | Opus 5.6 (first round 5.5) | medium | **off** (`allowed_callers: ["direct"]`) | on |
  | opus55-medium | Opus 5.5, the second round's control | medium | on | on |

  Per trial 09, research goes to Sonnet high or Opus medium and mechanical work to Haiku. Haiku ran here too, as
  the cheap baseline.
- **facts:**
  - 4 questions, with search allowed up to 5 times and fetch up to 3.
  - Ground truth for three of them comes from Anthropic's own web search and web fetch pages, read in this trial:
    $10 per 1,000 searches, no fetch fee, `cited_text` up to 150 characters.
  - The fourth is the latest Python release on python.org, read there each time: 3.15.2 in the first round, 3.15.3 (of Dec 8,
    2026) in the second.
- **survey:**
  - Find the open-source tools that archive, search, browse or analyse Claude Code transcripts, aiming for 8 or
    more. For each, give the repo, a sentence on what it does, language, license and last activity, with a cited
    source. End with a 150-word comparison and a JSON list.
  - Search and fetch were each allowed up to 10 times.
  - The topic comes from trial 05's [example project](../05-code-review/README.md#the-example-project),
    which works on such transcripts. The prompt doesn't name it.
- **Grading** ([`check.py`](check.py)), with `gh api` reading each listed repo:
  - Does it exist?
  - License: the SPDX ID GitHub detects. A repo with no LICENSE file counts as not checkable, because two "wrong"
    MIT claims turned out to be right: the READMEs say MIT.
  - Date: within 7 days of the last push or the latest release.
  - Plus API citations, and code-execution calls in the turn.

## Commands

```bash
# second round
for c in haiku-low sonnet-high opus-medium; do ./run.sh run facts $c; done
for c in haiku-high haiku-high-2 haiku-high-3 sonnet-high sonnet-high-2 opus-medium opus-medium-2 \
         opus-medium-direct opus55-medium opus55-medium-2; do ./run.sh run survey $c; done
python3 check.py > raw-5.6/check.md      # gh api, read-only
./run.sh summary
```

## Results

**Fact lookup, 2026-12-29:**

| Config | Right | Searches | Fetches | Cache write / read | Output | Time | Tokens | Searches | **Total** |
| ------ | ----- | -------- | ------- | ------------------ | ------ | ---- | ------ | -------- | --------- |
| Haiku 5.5 low | 4/4 | 5 | 2 | 12.1K / 89.8K | 2,539 | 23 s | $0.0037 | $0.05 | **$0.054** |
| Sonnet 5.6 high | 4/4 | 4 | 2 | 15.3K / 30.7K | 1,670 | 18 s | $0.058 | $0.04 | **$0.098** |
| Opus 5.6 medium | 4/4 | 5 | 3 | 16.2K / 72.4K | 3,462 | 41 s | $0.165 | $0.05 | **$0.215** |

The first round's costs were $0.046, $0.090 (Sonnet 5.5) and $0.164 (Opus 5.5), also 4/4 each.

**Research survey, 2026-12-29:**

| Config | Searches / fetches | Input read (cache share) | Output | Time | Cost | Search share | Real tools | of the 84 | Citations |
| ------ | ------------------ | ------------------------ | ------ | ---- | ---- | ------------ | ---------- | --------- | --------- |
| Haiku 5.5 high | 5 / 10 | 324K (83%) | 22.8K | 103 s | $0.071 | 70% | 14 | 17% | 29 |
| Haiku 5.5 high, run 2 | 8 / 9 | 461K (88%) | 19.1K | 196 s | $0.100 | 80% | 12 | 14% | 0 |
| Haiku 5.5 high, run 3 | 10 / 1 | 300K (86%) | 12.3K | 126 s | $0.114 | 88% | 11 | 13% | 0 |
| Sonnet 5.6 high | 10 / 10 | 329K (90%) | 11.0K | 113 s | $0.319 | 31% | 13 | 15% | 0 |
| Sonnet 5.6 high, run 2 | 10 / 10 | 452K (90%) | 12.8K | 108 s | $0.383 | 26% | 14 | 17% | 0 |
| **Opus 5.6 medium** | 10 / 10 | 350K (81%) | 13.8K | 182 s | $0.767 | 13% | **29** | **35%** | 0 |
| **Opus 5.6 medium, run 2** | 10 / 10 | 314K (84%) | 10.9K | 120 s | $0.621 | 16% | **21** | **25%** | 0 |
| Opus 5.6 medium, direct | 10 / 17 (5 fetched) | 320K (56%) | 8.7K | 68 s | $1.019 | 10% | 17 | 20% | **50** |
| Opus 5.5 medium | 10 / 7 | 382K (91%) | 10.5K | 116 s | $0.543 | 18% | 13 | 15% | 0 |
| Opus 5.5 medium, run 2 | 10 / 0 | 236K (92%) | 8.8K | 92 s | $0.414 | 24% | 13 | 15% | 0 |

- **Checked against GitHub.** All 45 license claims that could be checked were right. Dates were mostly "unknown", as before.
- **How Opus 5.6 finds more:** with the same 10 searches, it lists more of what they return. Its answers have 22–30 entries,
  the other models' 12–15. The prompt asks for "as many distinct tools as you can; aim for 8 or more".
- **The direct run asked for 17 fetches and got 5 pages:** 5 were answered `too_many_requests` and 7 went over the limit of 10. It
  wrote the report anyway.
- **All 84 repositories**, with GitHub's license, last push and description, are in
  [`tools-found-5.6.md`](tools-found-5.6.md); the first round's 41 are in [`tools-found.md`](tools-found.md).

**The first round's survey, 2026-12-05** (one run each; of the 41 repositories found that day):

| Config | Searches / fetches | Input read (cache share) | Output | Time | Cost | Search share | Real tools | of the 41 | Citations | Calls from code |
| ------ | ------------------ | ------------------------ | ------ | ---- | ---- | ------------ | ---------- | --------- | --------- | --------------- |
| **Haiku high** | 5 / 6 | 415K (87% read) | 25.5K | 116 s | **$0.073** | 68% | **19** | **46%** | 39 | 6 of 11 |
| Haiku high, no cache | 8 / 10 | 337K (uncached) | 17.7K | 107 s | $0.123 | 65% | 10 | 24% | 0 | 18 of 20 |
| Sonnet 5.5 high | 10 / 10 | 344K (90% read) | 9.7K | 95 s | $0.315 | 32% | 11 | 27% | 0 | 20 of 20 |
| Opus 5.5 medium | 10 / 5 | 653K (93% read) | 15.3K | 152 s | $0.746 | 13% | 15 | 37% | 0 | 15 of 15 |
| Opus 5.5 medium, direct | 10 / 4 | 366K (71% read) | 7.8K | 74 s | $0.845 | 12% | 13 | 32% | **39** | 0 of 14 |

## Findings

1. **Web lookups are cheap, and on small models the search fee dominates.** A 4-search fact check costs about
   5¢ on Haiku, over 90% of it the search fee. On Opus the fee is 10–24%, and tokens make up the rest.
2. **For research that lists or collects things, run Haiku 5.5 high three times and merge.** Three runs found 28 real tools for
   $0.29. One Opus 5.6 run found 25 on average for $0.69.
3. **For one run and one finished report, use Opus 5.6 medium.** It found about twice what any other single run did, and its
   write-up is tidier. Two runs found 42.
4. **Sonnet 5.6 fits neither case here:** Haiku's yield at 3–4 times the price.
5. **Compare models on the same day.** The first round's Haiku run had found 19 tools and today's found 11–14, with the same
   model and prompt. Against the old number, Opus 5.6's gain would have looked smaller than it is.
6. **Dynamic filtering is a trade-off, not a free saving.** It returned **no citations**, because the model read code output,
   not search result blocks. When you need `cited_text` citations (a report a reader must be able to check), set
   `allowed_callers: ["direct"]`. When you only need the answer, leave filtering on: it was a third cheaper on Opus 5.6.
   Haiku mixes the two paths by itself and sometimes returns citations.
7. **Turn on caching for any tool loop.** With top-level `cache_control`, 81–92% of input was cache reads (5–10% of the input
   price), which cut the first Opus 5.6 run's tokens from $1.67 to $0.67.
8. **Check every link before you publish a list.** One missing repository in almost every run, from the same stale search
   entry, is easy to catch with one API call each.

**Limits.** Two or three runs per model on one question, and it suits search breadth. A question that needs judgment
(synthesising conflicting sources) might rank the models differently. Repositories were checked for existence, license and
description, not tried out.

## Spend

| Item | Cost |
| ---- | ---- |
| First round: facts × 3, survey × 5 (Billing: the same) | $2.40 |
| Second round: facts × 3 | $0.367 |
| Second round: survey × 10 | $4.351 |
| **Second round** (107 searches, $1.07 of it) | **$4.72** |

## Next

- [Trial 11](../11-code-exec-skills/): code execution, the Files API and Skills. Code execution is free with the web tools, as this trial
  showed. On its own it bills container time after the free hours.
- Merge several Haiku 5.5 high runs, both for reviews (from trial 09) and for research (from finding 3): that's
  [trial 13](../13-haiku-merge/).
