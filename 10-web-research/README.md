<!-- date: 2026-12-05 -->
# Trial 10: web search and web fetch

**Question.** What does a job that uses the web cost on the credit: a quick fact lookup, and a research report
with sources? Where does the money go (the search fee or tokens)? Which model is worth it? And does dynamic
filtering, on by default in the newest tool versions, save anything?

**Short answer.** It's cheap, and the cheap model did the research best.
- **Fact lookup** (4 questions with known answers, 4 searches): every model answered 4 of 4. The cost was
  **$0.046 on Haiku 5.5**, $0.09 on Sonnet 5.5 and $0.16 on Opus 5.5. On Haiku, the search fee ($10 per 1,000) is
  88% of the bill.
- **Research survey:** open-source tools for Claude Code transcripts, checked against GitHub's API.
  - **Haiku 5.5 high found 19 real tools for $0.073.** Opus 5.5 medium found 15 for $0.75, and Sonnet 5.5 high 11
    for $0.32.
  - All 5 runs together found **41 distinct real, on-topic repos**. No run found more than 46% of them, so a second
    cheap run adds more than a pricier model does.
  - Nothing was invented. The one GitHub repo that doesn't exist was named by 4 of the 5 runs, which found it through
    search, so it was stale in the search index. Every license the API could check was right.
- **Dynamic filtering removes the citations.** When the model searches from code (the default for the
  `_20260318` tools), it reads the code's output, and the answer comes back with **0 API citations**. Its links
  appear only as URLs in the text. With `allowed_callers: ["direct"]`, the same Opus job returned 39 citations, for
  13% more ($0.84 against $0.75), and finished in half the time.
- **Caching is the big lever.** In the server-side loop each step rereads the conversation; with top-level
  `cache_control`, 93% of Opus's 653K input tokens were cache reads. Without caching the same tokens would have
  cost about $2.92 instead of $0.65.
- **Spend:** $2.40 for 8 runs. Billing went from $52.70 to $50.29, the same.

## Setup

- [`research.py`](research.py), run by [`run.sh`](run.sh) under `env -i` with `ANTHROPIC_PROFILE=maxcredits` on the
  one command.
  - Messages API, streaming, with `web_search_20260318` and `web_fetch_20260318`. Fetch has citations on and
    `max_content_tokens` 15000.
  - Top-level `cache_control: {type: ephemeral}` (automatic caching) on every run but one.
  - `pause_turn` is handled, passing the container ID on, though no run paused.
  - The run's cost is tokens plus $0.01 per search. Code execution is free with the web tools, and web fetch has no
    fee of its own.
- **Configs:**

  | Config | Model | Effort | Dynamic filtering | Caching |
  | ------ | ----- | ------ | ----------------- | ------- |
  | haiku-low | Haiku 5.5 | low | on | on |
  | haiku-high | Haiku 5.5 | high | on | on |
  | haiku-high-nocache | Haiku 5.5 | high | on | **off** |
  | sonnet-high | Sonnet 5.5 | high | on | on |
  | opus-medium | Opus 5.5 | medium | on | on |
  | opus-medium-direct | Opus 5.5 | medium | **off** (`allowed_callers: ["direct"]`) | on |

  Per trial 09, research goes to Sonnet high or Opus medium and mechanical work to Haiku. Haiku ran here too, as
  the cheap baseline.
