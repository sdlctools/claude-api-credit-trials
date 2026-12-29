<!-- date: 2026-12-05 -->
<!-- updated: 2026-12-29 -->
# 05 — Code review: a whole codebase reviewed on the credit

First run 2026-12-05 with Opus 5.5 and Fable 5.2. Repeated 2026-12-29 with Opus 5.6 in Opus's place, on the same commit with
the same prompts. Fable 5.2 hasn't changed, so its findings of the first run were used again, not paid for again.

Question: can a large, real job (a full code review of a Python project) run as Batch API jobs, verified by `claude -p`?
What does it cost, what goes wrong, and does it need two models?

**Answer: yes, and with Opus 5.6 one model is nearly enough.** Its half of the review, the merge and the verification cost
**$11.82** and took about 25 minutes. Opus 5.6 reported 168 findings where Opus 5.5 had 116, and found **all 13 of the high
ones and 73 of the 78 high and medium ones** by itself. Merged with Fable's, the list has 130 distinct problems. Running code
reproduced 71 of those 78, reading confirmed 6 more, and one couldn't be tested. **None was shown to be wrong.**

The first run cost $35.31 for 106 findings, 56 of 57 confirmed. Two thirds of that went to Fable 5.2, partly by mistake: at
effort high it needed more than 48K output tokens per area, so 8 of its 9 first answers were cut off and wasted ($8.31), and
its safety area was then refused by the API's cyber classifier. The first run's result is one review document, kept in the
reviewed project as `docs/review-2026-12.md`.

## The example project

A review needs real code, so we took one of our own projects as the example:
[dream-cli](https://github.com/sdlctools/dream-cli), a Python command-line tool (33 modules, about 7,100 lines, plus
its docs), open source. What the tool does doesn't matter here, and you don't
need to know it to follow the trial: any codebase of this size could take its place. Its name still appears in the
scripts, the prompts and the raw outputs, which are kept as they ran.

**What we did with it:**

1. Put the project's docs and code into one long prompt (233K tokens) and cached it.
2. Split the review into nine areas (parsing, file formats, locking, safety, tests, docs and so on) and asked two
   models, Opus and Fable 5.2, about each area separately.
3. Merged the two sets of findings into one list without duplicates.
4. Had `claude -p` try to reproduce every high and medium finding by running code in a throwaway copy.
5. Wrote the confirmed list up as a review document for the project's maintainer (first run only).

To review another project with these scripts, change `REPO`, `REF`, `PREFIX_FILES`, `SYSTEM` and `AREAS` in
[`review.py`](review.py), the prompts in [`merge.py`](merge.py) and [`verify.py`](verify.py), and the isolation in
[`iso.sh`](iso.sh). The document text in [`gen_doc.py`](gen_doc.py) is specific to this review.

## The pipeline

```mermaid
flowchart TD
    S[Snapshot of the project at one commit<br/>docs + code with line numbers<br/>233K tokens] --> W[Pre-warm: max_tokens 0<br/>1h cache, one per model]
    W --> B1[One batch: 9 areas<br/>Opus 5.6, max_tokens 128K]
    B1 --> M[Second batch: one Opus 5.6 request<br/>merges 294 findings into 130]
    F[Fable 5.2's 126 findings<br/>from the first run] --> M
    M --> V[6 parallel claude -p Opus 5.6 runs<br/>test the 78 high + medium findings<br/>throwaway clones, isolated env]
```

| Step | Script | Second run: time, cost | First run: time, cost |
| ---- | ------ | --------- | ---- |
| Build the requests (prefix + area question) | `review.py build` | 9 requests | 18 requests |
| Pre-warm the cache (full price, 1h write) | `review.py prewarm` | 2 s, $1.86 | 7 s + 2 s, Opus $1.86 + Fable $3.73 |
| Review batch | `review.py submit` / `poll` | 7.5 min, $4.19 | 11.5 min, Opus $4.39, Fable $11.11 |
| 8 Fable areas again with 128K | `TAG=redo review.py submit` / `poll` | — | 9 min, $9.77 |
| Merge | `merge.py submit` / `poll` | 11 min, $1.48 | ~8 min, $1.65 |
| Verification: 6 × `claude -p`, $2.50 cap each | `verify.py plan 6 15`, `verify.py run` | 2.8 min, $4.29 | 2 min, $2.81 |
| **Total** | | **~25 min, $11.82** | **~45 min, $35.32 (Billing: $35.31)** |

