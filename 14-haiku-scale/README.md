<!-- date: 2026-12-05 -->
# Trial 14: Haiku 5.5 at scale

**Question.** Our main pattern is now many Haiku 5.5 calls in parallel (trials 12, 13). What does $1 buy at
scale, how fast does it go, and which rate limit stops it first?

**Short answer.** **$1 buys about 20,000 small extractions live, or 40,000 through the Batch API**, and all 8,278
graded here were correct. The cap that binds is one **the Rate limits page doesn't list: 25 requests in flight
for the whole organization, across all models.** At about 1.1 s a request that means about 1,250–1,450 requests
a minute, a third of the 4,000/min on the page. The token limits never bind on Haiku. Above 25 in flight the
extra requests come back as 429s in 0.3 s and cost nothing, but they still count toward the 4,000 requests a
minute. A 5,000-request batch took 9 min 15 s for half the price and had no in-flight cap.

| One order line → 7 typed fields (Haiku 5.5, effort low, structured output) | Per 1,000 | $1 buys | Speed |
| --------------------------------------------------------------------------- | --------- | ------- | ----- |
| Live, system prompt cached (1,342 tokens read at 10%)                       | **$0.050** | 20,000 | ≤ 25 in flight: ~1,250/min |
| Live, no cache (1,388 input tokens a request)                               | $0.171    | 5,800  | same cap; 1.84M of the 2M input tokens/min |
| **Message Batch, cache marker on** (4,999 of 5,000 read the cache)          | **$0.025** | 40,000 | 5,000 in 9 min 15 s |
| Long output: ~1,500-word text (3,135 output tokens on average)              | $1.57     | 640    | 25 streams × 153 tokens/s ≈ 230K out/min |

Accuracy: 3,278 of 3,278 live extractions and 5,000 of 5,000 batch extractions correct on all 7 fields.

## Setup

- `scale.py gen 20000` writes 20,000 synthetic order lines with their true fields (seeded, so it can be
  regenerated; `data/` is not committed). Five formats: `3x Glass Vase (M) – 19,90 € ea, ship to Ghent by 4 Feb`,
  `pls send eleven rubber mats size XL to Tampere — £812.00/pc — needed by 09/12`, an email sentence, and others.
  Each request asks for quantity, item, size, unit price, currency, city and date in a JSON schema
  (`output_config.format`); grading is an exact match against the generator's values.
- The system prompt (rules + 5 examples, 1,342 tokens with the schema) carries `cache_control`; the line is the
  only user message (~45 tokens). Output is ~64 tokens.
- `run` sends N requests from C async workers (`AsyncAnthropic`, `with_raw_response` to keep the
  `anthropic-ratelimit-*` headers) and logs one line a request: start/end time, status, usage, cost, grade,
  headers, error text. `--retries 0` for the ramp, so every 429 is seen. The script stops itself at $2.50 for the
  whole trial.
- `batch` sends the same extraction as one Message Batch; `timeline` shows a run in 2–10 s windows; `report` prints
  the table below.

## Commands

```bash
cd 14-haiku-scale
./run.sh gen 20000 && ./run.sh tokens                       # free count_tokens: 1,388 input tokens a request
./run.sh run pilot-cache   --n 40 --conc 8 --retries 2
./run.sh run pilot-nocache --n 40 --conc 8 --retries 2 --no-cache --start 40
for s in "32 600 100" "64 1200 700" "128 2500 1900" "256 5000 4400"; do set -- $s
  ./run.sh run ramp-cache-c$1 --n $2 --conc $1 --start $3; python3 -c "import time; time.sleep(65)"; done
./run.sh run ramp-nocache-c128 --n 2500 --conc 128 --no-cache --start 9400
for c in 16 24 25 26 28 40; do ./run.sh run conc-c$c --n 300 --conc $c --start $((12000 + c*10)); done
./run.sh run maxtok64k-c25 --n 150 --conc 25 --max-tokens 64000 --start 14000
./run.sh run long-c25 --n 200 --conc 25 --max-tokens 4096 --long --start 15000
./run.sh batch batch-5000 --n 5000 --start 5000
./run.sh report; python3 scale.py timeline conc-c28 --step 2
```

