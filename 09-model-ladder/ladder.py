#!/usr/bin/env python3
"""Trial 09 (T11): the model and effort ladder.

Usage (always through run.sh, which puts the maxcredits profile on this one command):
  ladder.py run [--configs a,b] [--tasks x,y] [--reps N] [--workers N]   -> raw/runs/<config>/<task>-r<rep>.json
  ladder.py grade                                                      -> raw/grades.jsonl (judge calls for 2 tasks)
  ladder.py report                                                     -> results tables (markdown) on stdout

Runs that already have a result file are skipped, so `run` can be repeated safely.
"""
import argparse, concurrent.futures as cf, json, pathlib, re, subprocess, sys, tempfile, time

import anthropic

import tasks

HERE = pathlib.Path(__file__).resolve().parent
RAW = HERE / "raw-5.6"
RUNS = RAW / "runs"
RAW55 = HERE / "raw"  # the 5.5 round; its Haiku 5.5 and Fable 5.2 runs are carried over by `report`

# $ per 1M tokens: input, output, cache write (5 min, 1.25x), cache read
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50), "claude-sonnet-5-5": (2.0, 10.0),
    "claude-sonnet-5-6": (2.0, 10.0), "claude-opus-5-6": (4.0, 20.0),
    "claude-opus-5-5": (4.0, 20.0), "claude-fable-5-2": (8.0, 40.0),
}
CACHE_READ = {"claude-haiku-5-5": 0.10, "claude-sonnet-5-5": 0.05, "claude-opus-5-5": 0.05, "claude-fable-5-2": 0.025,
              "claude-sonnet-5-6": 0.05, "claude-opus-5-6": 0.05}

CONFIGS = {  # name: (model, effort)
    "haiku-low": ("claude-haiku-5-5", "low"), "haiku-high": ("claude-haiku-5-5", "high"),
    "sonnet-low": ("claude-sonnet-5-6", "low"), "sonnet-high": ("claude-sonnet-5-6", "high"),
    "opus-low": ("claude-opus-5-6", "low"), "opus-medium": ("claude-opus-5-6", "medium"),
    "opus-high": ("claude-opus-5-6", "high"), "fable-high": ("claude-fable-5-2", "high"),
}
JUDGE = ("claude-opus-5-5", "medium")  # the same judge in both rounds, so the scores compare
MAX_TOKENS = 64000  # 32K in the 5.5 round

client = anthropic.Anthropic(max_retries=6)


def cost(model, u):
    pin, pout = PRICES[model]
    return (u.get("input_tokens", 0) * pin + u.get("output_tokens", 0) * pout
            + (u.get("cache_creation_input_tokens") or 0) * pin * 1.25
            + (u.get("cache_read_input_tokens") or 0) * pin * CACHE_READ[model]) / 1e6


def call(model, effort, prompt, schema=None, system=tasks.SYSTEM):
    oc = {"effort": effort}
    if schema:
        oc["format"] = {"type": "json_schema", "schema": schema}
    t0 = time.monotonic()
    with client.messages.stream(model=model, max_tokens=MAX_TOKENS, system=system, output_config=oc,
                                messages=[{"role": "user", "content": prompt}]) as s:
        msg = s.get_final_message()
    latency = time.monotonic() - t0
    u = msg.usage.model_dump()
    return {
        "model": model, "effort": effort, "latency_s": round(latency, 2), "stop_reason": msg.stop_reason,
        "usage": {k: v for k, v in u.items() if isinstance(v, int)}, "cost_usd": round(cost(model, u), 6),
        "text": "".join(b.text for b in msg.content if b.type == "text"), "id": msg.id, "served_model": msg.model,
        "stop_details": msg.stop_details.model_dump() if getattr(msg, "stop_details", None) else None,
    }