## Results

### The reviewers

| | Opus 5.6 | Opus 5.5 | Fable 5.2 |
| - | - | - | - |
| Areas completed | 9 / 9 (first try) | 9 / 9 (first try) | 1 / 9 first try; 7 more on the redo; A6 refused |
| Output tokens per area | 25–45K (thinking 15–24K) | 26–46K (thinking 18–36K) | 45–79K when it finished (thinking 34–63K) |
| Findings reported | **168** (30 high) | 116 (7 high) | 126 (7 high) |
| Cost of its batches, with pre-warm | $6.05 | $6.25 | $24.61, with the wasted first try |

**Who found what, after merging with the same 126 Fable findings:**

| | With Opus 5.6 | With Opus 5.5 |
| - | - | - |
| Distinct problems | **130** (13 high, 65 medium, 52 low) | 106 (9 high, 48 medium, 49 low) |
| Found by both models | 89 | 53 |
| Only by Opus | 20 | 19 |
| Only by Fable | **21** (none high, 5 medium) | 34 (none high, 14 medium) |

Opus 5.6 wrote as many tokens as 5.5 but spent less of them on thinking and more on findings. It reports the same problem
from several areas more often, which is why 168 findings add only 24 to the merged list.

### Verification

| Verdict | Second run: 78 high and medium | First run: 57 |
| ------- | ----- | ----- |
| reproduced (ran code that shows the wrong behaviour) | **71** | 51 |
| confirmed by reading (CI, Claude Code's own behaviour, a prompt's text) | 6 | 5 |
| could not test (needs a live model) | 1 | — |
| not reproduced | **0** | 1 |

Each `claude -p` run checked 13 findings in 9–14 turns, for $0.63–0.80; none came near its $2.50 cap. The verdicts carry the
command and the key output. The verifiers left 12 of the 13 high findings high and lowered one to medium, and lowered 4
findings to low. They are the same model as the reviewer, so they may share its blind spots; what they show is that the code
does what the finding says, not that nothing was missed.

### Caching on a batch

- **The pre-warm worked, in both runs.** One `max_tokens: 0` request per model wrote the 233K-token prefix to a 1-hour
  cache in 2–7 s, and billed no output.
- **8 of Opus 5.6's 9 review requests read that cache**, and 24 of 26 in the first run. Each time one request per model wrote
  it again, for $0.93 on Opus: the batch starts its requests at once, and one of them missed the entry.
- **Batch and cache discounts stack.** Each cached read of the prefix cost $0.023, against $0.47 uncached at the
  batch price on Opus and $0.93 on Fable.
- **The cache's effect, first run:** the prefix cost about $9 in total with the cache (two full-price 1-hour writes, two
  rewrites, 24 reads). Without the cache, 26 batch reads of the prefix would have cost about $20.

## Findings

1. **One Opus 5.6 pass is the review to run first.** The second model, Fable 5.2, added 21 of 130 problems, none of them high,
   and its batches had cost four times as much (a third of that wasted). Add it, or a second Opus pass, only when the last few medium findings are worth that.
2. **Verify by running code, and it's cheap.** Each finding named its lines, a failure scenario and a verify command, so a run
   needed about one turn per finding. $4.29 bought 78 checks.
3. **Severity is a guess until merged.** Opus 5.6 marked 30 of its findings high. Most were the same few problems seen from
   several areas: 13 distinct ones were left, and 12 were still high after testing.
4. **Set `max_tokens` from the model and effort, not by habit.** Opus at effort `high` on a 233K-token review used 25–46K output
   tokens, Fable 5.2 45–79K. At 48K, 8 of 9 Fable answers were all thinking and had no text, and that thinking was billed.
   Batches have no HTTP timeout, so give both the full 128K there.
