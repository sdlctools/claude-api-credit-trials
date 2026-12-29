<!-- date: 2026-12-05 -->
<!-- updated: 2026-12-29 -->
# Trial 06: what does a headless code fix cost? A pilot on two code review findings

First run 2026-12-05 on Opus 5.5, repeated 2026-12-29 on Opus 5.6 from the same commit with the same inputs.

**Question.** [Trial 05](../05-code-review/)'s code review left 106 findings. Before planning the rest, how much does one headless
`claude -p` fix on Opus cost? The run writes a failing test first, then the fix and the docs, and commits.
And is the result good enough to merge after a short interactive review?

**Short answer.** Yes, for about **$0.70 a finding**: $1.39 for two findings on Opus 5.6, in 24 turns and 4 minutes, under a
$3 cap. Opus 5.5 took $1.30 and 35 turns. Both versions fixed the cause and kept every file format, and every new test they
wrote fails on the old code. **For 7% more, Opus 5.6 tested much more:** 23 new failing test cases against 8, including an
apply cut short before each of its 9 steps. Run against the 5.5 fix, those tests found one case it still let through.

The first run's fix was merged into the project (`bf969d1`). The second was made only to compare; it stayed in its throwaway
clone.

## Setup

- **Findings:** M2 (high: the hash the tick approves doesn't cover a kept script's text) and M34 (medium: recovery
  can't tell a finished apply from a cut-short one). Of the 7 findings in the plan's step 1, these two need no
  format decision from the maintainer. We ran 2 findings with a $3 cap, rather than one finding or the whole step.
- **Clone:** `/tmp/dream-fix-pilot`, branch `fix/apply-integrity-pilot` off `development` (`ac85599`), remote
  removed, own venv. For the second run, every later commit and tag was deleted from the clone first, so the merged fix
  couldn't be found in its history. It has `./iso` (from trial 05) pointing dream away from the real settings and archive.
- **Inputs** in `.fix/` (git-excluded): `findings.json` (both findings from `merged.json` with the verifier's
  evidence), `decisions.md` (scope, no format change, stop and ask otherwise), `prompt.md`. The second run's are in
  [`inputs/`](inputs/): recovered from the first run's transcript, and the same but for the model name in the commit line.
- **Run:** [`run.sh`](run.sh): Opus 5.6 at its default effort (`medium`, as on 5.5), an empty `CLAUDE_CONFIG_DIR`, `--max-budget-usd 3`, `--no-session-persistence`, tools
  `Read,Edit,Write,Bash,Grep,Glob`, `--strict-mcp-config --no-chrome --disable-slash-commands --setting-sources ""`.
  Session persistence stayed off (our rule for every `claude -p` run). The plan's "resume after a question" idea wasn't needed, because
  the run asked nothing.

```mermaid
flowchart LR
    B[clone + .fix inputs] --> C[claude -p Opus 5.6<br/>$3 cap, 24 turns]
    C --> D[2 commits<br/>test first, fix, docs]
    D --> E[review here:<br/>checks, new tests on old code, diff]
    E --> F[first round: merged --no-ff<br/>bf969d1]
    E --> G[second round:<br/>compared, not merged]
```

## Commands

```bash
06-code-fix-pilot/run.sh 3          # the run; raw-5.6/run.json, run.err, run.rc
# review, in the clone
.venv/bin/pytest -q; echo $?             # 0, 395 passed
.venv/bin/ruff check .; echo $?          # 0
uv build --offline -o /tmp/dist; echo $? # 0
git worktree add /tmp/dream-fix-oldcode development && cp -r tests /tmp/dream-fix-oldcode/
cd /tmp/dream-fix-oldcode && PYTHONPATH=$PWD ../dream-fix-pilot/.venv/bin/python -m pytest -q   # 23 failed, 372 passed:
                                         # every new test fails on the old code, every old one passes
```

## Results

| | Opus 5.6 (2026-12-29) | Opus 5.5 (2026-12-05) |
| --- | --- | --- |
| Turns / wall time | **24** / 243 s | 35 / 284 s |
| Cache write (5 min) | 137,180 → $0.69 | 79,253 → $0.40 |
| Cache read | 1,089,292 → $0.22 | 1,934,703 → $0.39 |
| Output (of it thinking) | 24,225 (8,997) → $0.48 | 25,692 (7,486) → $0.51 |
| **Cost** | **$1.3889** | **$1.2973** (Billing: −$1.30) |
| Per finding | **$0.69** | **$0.65** |
| Diff | 8 files, +318 −62 | 9 files, +244 −43 |
| Tests | 372 → 395, all pass; **all 23 new ones fail on the old code** | 372 → 382, all pass; the 8 new ones in 3 files fail on the old code |
| ruff, build | pass | pass |
| Permission denials | 0 | 0 |

Raw: [`raw-5.6/run.json`](raw-5.6/run.json) and [`raw/run.json`](raw/run.json) (the full transcripts).

**The two fixes are alike in substance.** Both tie a script's text to the hash the human approved, where the memory is
written. Both keep a finished apply's record, record everything the whole apply wrote, report a recovery on stderr, return
the finished result when the advised retry runs, and refuse a retry that asks for other notes.

**Cross-check: each version's tests, run on the other's fix.**

| | Fail | Because of |
| --- | --- | --- |
| Opus 5.6's tests on the 5.5 fix | 15 of 395 | 13 expect another wording of a message or another record of a recovery. **2 show a gap** |
| Opus 5.5's tests on the 5.6 fix | 4 of 330 | all 4 expect another wording (`test_check.py` left out: it imports a function only the 5.5 fix has) |

The gap: take a candidate that *replaces* a script, remove its text from `result.json` and mark it "keep". The 5.5 fix
accepted it, and the old script stayed on disk under the new one's hash. The 5.6 fix refuses it. The project has closed this
since, by covering `script_change` with the hash, the limit both runs had reported.

## Findings

- **Fewer turns, not a lower price.** Opus 5.6 read more per turn, so it wrote 73% more to the cache and read 44% less from
  it. A cache write costs 25 times a read, so the two nearly cancel out.
- **The extra money bought tests.** The first round's review found only a nit in the 5.5 fix, and its report said it had no
  crash tests for retire, correct or kept scripts. Opus 5.6 wrote those, and a test of the retry through the command line
  with `--json`, at the cost of a larger diff to read.
- **A second fix of the same finding is a cheap review of the first.** For $1.39 it showed a gap that a human read and 382
  passing tests had missed. That's worth it for a finding about safety, not for every one.
- **Quality was good enough to merge** in both rounds. Both fixes went to the cause, updated `design.md` and `safety.md`
  in the same commits, and left the file formats alone, as `decisions.md` asked.
- **Both runs reported their limits honestly**, including the one neither could close without a format decision:
  `script_change` itself isn't covered by the hash.
- **The task decides which version is cheaper.** Opus 5.6 cost 1.5× Opus 5.5 on [trial 02](../02-claude-p/)'s tiny fix, where a
  denied command cost it turns. Here every tool was allowed, nothing was denied, and the gap is 7%.
- **Cache reads cost 5% of input on Opus ($0.20/M), not 10%.** The split above only adds up to `total_cost_usd` at that
  rate.
- **The interactive review is cheap:** three checks, the new tests on the old code, one diff read. That's a few
  minutes in the interactive session, and no credit.
- **One run each.** Two findings and one try per model can't show a cost difference of 7%; read it as "about the same".

## Extrapolation to the rest

At $0.65–0.70 per finding (two findings; one was high), the 55 remaining high and medium findings would cost about
$36–38, or $30–55 allowing for harder ones. That's within the plan's $29–62. The low findings come on top. The plan,
with these numbers, is now in the project: `docs/fixes/README.md`.

## Spend

| | |
| --- | --- |
| 2026-12-05, Opus 5.5 | $1.30 |
| 2026-12-29, Opus 5.6 | $1.39 |

## Next

The remaining fixes wait, to keep the credit for other trials. Next: [trial 07](../07-managed-agents/), Managed
Agents.
