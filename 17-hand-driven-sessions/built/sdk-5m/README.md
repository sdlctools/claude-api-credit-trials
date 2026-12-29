# spend.py
Prints the cost of each Claude Code / Agent SDK run saved as `.json` under a folder, and the total. Python 3 standard library only.

    python3 spend.py <folder>          # one line per run, then the total
    python3 spend.py --json <folder>   # total_usd, runs and by_model

Exit codes: 0 all counted, 2 wrong usage, 3 nothing readable, 4 printed but some files or folders were skipped (named on stderr).
Costs are the ones recorded in the files; nothing is recalculated.
Tests: `python3 -m unittest`. The tests on real runs are skipped without `data/`, which is not in git.
