"""Print the cost of each API run recorded in a folder, and the total.

Exit codes: 0 all files counted, 2 usage error, 3 no run with a cost found,
4 costs printed but some files were skipped (named on stderr).
"""
import argparse
import json
import math
import os
import sys
from pathlib import Path


def find_files(folder, onerror):
    """All non-hidden files under folder, in sorted order.

    os.walk does not enter symlinked folders, so they are listed as entries
    too: read_run() rejects them and they get reported, not silently missed.
    """
    found = []
    for root, dirs, names in os.walk(folder, onerror=onerror):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        found += [Path(root, n) for n in names if not n.startswith(".")]
        found += [Path(root, d) for d in dirs if Path(root, d).is_symlink()]
    return sorted(found)


def as_dollars(value):
    """Return value as a finite float; raise ValueError if it is not a cost."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("no cost found")
    try:
        value = float(value)
    except OverflowError:
        value = math.inf
    if not math.isfinite(value):
        raise ValueError("cost is not a finite number")
    return value


def read_run(path):
    """Return (cost, {model: cost}); raise ValueError or OSError if no cost."""
    if path.is_dir():
        raise ValueError("symlinked folder, not followed")
    if not path.is_file():
        raise ValueError("not a regular file")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except RecursionError:
        raise ValueError("JSON nested too deeply") from None

    if isinstance(data, list):  # full transcript: the last result event
        results = [e for e in data
                   if isinstance(e, dict) and e.get("type") == "result"]
        result = results[-1] if results else None
    elif isinstance(data, dict):  # condensed summary
        result = data.get("result")
    else:
        result = None

    if not isinstance(result, dict):
        raise ValueError("no cost found")
    cost = as_dollars(result.get("total_cost_usd"))

    # Transcripts spell it modelUsage, summaries model_usage.
    usage = result.get("modelUsage", result.get("model_usage"))
    models = {}
    for model, entry in usage.items() if isinstance(usage, dict) else ():
        try:
            models[model] = as_dollars(entry.get("costUSD"))
        except (AttributeError, ValueError):
            pass  # print_json() reports breakdowns that do not add up
    return cost, models


def print_json(runs):
    by_model = {}
    for name, cost, models in runs:
        if not math.isclose(math.fsum(models.values()), cost, abs_tol=1e-6):
            warn(f"by_model is incomplete for {name}: "
                 "model costs do not add up to the run's cost")
        for model, dollars in models.items():
            by_model.setdefault(model, []).append(dollars)
    print(json.dumps({
        "total_usd": math.fsum(cost for _, cost, _ in runs),
        "runs": [{"file": name, "cost_usd": cost} for name, cost, _ in runs],
        "by_model": {m: math.fsum(by_model[m]) for m in sorted(by_model)},
    }, indent=2))


def print_table(runs):
    rows = [(name, cost) for name, cost, _ in runs]
    rows.append(("total", math.fsum(cost for _, cost in rows)))
    width = max(len(name) for name, _ in rows)
    for name, cost in rows:
        print(f"{name:<{width}}  ${cost:.4f}")


def warn(message):
    print(f"spend.py: {message}", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--json", action="store_true",
                        help="print one JSON object, with cost per model")
    args = parser.parse_args()
    folder = args.folder
    # A file name the terminal's encoding can't show must not stop the listing.
    sys.stdout.reconfigure(errors="backslashreplace")

    runs = []
    skipped = []

    def skip(name, error):
        skipped.append(name)
        warn(f"skipped {name}: {error}")

    for path in find_files(folder, lambda e: skip(e.filename, e.strerror)):
        name = str(path.relative_to(folder))
        try:
            runs.append((name, *read_run(path)))
        except (OSError, ValueError) as error:
            skip(name, error)

    if not runs:
        warn(f"no readable runs in {folder}")
        return 3

    if args.json:
        print_json(runs)
    else:
        print_table(runs)
    return 4 if skipped else 0


if __name__ == "__main__":
    sys.exit(main())