def run(args):
    configs = args.configs.split(",") if args.configs else list(CONFIGS)
    names = args.tasks.split(",") if args.tasks else list(tasks.TASKS)
    jobs = [(c, t, r) for c in configs for t in names for r in range(args.reps)
            if not (RUNS / c / f"{t}-r{r}.json").exists()]
    print(f"{len(jobs)} runs to do", flush=True)

    def one(job):
        c, t, r = job
        if spent + acc["cost"] > args.budget:
            return c, t, r, {"error": "skipped: budget reached"}
        model, effort = CONFIGS[c]
        task = tasks.TASKS[t]
        try:
            res = call(model, effort, task["prompt"], task.get("schema"))
        except anthropic.APIError as e:
            return c, t, r, {"error": repr(e)}
        acc["cost"] += res["cost_usd"]
        res.update(config=c, task=t, rep=r)
        out = RUNS / c / f"{t}-r{r}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(res, indent=1))
        return c, t, r, res

    acc = {"cost": 0.0}
    spent = sum(json.loads(f.read_text())["cost_usd"] for f in RUNS.glob("*/*.json"))
    print(f"already spent on runs: ${spent:.3f}; budget ${args.budget}", flush=True)
    with cf.ThreadPoolExecutor(args.workers) as ex:
        for c, t, r, res in ex.map(one, jobs):
            if "error" in res:
                print(f"ERROR {c} {t} r{r}: {res['error']}", flush=True)
                continue
            print(f"{c:12} {t:10} r{r} {res['stop_reason']:9} out {res['usage']['output_tokens']:6} "
                  f"{res['latency_s']:6.1f}s ${res['cost_usd']:.4f}  (this call ${acc['cost']:.3f})", flush=True)


# ------------------------------------------------------------------ grading
def code_block(text):
    blocks = re.findall(r"```(?:python|py)?[^\n]*\n(.*?)```", text, re.S)
    return blocks[-1] if blocks else None


def grade_code(t, text):
    code = code_block(text)
    if code is None:
        return 0.0, {"error": "no code block"}
    fname = {"fix-stats": "stats.py", "durations": "durations.py", "expr": "calc.py", "cron": "cron.py"}[t]
    with tempfile.TemporaryDirectory() as d:
        (pathlib.Path(d) / fname).write_text(code)
        p = subprocess.run([sys.executable, "-I", str(HERE / "grade_code.py"), t, d],
                           capture_output=True, text=True, timeout=180)
    try:
        g = json.loads(p.stdout.strip().splitlines()[-1])
    except Exception:  # noqa: BLE001
        return 0.0, {"error": "grader crashed", "stderr": p.stderr[-500:]}
    return g["passed"] / g["total"], g


def grade_json(t, text):
    try:
        a = json.loads(text)
    except json.JSONDecodeError:
        return 0.0, {"error": "not JSON"}
    if t == "puzzle":
        want = tasks.puzzle_solutions()[0]
        got = {x["person"]: (x["time"], x["drink"]) for x in a["assignments"]}
        right = sum(got.get(p) == want[p] for p in tasks.PEOPLE)
        return right / 5, {"right": right, "got": got}
    if t == "count":
        want = tasks.count_answer()
        return float(a.get("count") == want), {"got": a.get("count"), "want": want}
    if t in ("csv", "csv-hard"):
        want = tasks.csv_answers() if t == "csv" else tasks.csv2_answers()
        detail = {k: (a.get(k), v) for k, v in want.items()}
        right = sum((abs(a.get(k, -1) - v) < 0.006) if isinstance(v, float) else a.get(k) == v
                    for k, v in want.items() if a.get(k) is not None)
        return right / len(want), detail
    if t == "extract":
        got = [(x["owner"].split()[0].lower(), x["due"]) for x in a["items"]]
        gold = list(tasks.EXTRACT_GOLD)
        hit = 0
        for g in got:
            if g in gold:
                gold.remove(g); hit += 1
        extra = len(got) - hit
        return max(0.0, (hit - extra) / len(tasks.EXTRACT_GOLD)), {"hit": hit, "extra": extra, "missed": gold, "got": got}
    raise ValueError(t)


