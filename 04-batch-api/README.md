<!-- date: 2026-12-05 -->
# 04 — Batch API vs normal calls: the same bulk job both ways

Date: 2026-12-05. Question: the Batch API is listed at 50% off. Does the credit really drop by half for the same
job, and how long do batch results take for a small job?

**Answer: yes, exactly half, and it took under 2 minutes.** 40 identical requests on Sonnet 5.5 cost **$0.33**
as normal calls and **$0.16** as a batch. The Billing balance confirmed both amounts. The batch returned all 40
results **114 s** after it was created. The normal calls took 38 s, 4 at a time. For any job that can wait a few
minutes, the batch doubles what the credit buys.

## Setup

- **The job:** review 40 small Python stdlib modules (`/usr/lib/python3.12/*.py`, 2–10 KB each). For each module,
  the prompt asks "what does this module do, and one edge case or bug risk to check", in at most 120 words.
  This is a typical fan-out job: many independent requests, each a few thousand tokens.
- **Model:** `claude-sonnet-5-5`, `output_config.effort: low`, `max_tokens: 2048`, a one-line system prompt.
- **Both runs used byte-identical request bodies**, built once into [`raw/requests.jsonl`](raw/requests.jsonl).
- **Every call went through `ant --profile maxcredits`**, with the JSON body piped on stdin. No API key and no SDK were
  needed.
- **Script:** [`job.py`](job.py).

```mermaid
flowchart LR
    B[job.py build<br/>40 requests] --> S[job.py sync 4<br/>40 x ant messages create<br/>4 in parallel]
    B --> BS[job.py batch-submit<br/>ant messages:batches create]
    BS --> P[job.py batch-poll<br/>retrieve every 30 s]
    P -->|ended| R[ant messages:batches results<br/>40 lines JSONL]
    S --> Rep[job.py report]
    R --> Rep
```

## Commands

```bash
cd 04-batch-api
python3 job.py build            # raw/requests.jsonl
python3 job.py sync 4           # raw/sync.jsonl, raw/sync-meta.json
python3 job.py batch-submit     # raw/batch-created.json
python3 job.py batch-poll       # raw/batch-poll.jsonl, raw/batch-ended.json, raw/batch-results.jsonl
python3 job.py report
```

The underlying `ant` calls:

```bash
ant --profile maxcredits messages create --format json < one-request-params.json
ant --profile maxcredits messages:batches create --format json < '{"requests":[{custom_id, params}, ...]}'
ant --profile maxcredits messages:batches retrieve --message-batch-id msgbatch_… --format json
ant --profile maxcredits messages:batches results  --message-batch-id msgbatch_… --format jsonl
```

## Results

| Run | OK | Input tokens | Output tokens | Cost at list | Charged | Billing balance | Time |
| --- | -- | ------------ | ------------- | ------------ | ------- | --------------- | ---- |
| Normal calls, 4 parallel | 40/40 | 100,753 | 12,523 | $0.327 | $0.327 | $99.41 → $99.08 (−$0.33) | 38 s wall; median 3.7 s per call |
| Batch API | 40/40 | 100,753 | 12,718 | $0.329 | **$0.164** | $99.08 → **$98.92 (−$0.16)** | **114 s** from create to end |

- **Input tokens are identical**, 0 difference on every request. Output differs by 1.6%, which is normal variation
  between runs. Answer length averaged 123 words for the normal calls and 128 for the batch. Every request in both
  runs stopped with `end_turn`, and none used thinking tokens at effort `low`.
- **Batch results are marked `"service_tier": "batch"` in `usage`.** Normal calls say `"standard"`. That field is how
  to check a result was billed at the batch rate.
- **Billing showed each charge within about 2 minutes,** in time to check the sync charge before the batch started.
  The Billing snapshots are in [`raw/billing.jsonl`](raw/billing.jsonl) and
  [`screenshots/billing-after-batch.jpg`](screenshots/billing-after-batch.jpg).
- **The batch waited about 90 s, then finished all at once.** The 30 s polls showed `processing: 40` until the
  request counts jumped to `succeeded: 40` ([`raw/batch-poll.jsonl`](raw/batch-poll.jsonl)). The batch expires 24 h
  after creation; this one used 2 minutes of that window.

What it means for the credit: one such file review costs **$0.0082 normally and $0.0041 as a batch**. At the batch
price, $100 covers about 24,000 file reviews like these.

## Findings

1. **The 50% is real and simple to get:** the same `params`, wrapped as `{custom_id, params}`, sent in one call.
   The `ant` CLI covers the whole flow (`messages:batches create / retrieve / results`).
2. **For a small batch the wait is minutes, not hours.** 40 requests took 114 s. The documented maximum is 24 h, so
   a batch suits jobs that can wait, such as overnight reviews, bulk summaries and evals. It doesn't suit an
   interactive loop.
3. **Results don't come back in request order.** Match them to requests by `custom_id`. The script keys on the module
   name.
4. **`claude -p` can't use the batch discount.** An agent loop needs each answer before its next step, so it can't
   wait for a batch. Trials 02–03 found ~$0.03 per small bug fix with a lean `claude -p`. Anything that is one prompt
   in, one answer out should go through a batch instead.

## Spend

| | |
| - | - |
| This trial | $0.49 ($0.327 normal calls + $0.164 batch) |
| Total so far | ≈ $1.08 (Billing: $98.92 of $100 left) |

## Next

- [Trial 05](../05-code-review/): a real job, a whole codebase reviewed, sent as batches.
- A batch combined with prompt caching: many requests sharing a long prefix, for example a whole repo as context
  with different questions, get both discounts. Trial 05 measured it.
