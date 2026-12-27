<!-- date: 2026-12-05 -->
# 05 — Code review: a whole codebase reviewed on the credit

Date: 2026-12-05. Question: can a large, real job (a full code review of a Python project) run as Batch API jobs
on Opus 5.5 and Fable 5.2, verified by `claude -p`? What does it cost, and what goes wrong?

**Answer: yes. A two-model review of the whole package, merged and verified by running code, cost $35.31 and took
about 45 minutes of wall time.** It found 106 distinct problems, and 56 of the 57 high and medium findings were
reproduced or confirmed. The result is one review document, kept in the reviewed project as
`docs/review-2026-12.md`.
What went wrong: Fable 5.2 at effort high needed more than 48K output tokens per area, so 8 of its 9 first answers were
cut off and wasted ($8.31). Its safety area was then refused by the API's cyber classifier.

## The example project

A review needs real code, so we took one of our own projects as the example:
[dream-cli](https://github.com/sdlctools/dream-cli), a Python command-line tool (33 modules, about 7,100 lines, plus
its docs), open source. What the tool does doesn't matter here, and you don't
need to know it to follow the trial: any codebase of this size could take its place. Its name still appears in the
scripts, the prompts and the raw outputs, which are kept as they ran.

**What we did with it:**

1. Put the project's docs and code into one long prompt (233K tokens) and cached it.
2. Split the review into nine areas (parsing, file formats, locking, safety, tests, docs and so on) and asked two
   models, Opus 5.5 and Fable 5.2, about each area separately.
3. Merged the two sets of findings into one list without duplicates.
4. Had `claude -p` try to reproduce every high and medium finding by running code in a throwaway copy.
5. Wrote the confirmed list up as a review document for the project's maintainer.

To review another project with these scripts, change `REPO`, `REF`, `PREFIX_FILES`, `SYSTEM` and `AREAS` in
[`review.py`](review.py), the prompts in [`merge.py`](merge.py) and [`verify.py`](verify.py), and the isolation in
[`iso.sh`](iso.sh). The document text in [`gen_doc.py`](gen_doc.py) is specific to this review.

## The pipeline

```mermaid
flowchart TD
    S[Snapshot of the project at one commit<br/>docs + code with line numbers<br/>233K tokens] --> W[Pre-warm: max_tokens 0<br/>1h cache, one per model]
    W --> B1[Batch 1: 9 areas x 2 models<br/>max_tokens 48K]
    B1 -->|8 Fable areas cut off| B2[Batch 2: 8 Fable areas<br/>max_tokens 128K]
    B1 --> M[Batch 3: one Opus request<br/>merges 242 findings into 106]
    B2 --> M
    M --> V[6 parallel claude -p Opus 5.5 runs<br/>reproduce the 57 high + medium findings<br/>throwaway clones, isolated env]
    V --> D[gen_doc.py<br/>the review document, on a branch of the project]
```

| Step | Script | Wall time | Cost |
| ---- | ------ | --------- | ---- |
| Build the 18 requests (prefix + area question) | `review.py build` | seconds | — |
| Pre-warm the cache, Opus + Fable (full price, 1h write) | `review.py prewarm` | 7 s + 2 s | $1.86 + $3.73 |
| Batch 1: 18 requests | `review.py submit` / `poll` | 11.5 min | Opus $4.39, Fable $11.11 |
| Batch 2: 8 Fable areas again with 128K | `TAG=redo review.py submit` / `poll` | 9 min | $9.77 |
| Batch 3: merge | `merge.py submit` / `poll` | ~8 min | $1.65 |
| Verification: 6 × `claude -p`, $2.50 cap each | `verify.py plan 6 15`, `verify.py run` | 2 min | $2.81 |
| **Total** | | **~45 min** | **$35.32 (Billing: $98.92 → $63.61)** |

## Results

### The two reviewers

| | Opus 5.5 | Fable 5.2 |
| - | - | - |
| Areas completed | 9 / 9 (first try) | 1 / 9 first try; 7 more on the redo; A6 refused |
| Output tokens per area | 26–46K (thinking 18–36K) | 45–79K when it finished (thinking 34–63K) |
| Findings | 116 (7 high) | 126 (7 high) |
| Cost of its batches | $6.25 incl. pre-warm | $24.61 incl. pre-warm and the wasted first try |
| Distinct problems found only by it | 19 | 34 |

53 problems were found by both. Fable found more on its own (34 against 19), at four times the cost.

### Verification (57 high and medium findings)

| Verdict | Count |
| ------- | ----- |
| reproduced (ran code that shows the wrong behaviour) | 51 |
| confirmed by reading (CI and Claude Code behaviour) | 5 |
| not reproduced | 1 |

Each `claude -p` run checked 9–10 findings in 14–27 turns and 81–124 s, for $0.32–0.51. None came near its $2.50
cap. The verdicts carry the command and the key output. Two reproductions were re-run by hand: M5, redaction
missing `DB_PASSWORD=…`, and M1, a planted `applying.json` writing the project's `CLAUDE.md`. Both hold.

### Caching on a batch

- **The pre-warm worked.** One `max_tokens: 0` request per model wrote the 233K-token prefix to a 1-hour cache.
  It took 7 s for Opus and 2 s for Fable, and billed no output.
- **24 of the 26 review requests read that cache.** One request per model in batch 1 wrote it again; batch 2 read
  it every time.
- **Batch and cache discounts stack.** Each cached read of the prefix cost $0.023, against $0.47 uncached at the
  batch price on Opus and $0.93 on Fable.
- **The cache's effect:** the prefix cost about $9 in total with the cache (two full-price 1-hour writes, two
  rewrites, 24 reads). Without the cache, 26 batch reads of the prefix would have cost about $20.

