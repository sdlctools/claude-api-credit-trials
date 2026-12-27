"""Runs one task's hidden cases against a candidate module, in its own process (called by ladder.py).

Usage: python -I grade_code.py <task> <dir with the candidate module>   -> prints {"passed", "total", "failed": [...]}
"""
import json, sys, pathlib, importlib, signal
from datetime import datetime

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import tasks  # noqa: E402

MODULE = {"fix-stats": "stats", "durations": "durations", "expr": "calc", "cron": "cron"}

task, cand = sys.argv[1], sys.argv[2]
sys.path.insert(0, cand)
signal.alarm(120)
try:
    mod = importlib.import_module(MODULE[task])
except Exception as e:  # the module doesn't even import
    print(json.dumps({"passed": 0, "total": len(tasks.TASKS[task]["cases"]), "failed": [f"import: {e!r}"]}))
    sys.exit(0)

env = {**vars(mod), "Fraction": tasks.Fraction, "datetime": datetime}
passed, failed = 0, []
for call, want in tasks.TASKS[task]["cases"]:
    try:
        got = eval(call, env)
        ok = not (isinstance(want, type) and issubclass(want, BaseException)) and got == want and type(got) is not bool
        if isinstance(want, str):  # cron: expected datetime as "YYYY-MM-DD HH:MM"
            ok = isinstance(got, datetime) and got == datetime.fromisoformat(want)
        if task == "expr":
            ok = ok and isinstance(got, tasks.Fraction)
        if not ok:
            failed.append(f"{call} -> {got!r}, want {want!r}")
    except BaseException as e:  # noqa: BLE001
        ok = isinstance(want, type) and isinstance(e, want)
        if not ok:
            failed.append(f"{call} raised {type(e).__name__}, want {want!r}")
    passed += ok
print(json.dumps({"passed": passed, "total": len(tasks.TASKS[task]["cases"]), "failed": failed}))
