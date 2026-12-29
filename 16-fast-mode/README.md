<!-- date: 2026-12-05 -->
<!-- updated: 2026-12-29 -->
# Trial 16: fast mode on Opus 5.5

Run 2026-12-05. **Checked again 2026-12-29: Opus 5.6 has no fast mode on the Claude API**, so there was nothing to repeat,
and the measurements below stay Opus 5.5's.

> `speed: "fast"` on `claude-opus-5-6` returns a 400: *"'claude-opus-5-6' does not support the `speed` parameter. This feature
> is only available on supported models."* ([raw](raw-5.6/probe-opus-5-6-fast.txt)). The
> [docs](https://platform.claude.com/docs/en/build-with-claude/fast-mode) list Opus 5.6's fast mode only on Google Cloud. On
> the Claude API it's Fable 5.2, Mythos 5.2 and Opus 5.5 (Opus 5 as a research preview). If a person waits on every answer
> and you need the speed, keep that route on Opus 5.5.

**Question.** Opus 5.5 has a fast mode at twice the price per token. How much faster is it on our org, what does a
job really cost with it, does it work in `claude -p`, and is it worth it for anything we plan?

**Short answer.** **Fast mode works on our credit org with no setup:** `speed: "fast"` on the request, no beta
header, and `usage.speed` says `"fast"`. **It is about 2.8× faster at writing** (380 against 136 output tokens a
second) and **2.4× faster for a long answer end to end** (14.5 s against 34 s for ~5K tokens). The first token also
came sooner: ~0.5 s against 0.65–1.8 s. **Every token costs exactly 2×**, cache writes and reads included, and
Billing matched that to the cent. A long answer cost **2.3×** ($0.215 against $0.092), because the fast runs also
wrote a few more tokens. **Fast and standard keep separate caches**: switching speed rewrites the whole prompt at
the new price, in both directions. **`claude -p --settings '{"fastMode": true}'` works on the credit**: trial 02's
bug fix took 6.8 s instead of 10 s, but cost **2.7×** ($0.108 against $0.040). On top of the 2× price, it found
none of the prompt cache that the standard run started with. **Not worth it for us:** code fixes like trial 06's run
unattended, so the speed buys nothing, and Batch can't use fast mode. It only pays where a person is waiting on the
answer.

| Opus 5.5, effort low, medians of 3 | Speed | Total time | Output tok/s | First token | Output tokens | Cost a request |
| ---------------------------------- | ----- | ---------- | ------------ | ----------- | ------------- | -------------- |
| Long answer (module + tests, ~5K tokens) | fast | **14.5 s** | **380** | 0.50 s | 5,318 | $0.215 |
|                                    | standard | 34.2 s | 136 | 1.02 s | 4,530 | $0.092 |
| Short answer (one sentence, ~100 tokens) | fast | **0.91 s** | 255 | 0.51 s | 106 | $0.0045 |
|                                    | standard | 1.46 s | 106 | 0.65 s | 94 | $0.0020 |
| 10K-token prompt, 8-token answer, uncached (2 each) | fast | 0.54–0.57 s | | | | $0.103 |
|                                    | standard | 0.87–1.77 s | | | | $0.051 |
| Same, cached (3 each)              | fast | 0.53–0.84 s | | | | $0.0046 |
|                                    | standard | 1.34–1.59 s | | | | $0.0023 |
| `claude -p`: trial 02's fix, 3 turns (1 each) | fast | **6.8 s** (API 4.0 s) | | | 745 | $0.108 |
|                                    | standard | 10.0 s (API 8.2 s) | | | 821 | $0.040 |

All 24 graded answers were correct: every long answer had the class and the tests, every lookup returned the right order
id, and both `claude -p` runs left all tests passing.

## Setup

- [`fast.py`](fast.py), run by [`run.sh`](run.sh) under `env -i` with `ANTHROPIC_PROFILE=maxcredits` on the one
  command. `anthropic` SDK 2.17.0 through `uv`, `max_retries=0` so a 429 would show up instead of being retried.
- Every request is streamed and timed: to `message_start` (first byte), to the first content block, to the first
  text delta, and to the end. Output speed = output tokens (thinking included) / (end − first content block).
- Fast and standard requests alternate, one at a time (the order flips each round), so both see the same load.
- Model `claude-opus-5-5`, effort `low` everywhere. No `fallbacks`: a fallback would mix models into the timings.
- Three sets:
  - **long**: write a token-bucket rate-limiter module plus a pytest file with at least 12 tests (~250 lines),
    `max_tokens` 16K. 3 rounds × 2 speeds.
  - **short**: a one-sentence answer. 3 rounds × 2 speeds.
  - **cache**: a ~10.2K-token order log as a cached system block, starting with a new random tag each round, plus
    an order-id question. Round 1 order: standard, standard, fast, fast, standard. Round 2: fast, fast, standard,
    standard, fast. That shows whether one speed reads the other's cache.
- [`claude-p.sh`](claude-p.sh): trial 02's task (`02-claude-p/task-template`, 3 bugs, 4 failing tests) on Opus 5.5
  with trial 03's lean flags. `--settings '{"fastMode": true}'` for fast and `'{}'` for standard, an empty
  `CLAUDE_CONFIG_DIR`, `--max-budget-usd 0.40`, `--no-session-persistence`, and an allowlist of Read, Edit and
  unittest only.

## Commands

```sh
16-fast-mode/run.sh probe                 # one tiny fast request: is fast mode open to this org?
16-fast-mode/run.sh tokens                # free count_tokens of the cache prompt (10,241)
16-fast-mode/run.sh run short long cache  # raw/{short,long,cache}.jsonl, log in raw/run.log
16-fast-mode/run.sh report
16-fast-mode/claude-p.sh fast-1 fast      # raw/claude-p-fast-1.json
16-fast-mode/claude-p.sh standard-1 standard
```

## Results

### Is it open to us?

The probe (`raw/probe.jsonl`) ran fast at once: `usage.speed: "fast"`, no beta header, no request for access. The
docs say Opus 5.5 fast mode needs a usage tier of Start or above, not Evaluation; our org, which runs on promotional
credit only, qualifies. The response headers show a separate fast limit: **`anthropic-fast-input-tokens-limit:
800000` and `anthropic-fast-output-tokens-limit: 160000` a minute**, the same as on the Rate limits page
(`00-initial-research`). The request limit (4,000 a minute) is the ordinary one. No set came near either limit.

### Speed

```mermaid
xychart-beta
    title "Long answer (~5K output tokens), seconds, median of 3"
    x-axis ["fast", "standard"]
    y-axis "seconds" 0 --> 40
    bar [14.5, 34.2]
```

- **Output speed is the main gain:** 378–380 tokens a second in all three fast runs, against 136–137 standard
  (2.8×). Both were very steady from run to run.
- **The first token came sooner too**, though the docs promise the gain only for output speed. The first byte
  arrived at 0.49–0.84 s on fast (median 0.54 s over 12 requests) and at 0.57–1.77 s on standard. On a 10K-token
  prompt the gap held whether the prompt was cached or not: fast ~0.54 s, standard 0.87–1.77 s. That was one
  evening in one place, with few requests.
- **The end-to-end gain is smaller than the output gain:** 2.4× on a long answer and 1.6× on a one-sentence one,
  where the fixed latency is most of the time.
- **In an agent loop**, the gain is cut by the time spent outside the model: `claude -p` took 6.8 s against
  10.0 s. API time alone was 4.0 s against 8.2 s.

### Price

- The runs' own count, pricing every fast token at 2× standard (input, output, cache write and cache read alike):
  **$1.425**. Billing went from **$42.04 to $40.61, $1.43** (`screenshots/billing-after-trial16.jpg`). So fast
  mode's cache writes and reads are also 2×: a 10K-token cache write cost $0.103 fast against $0.051, and a read
  $0.0046 against $0.0023.
- **Per answer, fast cost 2.3× on long answers**: the fast runs wrote 5,098–5,489 tokens against 4,338–5,228
  standard, with more thinking (608–1,009 against 494–1,064 thinking tokens). With 3 runs a side the ranges
  overlap, so this may be noise. Plan for at least 2× and possibly a bit more.
- **In `claude -p`, fast cost 2.7×** ($0.108 against $0.040). The standard run's first request read 3,408 tokens
  from the cache and wrote 2,286. The fast run read nothing and wrote 5,694. The likely source of that cache entry
  is Claude Code's shared fixed prompt, but we didn't check. Either way, fast mode starts with an empty cache.

### Caching

`raw/cache.jsonl`, cache read / write per request:

| Round 1 | standard | standard | fast | fast | standard |
| ------- | -------- | -------- | ---- | ---- | -------- |
| read / write | 0 / 10,240 | 10,240 / 0 | **0 / 10,240** | 10,240 / 0 | 10,240 / 0 |
| **Round 2** | **fast** | **fast** | **standard** | **standard** | **fast** |
| read / write | 0 / 10,241 | 10,241 / 0 | **0 / 10,241** | 10,241 / 0 | 10,241 / 0 |

**Each speed has its own cache**, and both entries live side by side: after the switch back, the first speed's
entry still hit. So switching speed in a session costs a full rewrite of the context at the new speed's price. That
matches the docs ("Requests at different speeds do not share cached prefixes").

## Findings

1. **Fast mode is open to our org as is, on Opus 5.5:** `speed: "fast"`, no header, no access request, and a separate limit of
   800K input and 160K output tokens a minute. `usage.speed` reports which speed ran. Check it, because a fast
   request over the limit returns a 429 instead of falling back by itself (the SDK retries twice by default).
2. **It is 2.8× faster at writing tokens and costs exactly 2× per token**, cache included (Billing confirmed it).
   A finished answer is 1.6–2.4× faster and 2–2.3× dearer, more the longer the answer.
3. **Separate caches:** turning fast mode on mid-session rewrites the whole context at the fast price, and turning
   it off rewrites it again at standard. Pick the speed when a session starts and keep it.
4. **`claude -p --settings '{"fastMode": true}'` works on the credit**, with the profile and an empty
   `CLAUDE_CONFIG_DIR`. No org setting was needed. Fast also gives up any cache the standard runs share, so a
   short agent run cost 2.7×.
5. **For us: not for unattended work.** The code fixes, reviews and batches don't have anyone waiting, and
   Batch can't use fast mode anyway. At trial 06's $0.65 a finding, fast would make each fix ~$1.30–1.75 to save
   minutes nobody watches. It is worth it only for an interactive loop where a person waits on every answer, and
   then at the start of the session, never switched on halfway.

## Spend

$1.425 by the runs' tokens: API sets $1.277 (probe $0.0003), `claude -p` $0.148. Billing: **$42.04 → $40.61**,
$1.43. **Over the ~$1 estimate by ~$0.43:** the long answers came out at ~5K tokens, not the ~2K the estimate
assumed, and each fast one cost ~$0.21. Total spent: $59.39 of $100.

## What's next

- Still open: what happens when the credit reaches $0, and hand-driven multi-step sessions (`claude -p --resume`
  turn by turn, or an Agent SDK chat loop).
- Fast mode on Opus 5.6, if it comes to the Claude API: the probe is one request.
