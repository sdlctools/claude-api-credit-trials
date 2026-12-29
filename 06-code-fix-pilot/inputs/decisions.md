# Decisions for this run (pilot: M2 and M34 only)

- Scope: only M2 and M34. The other findings of the review's step 1 (M1, M4, M35, M20, M32) are out of scope;
  don't fix them, even where the code is near.
- No format decisions were taken for this run. Don't raise the layout version, don't change what applying.json,
  applied.json, result.json or run.json hold, and don't add any new file or place that dream writes.
  If a correct fix for M2 or M34 needs one of these, stop and ask (QUESTIONS.md), don't work around it.
- M2: refusing to apply a candidate whose script text doesn't match the approved hash is the expected behaviour;
  the message should tell the human what happened.
- M34: when applied.json shows a finished apply, recovery must keep it as it is and not rewrite it.