(The conc-c25 and conc-c26 runs used `--start $((13000 + c*10))`.)

## Results

`ok/min` and the token rates are over the whole run (runs are 7–20 s, so the first second's ramp-up pulls them
down a little). `in` is uncached input + cache writes, `read` is cache reads.

| Run | In flight | Sent | OK | 429 | OK/min | in/min | read/min | out/min | p50 / p95 s | Cost | $/1,000 OK |
| --- | --------- | ---- | -- | --- | ------ | ------ | -------- | ------- | ----------- | ---- | ---------- |
| pilot-cache | 8 | 40 | 40 | 0 | 271 | 85K | 291K | 17K | 1.24 / 3.34 | $0.0032 | 0.081 |
| pilot-nocache | 8 | 40 | 40 | 0 | 397 | 550K | 0 | 25K | 1.09 / 1.45 | $0.0068 | 0.171 |
| ramp-cache-c32 | 32 | 600 | 469 | 131 | 1,451 | 66K | 1.95M | 93K | 1.10 / 1.56 | $0.0235 | 0.050 |
| ramp-cache-c64 | 64 | 1,200 | 261 | 939 | 1,463 | 67K | 1.96M | 94K | 1.07 / 1.60 | $0.0131 | 0.050 |
| ramp-cache-c128 | 128 | 2,500 | 210 | 2,290 | 1,534 | 67K | 2.06M | 99K | 1.06 / 1.63 | $0.0105 | 0.050 |
| ramp-cache-c256 | 256 | 5,000 | 272 | 4,728 | 1,411 | 66K | 1.89M | 91K | 1.32 / 2.02 | $0.0137 | 0.050 |
| ramp-nocache-c128 | 128 | 2,500 | 206 | 2,294 | 1,323 | 1.84M | 0 | 85K | 1.10 / 1.97 | $0.0352 | 0.171 |
| conc-c16 | 16 | 300 | 300 | 0 | 827 | | | | 1.08 / 1.54 | $0.0151 | 0.050 |
| conc-c24 | 24 | 300 | 300 | 0 | 1,189 | | | | 1.07 / 1.64 | $0.0150 | 0.050 |
| **conc-c25** | **25** | 300 | 300 | **0** | 1,245 | | | | 1.07 / 1.63 | $0.0150 | 0.050 |
| **conc-c26** | **26** | 300 | 296 | **4** | 1,233 | | | | 1.07 / 1.56 | $0.0149 | 0.050 |
| conc-c28 | 28 | 300 | 286 | 14 | 1,378 | | | | 1.06 / 1.47 | $0.0143 | 0.050 |
| conc-c40 | 40 | 300 | 148 | 152 | 1,347 | | | | 1.08 / 1.51 | $0.0074 | 0.050 |
| maxtok64k-c25 | 25, `max_tokens` 64K | 150 | 150 | 0 | 1,224 | | | 79K | 1.05 / 1.45 | $0.0075 | 0.050 |
| long-c25 | 25, ~1,500 words | 200 | 200 | 0 | 70 | | | 219K | 20.2 / 24.7 | $0.3150 | 1.575 |
| batch-5000 | batch | 5,000 | 5,000 | 0 | 541 (whole batch) | | 725K | 35K | 555 s | $0.1258 | 0.025 |
| **Total** | | 19,030 | 8,478 | 10,552 | | | | | | **$0.636** | |

What the 429s said (every one has a request ID in `raw/`):

| Where | Message | Headers at that moment |
| ----- | ------- | ---------------------- |
| 26–128 in flight | "Number of concurrent requests across all models has exceeded your organization's limit. Wait for in-flight requests to complete and retry. Limits increase automatically as your organization moves up usage tiers." | requests 3,976 of 4,000 left, input 1.98M of 2M left: the per-minute limits were nowhere near |
| 256 in flight, after ~3 s | "This request would exceed your rate limit of 4,000 requests per minute" | `requests-remaining: 0`, `retry-after: 1` |

## Findings

