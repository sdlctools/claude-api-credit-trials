# spend.py

Prints the cost of each Claude Code run saved as JSON under a folder, and the total. Python standard library only.

- `python3 spend.py <folder>`: one line per run, then the total. Subfolders are included, hidden files are ignored.
- `python3 spend.py --json <folder>`: one object with `total_usd`, `runs` and `by_model`.
- It reads full transcripts (JSON arrays) and condensed summaries (JSON objects with a `result`).
- Exit codes: 0 all counted, 2 usage error, 3 no run with a cost, 4 costs printed but some files skipped (named on stderr).
- Tests: `python3 -m unittest test_spend` (the two that need `data/`, which is not in git, are skipped without it).
