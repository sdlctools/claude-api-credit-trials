<!-- date: 2026-12-05 -->
<!-- updated: 2026-12-29 -->
# Trial 15: long conversations

First run 2026-12-05; the two Opus arms repeated 2026-12-29 on Opus 5.6. The Haiku 5.5 arms are the first run's: that
model hasn't changed.

**Question.** Most of the remaining credit will go to long multi-turn runs (code fixes like trial 06's). What does a turn
cost as a session grows, and what do prompt caching, message threads and compaction change?

**Short answer.** **Caching is what matters: it makes a long session 7–9× cheaper.** Without it every turn pays
again for the whole history at full input price, so cost grows with the square of the length. A 35-turn Opus 5.6
session that grew to 76K tokens cost **$0.62 cached**; the same tokens at the full input price would have been
**$5.47**. Opus 5.5 had cost the same to the cent: with short answers, what you pay for is the context. With the cache, a turn costs about what its new content costs to write (1.25× input) plus 5% of the
history, so the late turns cost ~$0.027 each on Opus, against ~$0.30 uncached.
**Message threads don't change price or speed** at this size: requests shrank from 152 KB to 4 KB, but time to
first byte was the same (1.29 s against 1.28 s). They don't help us.
**Compaction cuts the late turns by a third to a half and forgets details.** One on-demand compaction at 50K tokens
cost a little more than one turn ($0.033 on Opus 5.6) and saved about 11% over the 35 turns. Decisions noted in the conversation
survived the summary (4 of 4), but a fact from a raw excerpt 15 turns back didn't (0 of 2 arms). **Threshold
compaction lost the question it fired on**: the turn that crossed 50K came back with "Ready for the next
excerpt." instead of an answer.
**A pause longer than the cache's 5 minutes makes the next turn rewrite the context** (and ends a thread): on
Opus at turn 21 that is ~$0.23 instead of ~$0.02. A 1-hour cache costs 1.6× more per write on Opus and is worth
it once a session has one such pause. **The cache is shared by content across the whole org**: parallel sessions
with the same prefix read each other's entries.

| 35 turns, ~2.2K new tokens a turn, 76K at the end | Cost | Late turn (31–35) | Correct (35) | Recall (6) |
| ------------------------------------------------- | ---- | ----------------- | ------------ | ---------- |
| **Opus 5.6**, cached                               | **$0.622** | $0.025 | 35 | 6 |
| **Opus 5.6**, cached + on-demand compaction at 50K | ~$0.55 (measured $0.488, see the caveat) | $0.015 | 34 | 5 |
| **Opus 5.6**, uncached (same tokens at list price) | $5.47 (computed) | ~$0.29 | | |
| Opus 5.5, cached                                   | $0.622 | $0.025 | 35 | 6 |
| Opus 5.5, cached + on-demand compaction at 50K     | $0.542 | $0.015 | 34 | 5 |
| Haiku 5.5, uncached                                | $0.137 | $0.0072 | 35 | 6 |
| Haiku 5.5, cached                                  | **$0.021** | $0.0010 | 35 | 6 |
| Haiku 5.5, cached, message thread                  | $0.021 | $0.0010 | 35 | 6 |
| Haiku 5.5, cached + on-demand compaction at 50K    | $0.016 | $0.0005 | 34 | 5 |
| Haiku 5.5, cached + threshold compaction at 50K    | $0.018 | $0.0005 | 33 | 5 |

## Setup

- [`longconv.py`](longconv.py), run by [`run.sh`](run.sh) under `env -i` with `ANTHROPIC_PROFILE=maxcredits` on the
  one command. `anthropic` SDK 2.17.0 through `uv`. No Claude Code child, so no `CLAUDE_CONFIG_DIR`.
- **One scripted session, the same in every arm** (seeded). Each of 35 user turns pastes a 26-line log excerpt
  (~2.15K tokens, a stand-in for a tool result) and asks for one customer's order id in it. Six turns also note a
  decision ("D3: the retry limit for the shipping service is 84"). Turns 30–33 ask for four of the decisions
  without the excerpt; turns 34 and 35 ask for an order id from the excerpts of turns 3 and 20. Grading is an exact
  string match. Free `count_tokens`: 2.2K tokens at turn 1, 43K at turn 20, 76K at turn 35 (under Haiku's 100K
  price step, trial 11).
- Every request: effort `low`, `max_tokens` 4,000, streamed (to time the first event). Both models answered in
  3–8 output tokens and didn't think, so this measures the cost of the context, not of reasoning.
- **Arms**, run in parallel, one thread each:
  - `h-nocache`, `h-cache`: Haiku 5.5 without and with top-level `cache_control: {type: ephemeral}` (5 min).
  - `h-thread`: as `h-cache`, plus a message thread (beta `message-threads-2026-08-12`): the first request creates
    it, then each request sends only the new user message with `thread: {type: continue, previous_message_id}`.
    A 404 `thread_not_found` would replay the full history in a new thread.
  - `h-od`, `o-od`: on-demand compaction (beta `compact-2026-09-04`): after a turn whose context passed 50K tokens,
    one extra request with `compaction: {type: summarize}`, then the history becomes the returned block alone.
  - `h-thr`: threshold compaction (beta `compact-2026-01-12`, edit `compact_20260112`, trigger 50K, the minimum the
    API accepts: a 4K trigger in the pilot got a 400 "trigger.value must be at least 50000").
  - `h-gap5m`, `h-gap1h`, `h-threadgap`: 20 turns, a 6-minute pause, 15 more: with the 5-minute cache, with a
    1-hour cache (`ttl: "1h"`), and with a thread.
  - `o-cache`, `o-od`: Opus, cached, and cached with on-demand compaction. Run on Opus 5.5 in the first round
    ([`raw/`](raw/)) and on Opus 5.6 in the second ([`raw-5.6/`](raw-5.6/)). The compaction request got `max_tokens`
    16,000 on Opus 5.6 (8,000 before), as its migration guide asks: its summaries are longer.
- Cost from `usage` (summing `usage.iterations`, where compaction steps appear) at list prices: Haiku $0.10 /
  $0.50, writes $0.125 (5 min) or $0.20 (1 h), reads $0.01; Opus $4 / $20, writes $5 / $8, reads $0.20.

## Commands

```bash
cd 15-long-conversations
./run.sh tokens                                   # free count_tokens of the script
./run.sh run h-thread h-od h-thr o-od --pilot     # 4 turns, compaction at 4K: raw/pilot-*.jsonl, $0.06
./run.sh run h-nocache h-cache h-thread h-od h-thr h-gap5m h-gap1h h-threadgap o-cache o-od
./run.sh report                                   # the results table
./run.sh turns o-od                               # one line per request
```

## Results

| Arm | Correct | Recall (of 6) | Total $ | Turns 1–10 | 11–20 | 21–30 | 31–35 | Compaction $ | Last-turn context | Median s to first event, turns 26–35 | Thread 404s |
| --- | ------- | ------------- | ------- | ---------- | ----- | ----- | ----- | ------------ | ----------------- | ------------------------------------ | ----------- |
| h-nocache | 35/35 | 6 | 0.1370 | 0.0120 | 0.0338 | 0.0553 | 0.0358 | – | 75,894 | 1.36 | |
| h-cache | 35/35 | 6 | 0.0205 | 0.0022 | 0.0053 | 0.0081 | 0.0049 | – | 75,933 | 1.28 | |
| h-thread | 35/35 | 6 | 0.0207 | 0.0025 | 0.0053 | 0.0081 | 0.0049 | – | 75,914 | 1.29 | 0 |
| h-od | 34/35 | 5 | 0.0158 | 0.0022 | 0.0051 | 0.0051 | 0.0024 | 0.0010 | 24,752 | 0.66 | |
| h-thr | 33/35 | 5 | 0.0180 | 0.0037 | 0.0059 | 0.0059 | 0.0024 | (in turn 24) | 25,280 | 0.88 | |
| h-gap5m | 35/35 | 6 | 0.0212 | 0.0012 | 0.0052 | 0.0098 | 0.0049 | – | 75,890 | 1.37 | |
| h-gap1h | 35/35 | 6 | 0.0307 | 0.0070 | 0.0079 | 0.0101 | 0.0057 | – | 75,705 | 1.27 | |
| h-threadgap | 35/35 | 6 | 0.0234 | 0.0027 | 0.0059 | 0.0098 | 0.0049 | – | 75,837 | 1.39 | 1 (after the pause) |
| o-cache, Opus 5.5 | 35/35 | 6 | 0.6222 | 0.1088 | 0.1722 | 0.2156 | 0.1256 | – | 75,705 | 0.84 | |
| o-od, Opus 5.5 | 34/35 | 5 | 0.5419 | 0.1088 | 0.1722 | 0.1586 | 0.0752 | 0.0270 | 24,674 | 0.85 | |
| **o-cache, Opus 5.6** | 35/35 | 6 | **0.6218** | 0.1301 | 0.1518 | 0.2158 | 0.1241 | – | 75,773 | 0.78 | |
| **o-od, Opus 5.6** | 34/35 | 5 | **0.4880** | 0.1092 | 0.1517 | 0.1184 | 0.0752 | 0.0334 | 24,904 | 0.94 | |

The pilot (4 turns of `h-thread`, `h-od`, `o-od`; `h-thr` got the 400) cost $0.058. **First round $1.509, second $1.110.**

**Caveat: the Haiku arms shared their cache.** All Haiku arms send the same prefix, ran at the same time, and the
cache is keyed by content, not by session: `h-gap5m`'s turn 5 read 10,899 tokens that `h-gap1h` had just written
with a 1-hour TTL, and the pilot had warmed turn 1 for everyone. So the cached Haiku arms' totals are a little low
and differ by chance (`h-gap5m` $0.0012 for turns 1–10 against `h-cache` $0.0022); the uncached arm and the
comparisons between cached and uncached are unaffected. The two Opus 5.5 arms ran in lockstep and both wrote every
turn (checked per turn), so they're comparable.

**The same thing happened between the two Opus 5.6 arms,** which send identical requests up to the compaction at turn 24.
On turns 5, 6 and 19–24 `o-od` read what `o-cache` had just written, and on turns 15 and 16 it was the other way round. So
the measured totals ($0.622 and $0.488) overstate the saving. From turn 24's compaction on, where the arms really differ,
`o-od` cost $0.187 against $0.259: **$0.071 saved, about 11%** of the session. With `o-cache`'s cost for the shared turns,
`o-od` comes to about $0.55.

The gap arms around the 6-minute pause (Haiku):

| Arm | Turn 20 (normal) | Turn 21, after the pause | What happened |
| --- | ---------------- | ------------------------ | ------------- |
| h-gap5m | $0.00069: 2,162 written, 41,246 read | **$0.00246**: 17,388 written, 28,199 read | its own entries had expired; the 28,199 it still read were a 1-hour entry the `h-gap1h` arm had written for the same prefix |
| h-threadgap | $0.00069 | 404 `thread_not_found`, then a replay: $0.00245, same split | the thread expired with the cache |
| h-gap1h | $0.00126 (1-hour writes cost 2× on Haiku) | **$0.00128**: 4,337 written, 41,093 read | nothing expired |

Without the other arm's entry, turn 21 would have rewritten all 45.6K tokens: $0.0057 on Haiku, **$0.23 on Opus**
instead of ~$0.02.

Per turn, Opus 5.6 cached (`o-cache`), late in the session (turn 35: 2,165 tokens written, 73,604 read):
2,165 × $5/M = $0.0108 to write the new turn, 73,604 × $0.20/M = $0.0147 to read the history, 8 output tokens.
Over the whole session the cache writes cost $0.357, the reads $0.259 and the output $0.005. Opus 5.5's split was the same
within a tenth of a cent, bar the output.

## Findings

1. **Caching is the lever, and it's free to turn on.** Without the cache, turn *n* pays for all *n* turns again,
   so a session costs ~n²/2 turns' worth of input: Haiku $0.137 for the 35 turns, Opus would be $5.47. With
   top-level `cache_control` each turn pays 1.25× for its new content and 5% (Opus) or 10% (Haiku) for the rest:
   6.7× cheaper on Haiku (measured on both arms), 8.8× on Opus. Claude Code (`claude -p`) does this by itself;
   our own API loops must set it (they all have since trial 10).
2. **With the cache, writing the new content costs more than reading the history** until the history is
   ~25× the turn (Opus: 1.25 × 2.2K new vs 5% × history). In our session the reads overtook the writes only after
   turn ~25. So **what grows a session's cost is mostly what each turn adds**, i.e. tool results: a file read or a
   test log of 10K tokens costs $0.05 to write on Opus, then $0.002 every later turn to carry.
3. **Message threads don't help us.** The request body went from 152 KB to 4 KB at turn 35, but the time to the
   first event was the same (median over turns 26–35: 1.29 s with a thread, 1.28 s without), and the price is the
   same by design. The docs promise lower time to first token in long agent loops; at 76K tokens over a good
   connection, upload and tokenizing aren't where the time goes. Threads also can't be combined with on-demand
   compaction, batches or token counting.
4. **What cuts the time to the first token is a smaller context.** After compaction, Haiku's first event came in
   0.66 s against 1.28 s for the full 76K context. Opus stayed at ~0.85 s either way.
5. **On-demand compaction pays off only in long sessions, and it forgets details.** The compaction request reads
   the cached history (51.9K tokens read; 854 output tokens on Haiku, 817 on Opus 5.5, 1,121 on Opus 5.6; $0.033 on Opus
   5.6). After it, a turn on Opus cost $0.012–0.018 instead of $0.021–0.026. Over 35 turns it saved 13% on Opus 5.5 and
   about 11% on 5.6; a session that compacts once and then runs much longer saves more. The summary (1.6–1.7K characters,
   2.3K on Opus 5.6) kept the task rules,
   every decision, the log format and each turn's question and answer, but no raw excerpt: the recall of an order
   id from turn 20's excerpt failed in both compaction arms ("Not available: only Ines Moreau's order…"), and
   succeeded in every arm without compaction. Turn 34's recall passed everywhere, but by luck: the customer drawn
   was the one turn 3 had asked about, so its answer was in the summary.
   **Opus 5.6's summary also held a rule we never wrote.** It listed a "time estimates" instruction as part of the task,
   and said a figure from "the system prompt" had been left out. Our system prompt has nothing of the kind, so the model
   was summarizing text it had been given from somewhere else. It did no harm here, but it's a good reason not to show a
   compaction summary to end users.
6. **Threshold compaction summarized the question it fired on.** On the turn that crossed 50K, the API summarized
   the whole input, the new excerpt and question included, then answered from the summary alone: "Ready for the
   next excerpt." (1 of 35 answers lost). The docs offer `pause_after_compaction` to reinsert recent turns; without
   it, compact on demand, between turns, as `h-od` did. Threshold compaction also can't be set below 50K tokens.
7. **A pause longer than 5 minutes costs a full rewrite; a 1-hour cache insures against it.** The 5-minute
   entries expired during the 6-minute pause (and the thread with them: a 404, then a replay). A clean miss at
   turn 21 rewrites the 45.6K-token context at 1.25×: $0.23 on Opus instead of $0.02. The 1-hour TTL kept the
   turn at its normal price, but every write costs 2× input instead of 1.25× ($8 instead of $5 per 1M on Opus):
   over this session's 76K written tokens that's $0.23 more, the price of one miss. So **1-hour pays when a
   session pauses at least once for over 5 minutes**: a human answering a question, a long test run, a
   `claude -p` session resumed later. A machine-paced loop that never pauses should keep 5 minutes.
   **The cache belongs to the org, not the session:** an entry written by one session is read by another with
   the same prefix, a 1-hour entry serves a 5-minute request, and the lookup found an entry 8 turns back from the
   breakpoint. Parallel runs over the same repo prompt share their prefix cache; only the first pays to write it
   (trial 14's warm-up rule).
8. **What this means for code fix runs like trial 06's** (`claude -p` on Opus): Claude Code caches by itself, so the
   per-turn cost is what each tool result adds (written once at 1.25×) plus 5% of the session for every later
   turn. Keep tool output small (targeted reads and test output, not whole files and full logs), run one finding
   per session instead of a long session that carries every earlier finding's context, and keep a session
   moving: a pause longer than the cache TTL makes the next turn rewrite the whole context (finding 7).

```mermaid
flowchart TD
  A[Long session] --> B{Cache on?}
  B -->|no| C[Every turn re-pays the whole history<br/>cost grows with turns²<br/>Opus 35 turns: $5.47]
  B -->|yes| D[Each turn: new content × 1.25<br/>+ history × 5%<br/>Opus 35 turns: $0.62]
  D --> E{Pause > 5 min?}
  E -->|yes| F[Next turn rewrites the whole history]
  E -->|no| G{Context past ~50K and<br/>many turns still to come?}
  G -->|yes| H[Compact on demand between turns<br/>about one turn's cost; loses raw details]
  G -->|no| I[Keep going]
```

## Spend

$1.509 by the runs' tokens (pilot $0.058 included). Billing went from **$43.55 to $42.04**, the same $1.51
(`screenshots/billing-after.jpg`). Within the $1–3 estimate. Total spent $57.96 of $100.

## What's next

- Next: [trial 16](../16-fast-mode/), fast mode.
- For the code fix runs: one finding per `claude -p` session, small tool outputs, and no long pauses inside
  a session; nothing here argues for threads or compaction at their size.
