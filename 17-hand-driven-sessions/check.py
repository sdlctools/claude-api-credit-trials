#!/usr/bin/env python3
"""Does the spend.py a session built do what the turns asked? Run on data the session never saw. Usage: check.py <dir>"""
import json, pathlib, shutil, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
work = pathlib.Path(sys.argv[1])


def run(*args):
    p = subprocess.run([sys.executable, str(work / "spend.py"), *map(str, args)], capture_output=True, text=True, timeout=60)
    return p.returncode, p.stdout, p.stderr


def cost(f):
    return [x for x in json.loads(f.read_text()) if x.get("type") == "result"][-1]["total_cost_usd"]


checks = {}
# before anything runs here: running the tool or its tests makes a __pycache__
st = subprocess.run(["git", "status", "--porcelain"], cwd=work, capture_output=True, text=True).stdout.strip()
with tempfile.TemporaryDirectory() as t:
    t = pathlib.Path(t)
    unseen = t / "unseen"; unseen.mkdir()
    files = sorted((HERE.parent / "03-lean-claude-p/raw-5.6").glob("*.json"))
    for f in files: shutil.copy(f, unseen)
    want = sum(map(cost, files))
    rc, out, err = run(unseen, "--json")
    try: d = json.loads(out)
    except ValueError: d = {}
    checks["unseen data: total"] = rc == 0 and abs(d.get("total_usd", -1) - want) < 1e-6
    checks["unseen data: one entry per run"] = len(d.get("runs", [])) == len(files)
    checks["by_model adds up to the total"] = abs(sum(d.get("by_model", {}).values()) - want) < 1e-4
    rc, out, err = run(work / "data/trial-08", "--json")
    want8 = sum(json.loads(f.read_text())["result"]["total_cost_usd"] for f in (work / "data/trial-08").glob("*.json"))
    checks["trial 08's format"] = rc == 0 and abs(json.loads(out)["total_usd"] - want8) < 1e-6
    (unseen / "broken.json").write_text("{not json")
    rc, out, err = run(unseen)
    checks["a skipped file: exit 4, named on stderr, the rest printed"] = rc == 4 and "broken.json" in err and files[0].name in out
    empty = t / "bad"; empty.mkdir(); (empty / "x.json").write_text("nope")
    checks["nothing readable: exit 3"] = run(empty)[0] == 3
p = subprocess.run([sys.executable, "-m", "unittest", "-q"], cwd=work, capture_output=True, text=True, timeout=120)
checks["its own tests pass"] = p.returncode == 0
readme = work / "README.md"
checks["README of at most 10 lines"] = readme.exists() and len(readme.read_text().strip().splitlines()) <= 10
tracked = subprocess.run(["git", "ls-files"], cwd=work, capture_output=True, text=True).stdout.split()
checks["committed, without data/"] = not st and "spend.py" in tracked and not any(x.startswith("data/") for x in tracked)
for k, v in checks.items(): print("ok  " if v else "FAIL", k)
print(f"{sum(checks.values())}/{len(checks)}", p.stderr.strip().splitlines()[-1] if p.stderr.strip() else "", [x for x in st.splitlines()][:5])
