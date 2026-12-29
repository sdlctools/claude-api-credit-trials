<!-- date: 2026-12-05 -->
<!-- updated: 2026-12-29 -->
# 04 — Batch API vs normal calls: the same bulk job both ways

First run 2026-12-05 on Sonnet 5.5, repeated 2026-12-29 on Sonnet 5.6. Question: the Batch API is listed at 50% off. Does
the credit really drop by half for the same job, and how long do batch results take for a small job?

**Answer: yes, exactly half, and it took under a minute.** 40 identical requests on Sonnet 5.6 cost **$0.36** as normal
calls and **$0.18** as a batch. The batch returned all 40 results **56 s** after it was created; the normal calls took
41 s, 4 at a time. For any job that can wait a few minutes, the batch doubles what the credit buys.

**New with Sonnet 5.6:** the same job costs about 10% more than on Sonnet 5.5 at the same price list, because 5.6 thinks a
little even at effort `low`. In return it keeps to the word limit, which 5.5 often broke.

## Setup

- **The job:** review 40 small Python stdlib modules (`/usr/lib/python3.12/*.py`, 2–10 KB each). For each module,
  the prompt asks "what does this module do, and one edge case or bug risk to check", in at most 120 words.
  This is a typical fan-out job: many independent requests, each a few thousand tokens.
- **Model:** `claude-sonnet-5-6`, `output_config.effort: low`, `max_tokens: 2048`, a one-line system prompt.
- **Both runs used byte-identical request bodies**, built once into [`raw-5.6/requests.jsonl`](raw-5.6/requests.jsonl).
  Apart from the model name, they are also the same as the first round's.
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
python3 job.py build            # raw-5.6/requests.jsonl
python3 job.py sync 4           # raw-5.6/sync.jsonl, sync-meta.json
python3 job.py batch-submit     # raw-5.6/batch-created.json
python3 job.py batch-poll       # raw-5.6/batch-poll.jsonl, batch-ended.json, batch-results.jsonl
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

| Run | OK | Input tokens | Output tokens (thinking) | Cost at list | Charged | Time |
| --- | -- | ------------ | ------------- | ------------ | ------- | ---- |
| **Sonnet 5.6**, normal calls, 4 parallel | 40/40 | 100,753 | 16,017 (5,559) | $0.362 | $0.362 | 41 s wall; median 3.9 s per call |
| **Sonnet 5.6**, Batch API | 40/40 | 100,753 | 15,648 (5,280) | $0.358 | **$0.179** | **56 s** from create to end |
| Sonnet 5.5, normal calls | 40/40 | 100,753 | 12,523 (0) | $0.327 | $0.327 (Billing −$0.33) | 38 s wall; median 3.7 s per call |
| Sonnet 5.5, Batch API | 40/40 | 100,753 | 12,718 (0) | $0.329 | $0.164 (Billing −$0.16) | 114 s from create to end |

- **The 50% was checked on Billing** in the first round, charge by charge
  ([`screenshots/billing-after-batch.jpg`](screenshots/billing-after-batch.jpg)). The second round ran beside other
  trials, so its two charges can't be told apart there; the amounts above come from each response's `usage` at list
  price.
- **Input tokens are identical** between the runs and between the models.
- **Sonnet 5.6 thinks at effort `low`; Sonnet 5.5 didn't.** 36 of the 40 normal calls spent some thinking tokens, a third
  of all output. Its visible answers are shorter, so the bill rises only 9–11%.
- **Sonnet 5.6 keeps to the limit.** Asked for at most 120 words, it averaged 104 and went over in 2 of 80 answers.
  Sonnet 5.5 averaged 123–128 and went over in 51 of 80.
- **Batch results are marked `"service_tier": "batch"` in `usage`.** Normal calls say `"standard"`. That field is how
  to check a result was billed at the batch rate.
- **The results arrive all at once.** The 30 s polls showed `processing: 40` until the request counts jumped to
  `succeeded: 40` ([`raw-5.6/batch-poll.jsonl`](raw-5.6/batch-poll.jsonl)). The batch expires 24 h after creation.

What it means for the credit: one such file review costs **$0.0090 normally and $0.0045 as a batch**. At the batch
price, $100 covers about 22,000 file reviews like these.

## Findings

1. **The 50% is real and simple to get:** the same `params`, wrapped as `{custom_id, params}`, sent in one call.
   The `ant` CLI covers the whole flow (`messages:batches create / retrieve / results`).
2. **For a small batch the wait is minutes, not hours.** 40 requests took 56 s and 114 s in two tries. The documented
   maximum is 24 h, so a batch suits jobs that can wait, such as overnight reviews, bulk summaries and evals. It doesn't
   suit an interactive loop.
3. **Results don't come back in request order.** Match them to requests by `custom_id`. The script keys on the module
   name.
4. **`claude -p` can't use the batch discount.** An agent loop needs each answer before its next step, so it can't
   wait for a batch. Anything that is one prompt in, one answer out should go through a batch instead.
5. **Leave room for thinking on Sonnet 5.6.** Thinking counts toward `max_tokens`, also at effort `low`. The 2,048 here was
   enough for every answer; a cap sized to the visible text alone might not be.

## Spend

| | |
| - | - |
| 2026-12-05, Sonnet 5.5 | $0.49 ($0.327 normal calls + $0.164 batch) |
| 2026-12-29, Sonnet 5.6 | $0.54 ($0.362 + $0.179) |

## Next

- [Trial 05](../05-code-review/): a real job, a whole codebase reviewed, sent as batches.
- A batch combined with prompt caching: many requests sharing a long prefix, for example a whole repo as context
  with different questions, get both discounts. Trial 05 measured it.