- **facts:**
  - 4 questions, with search allowed up to 5 times and fetch up to 3.
  - Ground truth for three of them comes from Anthropic's own web search and web fetch pages, read in this trial:
    $10 per 1,000 searches, no fetch fee, `cited_text` up to 150 characters.
  - The fourth is the latest Python release on python.org (3.15.2, of Oct 25, 2026), which I read myself.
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
./run.sh run facts haiku-low;  ./run.sh run facts sonnet-high;  ./run.sh run facts opus-medium
./run.sh run survey haiku-high
for c in opus-medium opus-medium-direct sonnet-high haiku-high-nocache; do ./run.sh run survey $c & done; wait
python3 check.py > raw/check.md      # gh api, read-only
./run.sh summary
```

## Results

**Fact lookup:**

| Config | Right | Searches | Fetches | Cache write / read | Output | Time | Tokens | Searches | **Total** |
| ------ | ----- | -------- | ------- | ------------------ | ------ | ---- | ------ | -------- | --------- |
| Haiku 5.5 low | 4/4 | 4 | 0 | 39.5K / 8.0K | 1,051 | 7 s | $0.0055 | $0.04 | **$0.046** |
| Sonnet 5.5 high | 4/4 | 4 | 0 | 13.1K / 38.7K | 1,365 | 17 s | $0.050 | $0.04 | **$0.090** |
| Opus 5.5 medium | 4/4 | 4 | 1 | 17.6K / 42.8K | 1,384 | 20 s | $0.124 | $0.04 | **$0.164** |

Haiku searched directly. Sonnet and Opus ran all their searches from code (dynamic filtering).

**Research survey:**

| Config | Searches / fetches | Input read (cache share) | Output | Time | Cost | Search share | Real tools | of the 41 | Citations | Calls from code |
| ------ | ------------------ | ------------------------ | ------ | ---- | ---- | ------------ | ---------- | --------- | --------- | --------------- |
| **Haiku high** | 5 / 6 | 415K (87% read) | 25.5K | 116 s | **$0.073** | 68% | **19** | **46%** | 39 | 6 of 11 |
| Haiku high, no cache | 8 / 10 | 337K (uncached) | 17.7K | 107 s | $0.123 | 65% | 10 | 24% | 0 | 18 of 20 |
| Sonnet high | 10 / 10 | 344K (90% read) | 9.7K | 95 s | $0.315 | 32% | 11 | 27% | 0 | 20 of 20 |
| Opus medium | 10 / 5 | 653K (93% read) | 15.3K | 152 s | $0.746 | 13% | 15 | 37% | 0 | 15 of 15 |
| Opus medium, direct | 10 / 4 | 366K (71% read) | 7.8K | 74 s | $0.845 | 12% | 13 | 32% | **39** | 0 of 14 |

- **Checked against GitHub.** Every listed GitHub repo existed except `delexw/claude-code-trace`, which 4 runs
  listed. Every checkable license was right: Haiku high 3/3, Haiku no-cache 7/7, Sonnet 5/5, Opus 5/5, Opus
  direct 7/7.
- **Dates were mostly "unknown".** Opus direct gave 7 and had 6 within a week. The others gave 0–4.
- **The merged list** of all 41 repos, with GitHub's license, last push and description, is in
  [`tools-found.md`](tools-found.md).
- **Closest to the example project's own archive command** are `kxzongoing/lastword` ("a permanent, browsable archive … before they're
  deleted"), `nickbenes/claude-archive`, `dogukannparlak/claude-session-archive` and
  `skydiver/claude-code-archiver`. Only one run found each of them.
- **The gap.** Haiku high's comparison names one that the example project could take on: no shared, versioned parser for the
  JSONL format, which changes between Claude Code releases.

## Findings

1. **Web lookups are cheap, and on small models the search fee dominates.** A 4-search fact check costs about
   5¢ on Haiku, 88% of it the search fee. On Opus the fee is only 12–24%, and tokens make up the rest.
2. **Use Haiku 5.5 high for research that lists or collects things.** It found the most real tools (19) for the
   least money ($0.073, a tenth of Opus), and invented none. Opus's write-up was tidier, with more dates. That's not
   worth 10× for a list like this.
3. **Breadth comes from more runs, not a bigger model.** Each run found a different quarter to half of the 41
   tools. The two Haiku runs together found 24 real tools for $0.20. The two Opus runs together found 22 for $1.59,
   and the best single Opus run found 15. That's the same idea as [trial 13](../13-haiku-merge/) (several Haiku reviews merged) and could be
   folded into it.
4. **Dynamic filtering is a trade-off, not a free saving.**
   - With it, Opus read *more* tokens (653K against 366K) and took twice as long. Because more of those tokens were
     cache reads, it was still 12% cheaper.
   - It returned **no citations**, because the model read code output, not search result blocks.
   - When you need `cited_text` citations (a report a reader must be able to check), set
     `allowed_callers: ["direct"]`. When you only need the answer, leave filtering on.
   - Haiku mixed the two paths by itself and got citations from its direct calls.
5. **Turn on caching for any tool loop.** Each step of the server-side loop rereads the conversation.
   - With top-level `cache_control`, 87–93% of input was cache reads (5–10% of the input price).
   - On Opus that turned a ~$2.92 bill into $0.65 of tokens. That's estimated from the run's own token counts;
     there was no Opus run without caching.
   - The Haiku run without caching cost 1.7× the cached one, but it also did more searches, so that's not a clean
     comparison.
6. **The tools behaved as documented.** Everything came back 200, with no `pause_turn`, no refusals and no search
   errors. Web fetch's URL rule (only URLs already in the conversation) never got in the way, because every fetch
   followed a search.

**Limits.** One run per config, so the counts per run are noisy, and the merged 41 aren't the full population. The
survey question suits search breadth. A question that needs judgment (synthesising conflicting sources) might rank
the models differently.

## Spend

| Item | Cost |
| ---- | ---- |
| facts × 3 | $0.300 |
| survey × 5 | $2.102 |
| **Trial total** (55 searches: 12 in facts, 43 in the surveys; $0.55 of the total) | **$2.40** |

- Billing: $52.70 → **$50.29** (the header rounds to $50.30), a drop of $2.41
  ([screenshot](screenshots/01-billing-after-web.jpg)).
- Spent so far in the research: **$49.71** of $100.

## Next

- [Trial 11](../11-code-exec-skills/): code execution, the Files API and Skills. Code execution is free with the web tools, as this trial
  showed. On its own it bills container time after the free hours.
- Merge several Haiku 5.5 high runs, both for reviews (from trial 09) and for research (from finding 3): that's
  [trial 13](../13-haiku-merge/).
