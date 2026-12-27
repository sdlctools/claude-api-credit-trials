You are fixing two findings of a code review in this repository (dream-cli), on the branch you are on. Nobody
can answer questions during the run.

1. Read first: CLAUDE.md, docs/design.md, the sections "### M2." and "### M34." of docs/review-2026-12.md,
   .fix/findings.json (both findings with the verifier's evidence) and .fix/decisions.md (scope and limits).
2. The maintainer's aim, in their words: "less workarounds, less fast solutions … a fully architectural solution
   rather than fast workaround for passing specific tests." Fix the cause, not the symptom.
3. For each finding, in order M2 then M34:
   a. Write a test in tests/ that fails on the current code; run it and see it fail. The verifier's evidence is the
      starting point.
   b. Fix the cause. Keep the change as small as a real fix allows.
   c. See the new test pass. Update docs/design.md (and docs/safety.md or docs/integrity.md if they describe this
      behaviour) when behaviour changes.
   d. Commit on this branch: subject says what was fixed, body says why, last line
      "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>".
   e. Append one JSON line to .fix/report.jsonl:
      {"mid": ..., "status": "fixed|partly|not-fixed|not-reproduced", "test": "<file::name>", "commit": "<sha>", "notes": ...}
4. Run every command that executes dream itself through ./iso (for example `./iso .venv/bin/python -m dream ...`).
   Tests run as `.venv/bin/pytest -q`. Never call a model or `claude`; never touch ~/projects, ~/.claude or any
   real archive; never push; don't change git remotes.
5. Before finishing, all three must exit 0 (check the exit code, not the text): `.venv/bin/pytest -q`,
   `.venv/bin/ruff check .`, `uv build --offline -o /tmp/dream-fix-pilot-dist`.
6. If a fix would need something .fix/decisions.md rules out (a format change, a new place dream writes), or any
   decision that isn't yours: write the question to QUESTIONS.md, commit the work so far, and stop.
7. End with a short JSON report: a list of {mid, status, test, commit, notes}.
