"""Print the cost of each run recorded in a folder of JSON outputs, and the total."""

import argparse
import json
import math
import os
import sys


def find_result(data):
    """Return the object holding a run's costs, or {} if there is none."""
    result = None
    if isinstance(data, list):  # transcript: array of events
        results = [e for e in data if isinstance(e, dict) and e.get("type") == "result"]
        result = results[-1] if results else None
    elif isinstance(data, dict):  # summary: single object
        result = data.get("result")
    return result if isinstance(result, dict) else {}


def as_dollars(value):
    """Return value as a finite float, or None if it is not a usable number."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        value = float(value)
    except OverflowError:
        return None
    return value if math.isfinite(value) else None


def model_costs(result):
    """Return {model: dollars}, or None if the split is missing or incomplete."""
    # Transcripts say modelUsage, summaries say model_usage.
    usage = result.get("modelUsage", result.get("model_usage"))
    if not isinstance(usage, dict) or not usage:
        return None
    costs = {
        model: as_dollars(entry.get("costUSD")) if isinstance(entry, dict) else None
        for model, entry in usage.items()
    }
    return None if None in costs.values() else costs


def warn(message):
    print(f"spend.py: {message}", file=sys.stderr)


def json_files(folder):
    """Return the sorted .json paths, and whether any subfolder was left out."""
    paths = []
    errors = []
    left_out = False
    top = os.path.realpath(folder)
    for root, dirs, names in os.walk(folder, onerror=errors.append):
        paths += [os.path.join(root, n) for n in names if n.endswith(".json")]
        for path in (os.path.join(root, d) for d in dirs):
            # os.walk does not follow links. A target inside the folder is
            # counted at its real place; one outside would be missed silently.
            if os.path.islink(path):
                target = os.path.realpath(path)
                if os.path.commonpath([top, target]) != top:
                    warn(f"skipped linked folder {os.path.relpath(path, folder)}: "
                         f"{target} is outside {folder}")
                    left_out = True
    for e in errors:
        warn(f"cannot open folder: {e}")
    return sorted(paths), left_out or bool(errors)


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="exit codes: 0 all files counted, 2 wrong usage, "
               "3 no run could be counted, 4 some files were skipped",
    )
    parser.add_argument("folder")
    parser.add_argument("--json", action="store_true",
                        help="print one JSON object, including cost by model")
    args = parser.parse_args()
    folder = args.folder

    runs = []
    by_model = {}
    paths, skipped = json_files(folder)
    for path in paths:
        name = os.path.relpath(path, folder)
        try:
            with open(path, encoding="utf-8") as f:
                result = find_result(json.load(f))
        except (OSError, ValueError, RecursionError) as e:
            warn(f"skipped {name}: cannot read: {e}")
            skipped = True
            continue
        cost = as_dollars(result.get("total_cost_usd"))
        if cost is None:
            warn(f"skipped {name}: no cost found")
            skipped = True
            continue
        runs.append((name, cost))
        if args.json:
            split = model_costs(result)
            if split is None:
                warn(f"{name}: no usable cost by model, left out of by_model")
            for model, dollars in (split or {}).items():
                by_model.setdefault(model, []).append(dollars)

    if not runs:
        warn(f"no readable runs in {folder}")
        return 3

    status = 4 if skipped else 0
    total = math.fsum(cost for _, cost in runs)
    if args.json:
        print(json.dumps({
            "total_usd": total,
            "runs": [{"file": name, "cost_usd": cost} for name, cost in runs],
            "by_model": {m: math.fsum(c) for m, c in sorted(by_model.items())},
        }, indent=2))
        return status

    width = max(len(name) for name, _ in runs)
    for name, cost in runs:
        print(f"{name:<{width}}  ${cost:.4f}")
    print(f"{'total':<{width}}  ${total:.4f}")
    return status


if __name__ == "__main__":
    sys.exit(main())
