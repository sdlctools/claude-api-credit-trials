# spend.py

Prints the cost of each run in a folder of Claude Code JSON outputs, and the total. Standard library only.

- `python3 spend.py <folder>`: one line per run, then the total. Subfolders are included; only `.json` files are read.
- `python3 spend.py --json <folder>`: one object with `total_usd`, `runs` and `by_model`.
- Skipped files are named on stderr. Exit codes: 0 all counted, 2 wrong usage, 3 no run counted, 4 some skipped.

Tests: `python3 -m unittest test_spend`