5. **Batch + 1-hour cache + pre-warm is the way to send one large context many times.** After the warm-up, each
   request reads the prefix for 5% of the uncached batch price on Opus and 2.5% on Fable.
6. **A batch can't carry the refusal fallback parameter.** Fable's safety area, which asked how secrets leak and
   what an attacker could plant, was refused by the cyber classifier after 20K tokens ($0.44). Neither Opus version
   refused the same question. For security-themed areas, use Opus, or retry the refused request synchronously with
   `fallbacks`.
7. **The merge is the step closest to its limit.** The first run's hit 128K output tokens and lost its tail (2 of 242 sources).
   The second fitted 294 findings into 104K, all of them covered. Past ~300 findings, merge per severity or ask for compact
   objects.
8. **Isolation worked.** Each verifier had its own clone (no remote) and its own `ISO_DIR` through `./iso`, so
   `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `CLAUDE_CONFIG_DIR`, `HOME` and `DREAM_CLAUDE` all pointed at scratch. The real
   repo and `~/.config/dream` were unchanged afterwards. For the second run the clone's later history was deleted too, or the
   project's own review document and fixes could have been read from it.
9. **`ant` with a large body on a pipe fails:** `Required flags not set`. ant looks at stdin before Python has
   written the body. Pass a file on stdin instead (`review.py`'s `ant()`).

**Limits.** One review per model of one codebase. Running it again would find a somewhat different list
([trial 13](../13-haiku-merge/)). The merge decides what counts as the same problem, so the two runs' counts compare only
roughly.

## Note: why Fable's safety area was refused, and what it cost us

**What happened.** On the first run's redo, Fable 5.2's area A6 (safety) stopped after 20,605 output tokens, all of them
thinking, with:

```json
{"stop_reason": "refusal",
 "stop_details": {"type": "refusal", "category": "cyber",
                  "explanation": "This request triggered restrictions on violative cyber content and was blocked under Anthropic's Usage Policy. …"}}
```

On the first try the same request didn't refuse; it ran out of tokens at 48K. Opus 5.5 answered the identical A6
prompt with 14 findings, and Opus 5.6 with 21, without a refusal.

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

- Put security-themed passes on Opus, not Fable.
- Word review prompts as defects to find ("where does this code fail to keep its promise X?"), not as attacks.
- In a batch, check every result for `stop_reason == "refusal"` before parsing. `collect()` reports it as a PROBLEM
  line.

## Files

- [`review.py`](review.py) builds, pre-warms, submits and polls the batches (`TAG=redo` for a second batch), then
  collects and reports costs. [`merge.py`](merge.py) runs the merge request, [`verify.py`](verify.py) the
  verification, and [`iso.sh`](iso.sh) is the isolation wrapper. [`gen_doc.py`](gen_doc.py) writes the review.
- `out-5.6/opus-5-6/A*.md`, `out/opus-5-5/A*.md` and `out/fable-5-2/A*.md` hold each model's answer per area. `findings.json`,
  `merged.json` and `verified.json`, in `out-5.6/` and `out/`, have each run's findings, merged list and verdicts.
- `raw-5.6/` and `raw/` hold the batch objects, polls, results, pre-warm usage and the merge result.
  `requests.jsonl` and `prefix.txt` are rebuilt by `review.py build` and not committed. The verification
  transcripts (`verify-g*.json`) are not committed either.

## Spend

| | |
| - | - |
| 2026-12-05 | $35.31 by Billing ($35.32 calculated) |
| 2026-12-29 | $11.82 |

## Next

- The project's maintainer read the first run's review document the same day and merged it, with an order of work (its §9).
  Most of its findings have been fixed since. The second run was made to compare the models, at the old commit; its extra
  findings haven't been checked against today's code.
- The fixes could run on the credit too: one `claude -p` per §9 step on a branch, with the review as input and a
  budget cap. That became [trial 06](../06-code-fix-pilot/).
