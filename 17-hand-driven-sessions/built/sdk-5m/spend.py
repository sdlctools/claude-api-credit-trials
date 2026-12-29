#!/usr/bin/env python3
"""Print the cost of every run recorded under a folder, and the total.

Exit codes: 0 all files counted, 2 wrong usage, 3 nothing readable,
4 printed, but some files or folders were skipped (named on stderr).
"""
import argparse
import json
import math
import os
import sys
from pathlib import Path


def as_cost(value):
    """Return value as dollars; raise ValueError if it is not a valid cost."""
    if value is None:
        raise ValueError("no cost found")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("cost is not a number")
    value = float(value)
    if not math.isfinite(value) or value < 0:
        raise ValueError("cost is not a valid amount")
    return value


def find_result(data):
    """Return the part of a run file that holds its cost, or {}."""
    if isinstance(data, list):  # event stream: the last "result" event
        result = next((e for e in reversed(data)
                       if isinstance(e, dict) and e.get("type") == "result"), None)
    elif isinstance(data, dict):  # summary object
        result = data.get("result")
    else:
        result = None
    return result if isinstance(result, dict) else {}


def split_by_model(result, cost):
    """Return {model: dollars}; all under "unknown" without a usable breakdown."""
    usage = result.get("modelUsage") or result.get("model_usage")
    try:
        models = {name: as_cost(entry["costUSD"]) for name, entry in usage.items()}
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
        models = {}
    return models or {"unknown": cost}


def tidy(amount):
    """Drop floating-point noise, far below any real price."""
    return round(amount, 10)


def find_files(folder, on_error):
    """Return all .json files below folder; on_error gets each unreadable folder."""
    return sorted(Path(root, name)
                  for root, _, names in os.walk(folder, onerror=on_error)
                  for name in names if name.endswith(".json"))


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--json", action="store_true",
                        help="print one JSON object, with costs by model")
    args = parser.parse_args()
    folder = args.folder

    # A file name the terminal can't show must not stop the report.
    sys.stdout.reconfigure(errors="backslashreplace")

    runs = []
    by_model = {}
    skipped = False

    def skip(path, err):
        nonlocal skipped
        skipped = True
        name = path.relative_to(folder).as_posix()
        print(f"skipped {name}: {err}", file=sys.stderr)

    for path in find_files(folder, lambda err: skip(Path(err.filename), err)):
        try:
            result = find_result(json.loads(path.read_text(encoding="utf-8")))
            cost = as_cost(result.get("total_cost_usd"))
        except (OSError, ValueError, OverflowError, RecursionError) as err:
            skip(path, err)
        else:
            name = path.relative_to(folder).as_posix()
            runs.append((name, cost))
            for model, dollars in split_by_model(result, cost).items():
                by_model.setdefault(model, []).append(dollars)

    if not runs:
        print(f"no readable runs in {folder}", file=sys.stderr)
        return 3

    total = math.fsum(cost for _, cost in runs)
    if args.json:
        print(json.dumps({
            "total_usd": tidy(total),
            "runs": [{"file": name, "cost_usd": tidy(cost)} for name, cost in runs],
            "by_model": {m: tidy(math.fsum(by_model[m])) for m in sorted(by_model)},
        }, indent=2))
        return 4 if skipped else 0

    runs.append(("total", total))
    width = max(len(name) for name, _ in runs)
    amounts = [f"${cost:.4f}" for _, cost in runs]
    amount_width = max(map(len, amounts))
    for (name, _), amount in zip(runs, amounts):
        print(f"{name:<{width}}  {amount:>{amount_width}}")
    return 4 if skipped else 0


if __name__ == "__main__":
    sys.exit(main())
