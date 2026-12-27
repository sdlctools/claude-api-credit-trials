<!-- date: 2026-12-05 -->
# Trial 06: what does a headless code fix cost? A pilot on two code review findings

**Question.** [Trial 05](../05-code-review/)'s code review left 106 findings. Before planning the rest, how much does one headless
`claude -p` fix on Opus 5.5 cost? The run writes a failing test first, then the fix and the docs, and commits.
And is the result good enough to merge after a short interactive review?

**Short answer.** Yes, and it was cheaper than planned: **$1.30 for two findings, about $0.65 each** (Billing
$63.61 → $62.31, exactly the run's `total_cost_usd`). It took 35 turns and 4 min 44 s, under a $3 cap. Both fixes
went to the cause and kept every file format. Every new test failed on the old code. 382 tests, ruff and the build
passed. The review took a few minutes and found only one nit, and the branch was merged into the project's
`development` (`bf969d1`). The rest of the fixes were deferred, to keep the credit for other trials.
Their plan is kept in the project itself, in `docs/fixes/`.

**The project** is the same [example project](../05-code-review/README.md#the-example-project) as in trial 05,
[dream-cli](https://github.com/sdlctools/dream-cli). It stands for any codebase with a
list of review findings to fix; the method and the cost per finding are the point here, not the tool.

## Setup

- **Findings:** M2 (high: the hash the tick approves doesn't cover a kept script's text) and M34 (medium: recovery
  can't tell a finished apply from a cut-short one). Of the 7 findings in the plan's step 1, these two need no
  format decision from the maintainer. We ran 2 findings with a $3 cap, rather than one finding or the whole step.
- **Clone:** `/tmp/dream-fix-pilot`, branch `fix/apply-integrity-pilot` off `development` (`ac85599`), remote
  removed, own venv, `./iso` (from trial 05) pointing dream away from the real settings and archive.
- **Inputs** in `.fix/` (git-excluded): `findings.json` (both findings from `merged.json` with the verifier's
  evidence), `decisions.md` (scope, no format change, stop and ask otherwise), `prompt.md` ([copy](prompt.md)).
- **Run:** [`run.sh`](run.sh): Opus 5.5, `--max-budget-usd 3`, `--no-session-persistence`, tools
  `Read,Edit,Write,Bash,Grep,Glob`, `--strict-mcp-config --no-chrome --disable-slash-commands --setting-sources ""`.
  Session persistence stayed off (our rule for every `claude -p` run). The plan's "resume after a question" idea wasn't needed, because
  the run asked nothing.

```mermaid
flowchart LR
    A[Billing before<br/>$63.61] --> B[clone + .fix inputs]
    B --> C[claude -p Opus 5.5<br/>$3 cap, 35 turns]
    C --> D[2 commits<br/>test first, fix, docs]
    D --> E[review here:<br/>checks, new tests on old code, diff]
    E --> F[merge --no-ff into development<br/>bf969d1]
    F --> G[Billing after<br/>$62.31]
```

## Commands

```bash
06-code-fix-pilot/run.sh 3          # the run; raw/run.json, raw/run.err, raw/run.rc
# review, in the clone
.venv/bin/pytest -q; echo $?             # 0, 382 passed
.venv/bin/ruff check .; echo $?          # 0
uv build --offline -o /tmp/dist; echo $? # 0
git worktree add /tmp/dream-fix-oldcode development && cp -r tests /tmp/dream-fix-oldcode/
PYTHONPATH=/tmp/dream-fix-oldcode .venv/bin/python -m pytest tests/test_kept_scripts.py \
  tests/test_lock_and_apply.py tests/test_memory.py   # 8 failed: every new test fails on the old code
# merge
git -C ../dream-cli fetch /tmp/dream-fix-pilot fix/apply-integrity-pilot:fix/apply-integrity-pilot
git -C ../dream-cli merge --no-ff fix/apply-integrity-pilot   # bf969d1
```

## Results

| | |
| --- | --- |
| Model | Opus 5.5 (effort default) |
| Turns / wall time | 35 / 284 s |
| Input (uncached) | 66 |
| Cache write (5 min) | 79,253 → $0.40 |
| Cache read | 1,934,703 → $0.39 |
| Output (of it thinking) | 25,692 (7,486) → $0.51 |
| **Cost** | **$1.2973** (Billing: −$1.30) |
| Per finding | **$0.65** |
| Commits | `5be2436` M2, `c649fca` M34; 9 files, +244 −43 |
| Tests | 372 → 382, all pass; the 8 new tests in 3 files fail on the old code |

Raw: [`raw/run.json`](raw/run.json) (the full transcript), [`raw/billing.jsonl`](raw/billing.jsonl).

## Findings

- **Cache reads cost 5% of input on Opus 5.5 ($0.20/M), not 10%.** The split above only adds up to
  `total_cost_usd` at that rate, and trial 02's Opus run fits it too. The often-quoted "~10%" is the generic figure.
- **The cost splits about evenly three ways:** output 40%, cache writes 31% and cache reads 30%. Cache reads grow
  with turns: 35 turns re-read about 55K tokens of context each time. A finding that needs fewer turns costs less.
- **Quality was good enough to merge.** Both fixes went to the cause:
  - M2: the memory refuses a script text that doesn't match its note's `script_sha256` (`memory.apply_changes`), and
    `dream apply` refuses the whole run with a message before writing.
  - M34: a finished apply keeps its record, `written` comes from the plan, recovery says so on stderr, and the retry
    `dream status` advises returns the finished record.
  - Docs (`design.md` §6–7, `safety.md`) were updated in the same commits.
- **The run reported its own limits honestly.** M2: `script_change` itself isn't hashed, so flipping keep to replace
  could restore an old script over a hand edit. Closing that changes the hash payload, a format decision, so the run
  left it, as `decisions.md` asked. M34: no crash tests for retire, correct or kept scripts.
- **Review nit:** `runs.locked()` now prints to stderr. Until now only `cli.py` printed. It's not worth a change on
  its own; it can go into the next step touching `runs.py`.
- **The interactive review is cheap:** three checks, the new tests on the old code, one diff read. That's a few
  minutes in the interactive session, and no credit.

## Extrapolation to the rest

At $0.65 per finding (two findings; one was high), the 55 remaining high and medium findings would cost about
$35, or $30–55 allowing for harder ones. That's within the plan's $29–62. The low findings come on top. The plan,
with these numbers, is now in the project: `docs/fixes/README.md`.

## Spend

| | |
| --- | --- |
| This trial | $1.30 |
| Total so far | $37.69 of $100 |
| Left (Billing, 2026-12-05) | **$62.31** |

## Next

The remaining fixes wait, to keep the credit for other trials. Next: [trial 07](../07-managed-agents/), Managed
Agents.