1. **The binding limit is 25 requests in flight per organization, across all models.** 25 workers: no 429 in 300
   requests; 26: 4; 28: 14; 40: half. However many are sent, only about 25–30 succeed at once (mean successful
   requests in flight 27–33 at 32–256 workers, measured from the logs). The Console's Rate limits page shows only
   the per-minute limits and doesn't mention it. The message says it rises with the usage tier.
2. **So live throughput depends on latency, not on the per-minute limits.** A request takes ~1.07 s, so 25 in
   flight gives ~1,250 extractions a minute; 4,000/min would need requests under 0.4 s. $1 of cached extraction
   (20,000 requests) takes about 16 minutes at the cap.
3. **429s are cheap but not free.** They come back in ~0.3 s and cost nothing, and the SDK retries them. But a
   rejected request still counts toward the 4,000 requests a minute: at 256 workers the bucket hit 0 within
   seconds and the 429s switched to the per-minute message. Use a semaphore of about 20–24 rather than a flood.
4. **No token limit binds on Haiku at this tier.**
   - Output: one Haiku stream writes ~153 tokens/s, so 25 streams make ~230K tokens a minute (peaks of 340K in
     a 10-s window), under the 400K limit.
   - `max_tokens` reserves nothing: 25 requests in flight with `max_tokens` 64,000 (1.6M nominal) gave no 429,
     and the output header stayed at 400,000. Trial 13's 64K cap costs nothing in quota.
   - Input: cache reads don't count (the cached ramp used 66K of the 2M a minute while reading 1.95M). Without
     the cache the same run used 1.84M of the 2M, so with a 1.4K-token prompt the input limit would bind right
     after the in-flight cap. Caching then also raises the ceiling, besides cutting the price to 30%.
5. **Warm the cache with one request before going parallel.** The pilot's first 8 parallel requests all wrote
   the cache (1.25× price), as none existed yet. On a large run this is noise; on a short burst it doubled the
   cost per request ($0.081 against $0.050 per 1,000).
6. **The Batch API is the answer above the cap.** 5,000 requests in one batch: 9 min 15 s, every result at the
   end (`succeeded` stayed 0 until it ended), half price, and **4,999 of 5,000 read the cache without a
   pre-warm**, with structured outputs on (trial 05's pre-warm didn't work with structured outputs; inside a
   batch, the batch's own first request warms it). Live does 5,000 in ~4 min for $0.25; the batch takes ~9 min
   for $0.13. A batch counts against its own 1,000 requests/min quota, not the 25 in flight.
7. **Where the money goes.** With the cache, output is 65% of a request's cost (64 tokens at $0.50/M), cache
   reads 27%, the line itself 9%. Shorter field names or fewer fields would cut more than any input trick.
8. **The Console's "peak utilization" for Haiku requests reads 23 / 4K** while we ran ~1,450 a minute. It seems to
   count something else (maybe a per-second peak); for throughput, trust the response headers and the 429 text.
9. **What this means for our patterns.** Six Haiku reviews in parallel (trial 13) are far under 25. But the cap
   is org-wide: a long Opus review streaming for minutes holds one slot the whole time, and N parallel
   `claude -p` fix runs hold one each while a request is in flight. Twenty-odd parallel agents is the most
   this tier allows.

```mermaid
flowchart LR
  A[Many small Haiku requests] --> B{How many in flight?}
  B -->|≤ 25| C[All succeed<br/>~1,250/min at 1.1 s each<br/>$0.05 per 1,000 cached]
  B -->|> 25| D[429 'concurrent requests'<br/>0.3 s, free, still counts<br/>toward 4,000/min]
  D -->|flood| E[429 '4,000 requests per minute'<br/>retry-after 1]
  A --> F{Can it wait ~10 min?}
  F -->|yes| G[Message Batch<br/>no in-flight cap, cache works<br/>$0.025 per 1,000]
```

## Spend

$0.636 by the runs' tokens (`report`); Billing went from **$44.18 to $43.55**, the same $0.63
(`screenshots/billing-after.jpg`). Under the $1–2 estimate. Total spent $56.45 of $100.

## Next

Next: [trial 15](../15-long-conversations/), long conversations, and [trial 16](../16-fast-mode/), fast mode. For bulk
Haiku work from here on: a semaphore of ~20, the SDK's retries on, one warm-up request, or a batch when the job
can wait.