JUDGE_BUGHUNT = {
    "type": "object", "additionalProperties": False, "required": ["found", "wrong_reports", "notes"],
    "properties": {"found": {"type": "array", "items": {"type": "boolean"}},
                   "wrong_reports": {"type": "integer"}, "notes": {"type": "string"}},
}
JUDGE_SUMMARY = {
    "type": "object", "additionalProperties": False, "required": ["covered", "factual_errors", "notes"],
    "properties": {"covered": {"type": "array", "items": {"type": "boolean"}},
                   "factual_errors": {"type": "array", "items": {"type": "string"}}, "notes": {"type": "string"}},
}


def judge(t, text):
    if t.startswith("bughunt") or t == "review-real":
        bkey, src = {"bughunt": (tasks.BUGHUNT_KEY, tasks.BUGHUNT), "bughunt-hard": (tasks.BUGHUNT2_KEY, tasks.BUGHUNT2),
                     "review-real": (tasks.REVIEW_KEY, tasks.REVIEW)}[t]
        key = "\n".join(f"{i}. {k}" for i, k in enumerate(bkey, 1))
        prompt = (f"You grade a code review against an answer key.\n\nThe task and module reviewed:\n{src}\n\n"
                  f"Answer key, the {len(bkey)} seeded bugs:\n{key}\n\nThe review to grade (JSON):\n{text}\n\n"
                  f"Return `found`: {len(bkey)} booleans, one per key bug, true only if the review "
                  "names that bug's actual cause (right function and the right problem). Return `wrong_reports`: "
                  "how many reported items are not real bugs: the code does what its docstring says there. A real "
                  "but unlisted problem (such as float rounding) does not count as wrong. Keep `notes` to one or two "
                  "sentences, naming any wrong report.")
        schema = JUDGE_BUGHUNT
    else:
        key = "\n".join(f"{i}. {k}" for i, k in enumerate(tasks.SUMMARY_KEY, 1))
        prompt = (f"You grade a summary of a research note.\n\nThe note:\n{(tasks.T / 'agent-sdk-readme.md').read_text()}"
                  f"\n\nThe points a good summary covers:\n{key}\n\nThe summary to grade:\n{text}\n\n"
                  f"Return `covered`: {len(tasks.SUMMARY_KEY)} booleans, one per point, true if the summary states it "
                  "correctly (paraphrase is fine). Return `factual_errors`: each statement in the summary that "
                  "contradicts the note or invents a fact (empty list if none). Keep `notes` to one sentence.")
        schema = JUDGE_SUMMARY
    r = call(*JUDGE, prompt, schema, system="You are a strict, fair grader.")
    j = json.loads(r["text"])
    if t.startswith("bughunt") or t == "review-real":
        n = len(bkey)
        penalty = 0 if t == "review-real" else 0.5 * j["wrong_reports"]  # real code: an unlisted report may be true
        score = max(0.0, sum(j["found"][:n]) - penalty) / n
    else:
        words = len(text.split())
        covered = j["covered"][:len(tasks.SUMMARY_KEY)]
        score = (sum(covered) + (words <= 120)) / (len(tasks.SUMMARY_KEY) + 1)
        score = max(0.0, score - 0.15 * len(j["factual_errors"]))
        j["words"] = words
    return score, j, r


def grade(args):
    out = RAW / "grades.jsonl"
    done = set()
    if out.exists():
        for line in open(out):
            g = json.loads(line)
            done.add((g["config"], g["task"], g["rep"]))
    files = sorted(RUNS.glob("*/*.json"))
    todo = [f for f in files if (lambda d: (d["config"], d["task"], d["rep"]) not in done)(json.loads(f.read_text()))]
    print(f"{len(todo)} to grade", flush=True)

    def one(f):
        d = json.loads(f.read_text())
        t, text = d["task"], d["text"]
        g = {"config": d["config"], "task": t, "rep": d["rep"], "judge_cost_usd": 0.0}
        if d["stop_reason"] != "end_turn":
            g.update(score=0.0, detail={"error": f"stop_reason {d['stop_reason']}"})
        elif tasks.TASKS[t]["kind"] == "code":
            g["score"], g["detail"] = grade_code(t, text)
        elif tasks.TASKS[t]["kind"] == "json":
            g["score"], g["detail"] = grade_json(t, text)
        else:
            g["score"], g["detail"], r = judge(t, text)
            g["judge_cost_usd"] = r["cost_usd"]
        return g

    with cf.ThreadPoolExecutor(args.workers) as ex, open(out, "a") as fh:
        for g in ex.map(one, todo):
            fh.write(json.dumps(g) + "\n"); fh.flush()
            print(f"{g['config']:12} {g['task']:10} r{g['rep']} {g['score']:.2f}", flush=True)