## Findings

1. **Set `max_tokens` from the model and effort, not by habit.** Opus 5.5 at effort `high` on a 233K-token review
   used 26–46K output tokens. Fable 5.2 at the same effort used 45–79K. At 48K, 8 of 9 Fable answers were all
   thinking and had no text, and that thinking was billed. Batches have no HTTP timeout, so give Fable the full
   128K there.
2. **Batch + 1-hour cache + pre-warm is the way to send one large context many times.** After the warm-up, each
   request reads the prefix for 5% of the uncached batch price on Opus and 2.5% on Fable.
3. **A batch can't carry the refusal fallback parameter.** Fable's safety area, which asked how secrets leak and
   what an attacker could plant, was refused by the cyber classifier after 20K tokens ($0.44). Opus had no refusal
   on the same question. For security-themed areas, use Opus, or retry the refused request synchronously with
   `fallbacks`.
4. **The merge request also hit its limit.** The merged list was ordered high → low, so cutting off the tail cost
   only low findings; 2 of 242 sources are uncovered. Next time: ask for compact merged objects, or merge per
   severity.
5. **`claude -p` verification is cheap when the findings are specific.** Each finding named its lines, a failure
   scenario and a verify command, so a run needed about 2 turns per finding. $2.81 bought 57 checks. The $15 cap
   was far from reached.
6. **Isolation worked.** Each run had its own clone (no remote) and its own `ISO_DIR` through `./iso`, so
   `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `CLAUDE_CONFIG_DIR`, `HOME` and `DREAM_CLAUDE` all pointed at scratch. The real
   repo, `~/.config/dream` and the archive were unchanged afterwards. That was checked by `git status` and mtimes.
7. **`ant` with a large body on a pipe fails:** `Required flags not set`. ant looks at stdin before Python has
   written the body. Pass a file on stdin instead (`review.py`'s `ant()`).

## Note: why Fable's safety area was refused, and what it cost us

**What happened.** On the redo, Fable 5.2's area A6 (safety) stopped after 20,605 output tokens, all of them
thinking, with:

```json
{"stop_reason": "refusal",
 "stop_details": {"type": "refusal", "category": "cyber",
                  "explanation": "This request triggered restrictions on violative cyber content and was blocked under Anthropic's Usage Policy. …"}}
```

On the first try the same request didn't refuse; it ran out of tokens at 48K. Opus 5.5 answered the identical A6
prompt with 14 findings.

**Why.** The refusal didn't come from the model's own judgement. A safety classifier runs beside generation, and
Fable 5.1/5.2 carry the strictest cyber classifiers: per Anthropic's migration notes, Fable isn't intended for
cybersecurity work, and "benign adjacent work … can occasionally trigger false positives". Our A6 prompt read like
attack research: "prompt injection from a transcript", "what can make dream write or run a script the human didn't
see", "secrets that leak". The other areas asked for bugs, so they passed, even when Fable found safety bugs in
them. The classifier fires mid-generation here. That explains why the first try (cut off at 48K) never reached it,
and the redo did.

**What it cost.** A refusal mid-generation is billed like normal output: $0.44 for the 20K tokens. No answer came
back. The thinking isn't returned, so nothing could be salvaged.

**Could a fallback have helped?** Only partly. The API's `fallbacks` parameter re-runs a refused request on another
model, and the `"default"` mode sends cyber refusals to Opus 4.8. Two limits:

1. **The Batch API rejects `fallbacks`.** A refused request in a batch is simply lost; it would have to be sent
   again synchronously at full price.
2. **A fallback answer comes from a different model.** We wanted Fable's independent view. A fallback would have
   given us Opus 4.8's.

**What we lost.** Little, as it turned out. 29 of the 106 merged findings are safety findings. Fable contributed
to 21 of them, through its other areas: A1 7, A2 6, A4 5, A3 and A7 3 each. Opus's A6 found 14 findings, and 8
safety findings are Opus-only (M6 high, the rest medium or low). The gap is Fable's cross-cutting safety pass, not
its safety findings as such.

**For next time:**

- Put security-themed passes on Opus 5.5 (or Sonnet 5.5), not Fable.
- Word review prompts as defects to find ("where does this code fail to keep its promise X?"), not as attacks.
- In a batch, check every result for `stop_reason == "refusal"` before parsing. `collect()` reports it as a PROBLEM
  line.

## Files

- [`review.py`](review.py) builds, pre-warms, submits and polls the batches (`TAG=redo` for a second batch), then
  collects and reports costs. [`merge.py`](merge.py) runs the merge request, [`verify.py`](verify.py) the
  verification, and [`iso.sh`](iso.sh) is the isolation wrapper. [`gen_doc.py`](gen_doc.py) writes the review.
- `out/opus-5-5/A*.md` and `out/fable-5-2/A*.md` hold each model's answer per area. `out/findings.json` has all 242
  findings, `out/merged.json` the 106 merged and `out/verified.json` the verdicts.
- `raw/` holds the batch objects, polls, results, pre-warm usage, the merge result and Billing snapshots.
  `requests.jsonl` (11 MB) and `prefix.txt` are rebuilt by `review.py build` and not committed. The verification
  transcripts (`verify-g*.json`) are not committed either.

## Spend

| | |
| - | - |
| This trial | $35.31 by Billing ($35.32 calculated) |
| Total so far | ≈ $36.39 ($63.61 of $100 left, until Dec 23) |

## Next

- The project's maintainer read the review document the same day and merged it, with an order of work (its §9).
- The fixes could run on the credit too: one `claude -p` per §9 step on a branch, with the review as input and a
  budget cap. That became [trial 06](../06-code-fix-pilot/).