# ------------------------------------------------------------------ report
def report(args):
    kept = [f for f in (RAW55 / "runs").glob("*/*.json") if f.parent.name.startswith(("haiku", "fable"))]
    runs = {(d["config"], d["task"], d["rep"]): d
            for d in (json.loads(f.read_text()) for f in [*kept, *RUNS.glob("*/*.json")])}
    grades = {(g["config"], g["task"], g["rep"]): g for p in (RAW55, RAW) for g in map(json.loads, open(p / "grades.jsonl"))
              if p == RAW or g["config"].startswith(("haiku", "fable"))}
    names = list(tasks.TASKS)
    cfgs = [c for c in CONFIGS if any(k[0] == c for k in runs)]

    def cell(c, t, f):
        vals = [f(runs[k], grades.get(k)) for k in runs if k[0] == c and k[1] == t]
        return sum(vals) / len(vals) if vals else None

    print("Mean score per task (0-1; code = share of hidden tests passed):\n")
    hard = [t for t in names if tasks.TASKS[t].get("tier") == "hard"]
    routine = [t for t in names if t not in hard]
    print("| Config | " + " | ".join(names) + " | Routine | Hard | Pass rate |")
    print("|---" * (len(names) + 4) + "|")
    for c in cfgs:
        sc = [cell(c, t, lambda r, g: g["score"] if g else 0) for t in names]
        pr = [cell(c, t, lambda r, g: float(g is not None and g["score"] >= 0.999)) for t in names]
        m = dict(zip(names, sc))
        print(f"| {c} | " + " | ".join(f"{s:.2f}" for s in sc)
              + f" | **{sum(m[t] for t in routine)/len(routine):.2f}** | **{sum(m[t] for t in hard)/len(hard):.2f}** | "
              f"{sum(pr)/len(pr):.0%} |")

    print("\nCost and time per config (all tasks, mean per run):\n")
    print("| Config | Runs | Output tok / run | Latency / run | Cost / run | Cost, whole set | Cost per point |")
    print("|---|---|---|---|---|---|---|")
    for c in cfgs:
        rs = [runs[k] for k in runs if k[0] == c]
        gs = [grades[k]["score"] for k in runs if k[0] == c and k in grades]
        tot = sum(r["cost_usd"] for r in rs)
        n = len(rs)
        print(f"| {c} | {n} | {sum(r['usage']['output_tokens'] for r in rs)/n:,.0f} | "
              f"{sum(r['latency_s'] for r in rs)/n:.1f} s | ${tot/n:.4f} | ${tot:.3f} | "
              f"${tot/max(sum(gs), 1e-9):.4f} |")

    print("\nOutput tokens per task (mean):\n")
    print("| Config | " + " | ".join(names) + " |")
    print("|---" * (len(names) + 1) + "|")
    for c in cfgs:
        print(f"| {c} | " + " | ".join(f"{cell(c, t, lambda r, g: r['usage']['output_tokens']):,.0f}" for t in names) + " |")

    jc = sum(g.get("judge_cost_usd", 0) for g in grades.values())
    rc = sum(r["cost_usd"] for r in runs.values())
    print(f"\nRuns ${rc:.3f} + judge ${jc:.3f} = ${rc + jc:.3f}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "grade", "report"])
    ap.add_argument("--configs"); ap.add_argument("--tasks")
    ap.add_argument("--reps", type=int, default=2); ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--budget", type=float, default=9.0, help="stop starting runs once all runs together cost this")
    a = ap.parse_args()
    {"run": run, "grade": grade, "report": report}[a.cmd](a)
