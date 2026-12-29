#!/usr/bin/env python3
"""Trial 12 (T14): vision, PDF and structured outputs. Typed data out of our own screenshots and a PDF deck.

Usage (through run.sh, which puts the maxcredits profile on this one command):
  vision.py prep                  -> data/: the 9 screenshots, the deck PDF, and an image-only ("scanned") copy of it
  vision.py tokens                -> raw/tokens.json: input tokens of every item on Haiku 5.5 and Opus 5.5 (free)
  vision.py run <config> <rep>    -> raw/<config>-r<rep>.json
  vision.py grade                 -> per-config scores, tokens and cost

Every request is one input + one instruction, answered through output_config.format (a JSON schema).
"""
import base64, json, pathlib, shutil, subprocess, sys, tempfile, time

HERE = pathlib.Path(__file__).resolve().parent
ROOT, RAW, DATA = HERE.parent, HERE / "raw-5.6", HERE / "data"  # the 5.5 round: raw/

PRICES = {"claude-haiku-5-5": (0.10, 0.50), "claude-sonnet-5-6": (2.0, 10.0), "claude-opus-5-6": (4.0, 20.0)}
CONFIGS = {"haiku-low": ("claude-haiku-5-5", "low"), "haiku-high": ("claude-haiku-5-5", "high"),
           "opus-medium": ("claude-opus-5-6", "medium"), "sonnet-low": ("claude-sonnet-5-6", "low")}

# --- inputs and what each should yield (read by hand from the images and the PDF's text layer) -------------------
BILLING_SHOTS = {
    "b00": "00-initial-research/screenshots/02-console-billing.jpg",
    "b01": "01-ant-sign-in/screenshots/01-billing-after-calls.png",  # cropped: only the balance block is visible
    "b02": "02-claude-p/screenshots/01-billing-after-claude-p.jpg",
    "b04": "04-batch-api/screenshots/billing-after-batch.jpg",
    "b05": "05-code-review/screenshots/billing-after-review.jpg",
    "b09": "09-model-ladder/screenshots/01-billing-after-ladder.jpg",
    "b10": "10-web-research/screenshots/01-billing-after-web.jpg",
    "b11": "11-code-exec-skills/screenshots/01-billing-after-skills.jpg",
}
APPLIES = ["Agent SDK", "API", "Batch API", "Playground", "Managed Agents"]


def billing_truth(avail, badge):
    return {"credit_balance": 0.0, "promotional_credit_available": avail, "remaining_balance": avail,
            "credit_granted": 100.0, "header_badge": badge, "expires_on": "Dec 23, 2026, 1:54 PM GMT+2",
            "date_granted": "Nov 30, 2026", "applies_to": APPLIES, "payment_method_on_file": False}


TRUTH = {
    "b00": billing_truth(100.00, "$100"),
    "b01": {"credit_balance": 0.0, "promotional_credit_available": 99.99, "remaining_balance": None,
            "credit_granted": None, "header_badge": None, "expires_on": None, "date_granted": None,
            "applies_to": None, "payment_method_on_file": None},
    "b02": billing_truth(99.97, "$99.98"),
    "b04": billing_truth(98.92, "$98.93"),
    "b05": billing_truth(63.61, "$63.62"),
    "b09": billing_truth(52.70, "$52.71"),
    "b10": billing_truth(50.29, "$50.30"),
    "b11": billing_truth(46.49, "$46.50"),
    "trace": {"session_id": "sesn_01H2s8YTVacet2qKxHSXHbNA", "session_title": "usingapi T07 A", "status": "Idle",
              "agent": "usingapi-t07-bugfixer", "duration": "6m 50s", "cost_usd": 0.13, "budget_usd": 1.00,
              "input_tokens": "20", "output_tokens": "1.3K", "cache_read": "43.8K", "cache_write": "19.7K",
              "active_time": "17s", "created": "Sat, Dec 5, 17:17:33", "bugs_fixed": 4,
              "functions_fixed": ["mean", "median", "mode"]},
}
DECK = {
    "spent": "$49.71", "left": "$50.29", "deadline": "Dec 23, 2026",
    "trials": [["01 Sign-in", "Works", "$0.01"], ["02 claude -p", "On credit", "$0.05–0.07"],
               ["03 Lean flags", "Less context", "39–50% off"], ["04 Batch", "50% off", "$0.16"],
               ["05 Review", "106 findings", "$35.31"], ["06 Fix pilot", "Test-first", "$1.30"],
               ["07 Managed", "Hosted", "$0.065/fix"], ["08 Agent SDK", "Custom", "$0.0015 Haiku"],
               ["09 Model ladder", "13 tasks", "$9.42"], ["10 Web research", "41 tools", "$2.40"]],
    "bug_fix_costs": [["claude -p, default", "$0.05–0.07"], ["claude -p, lean flags", "≈$0.03–0.04"],
                      ["Managed Agents", "$0.065"], ["Agent SDK, Opus", "$0.055"], ["Agent SDK, Haiku", "$0.0015"]],
    "job_choices": [["Spec-driven code", "Haiku 5.5, low effort"], ["Code review", "Opus 5.5, high effort"],
                    ["Bulk read-only", "Batch API"], ["Repeated context", "Prompt caching"],
                    ["Web research", "Several Haiku runs"]],
}
TRUTH["deck-text"] = TRUTH["deck-scan"] = DECK

CSV = ROOT / "11-code-exec-skills/data/api-runs.csv"
TABLE_COLS = ["config", "task", "rep", "input_tokens", "output_tokens", "latency_s", "cost_usd", "score"]


def csv_rows():
    import csv
    return [r for r in csv.DictReader(CSV.open()) if r["trial"] == "09-model-ladder"]


def chart_truth():
    """Mean latency per config of trial 09, in the order of the bars."""
    by = {}
    for r in csv_rows():
        by.setdefault(r["config"], []).append(float(r["latency_s"]))
    return {k: round(sum(v) / len(v), 1) for k, v in sorted(by.items())}


def table_truth():
    """The first 36 rows of trial 09, sorted by config and task, the 8 columns shown in the image."""
    rows = sorted(csv_rows(), key=lambda r: (r["config"], r["task"], r["rep"]))[:36]
    return [[r[c] for c in TABLE_COLS] for r in rows]

def late_truth():
    TRUTH["chart"] = {"bars": [[k, v] for k, v in chart_truth().items()]}
    TRUTH["table"] = {"rows": table_truth()}


# --- schemas -------------------------------------------------------------------------------------------------------
def nullable(t):
    return {"anyOf": [t, {"type": "null"}]}


def obj(props):
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


S, N, I, B = {"type": "string"}, {"type": "number"}, {"type": "integer"}, {"type": "boolean"}
BILLING_SCHEMA = obj({
    "credit_balance": nullable(N), "promotional_credit_available": nullable(N),
    "remaining_balance": nullable(N), "credit_granted": nullable(N), "header_badge": nullable(S),
    "expires_on": nullable(S), "date_granted": nullable(S), "applies_to": nullable({"type": "array", "items": S}),
    "payment_method_on_file": nullable(B)})
TRACE_SCHEMA = obj({
    "session_id": S, "session_title": S, "status": S, "agent": S, "duration": S, "cost_usd": N, "budget_usd": N,
    "input_tokens": S, "output_tokens": S, "cache_read": S, "cache_write": S, "active_time": S, "created": S,
    "bugs_fixed": I, "functions_fixed": {"type": "array", "items": S}})
ROW2, ROW3 = ({"type": "array", "items": {"type": "array", "items": S}},) * 2
DECK_SCHEMA = obj({"spent": S, "left": S, "deadline": S, "trials": ROW3, "bug_fix_costs": ROW2,
                   "job_choices": ROW2})

CHART_SCHEMA = obj({"bars": {"type": "array", "items": obj({"label": S, "value": N})}})
TABLE_SCHEMA = obj({"rows": {"type": "array", "items": {"type": "array", "items": S}}})
CHART_PROMPT = """This bar chart has no value labels. For every bar, left to right, give its x-axis label and its
height read off the y axis as precisely as you can (one decimal)."""
TABLE_PROMPT = """Transcribe every data row of this table, top to bottom, as arrays of the cell texts in column order.
Copy each cell exactly as printed (digits, decimal places, empty cells as ""). Leave out the header row."""
BILLING_PROMPT = """This is a screenshot of a billing page. Extract the fields of the schema exactly as shown.
Money amounts as plain numbers (46.49, not "$46.49"), except `header_badge`, the balance badge at the top right of the
page, copied as shown (e.g. "$12.34"). `applies_to` lists the products of the credit row in order. Dates and times
are copied as shown. `payment_method_on_file` is false if the page says there is none.
If a field is not visible in this screenshot, return null for it; never guess."""
TRACE_PROMPT = """This is a screenshot of an agent session page. Extract the fields of the schema.
Copy every string exactly as shown, character for character (IDs are case-sensitive; token counts as displayed,
e.g. "1.3K"). `cost_usd` and `budget_usd` are the session cost and its limit as numbers. `duration` is the session's
total time in the header; `active_time` is the one in the usage panel. `bugs_fixed` is how many bugs the agent's
answer lists, and `functions_fixed` the distinct function names those bugs are in, in the order first named."""
DECK_PROMPT = """This PDF is a 6-slide deck. Extract:
- `spent`, `left`, `deadline`: from the title slide's footer line, copied as shown (e.g. "$1.23", "Jan 1, 2026").
- `trials`: every row of the "Trials at a glance" table as [trial, result, cost], in order.
- `bug_fix_costs`: every bar of the "Same bug fix, five ways" chart as [way, cost label], in order.
- `job_choices`: every row of the "Model and mode by job" table as [job, use], in order.
Copy all text exactly as printed, including symbols such as $, %, ≈ and en dashes."""


def items():
    out = [(k, "image", DATA / f"{k}{pathlib.Path(p).suffix}", BILLING_PROMPT, BILLING_SCHEMA)
           for k, p in BILLING_SHOTS.items()]
    out.append(("trace", "image", DATA / "trace.jpg", TRACE_PROMPT, TRACE_SCHEMA))
    out.append(("chart", "image", DATA / "chart.png", CHART_PROMPT, CHART_SCHEMA))
    out.append(("table", "image", DATA / "table.png", TABLE_PROMPT, TABLE_SCHEMA))
    out.append(("deck-text", "pdf", DATA / "deck-text.pdf", DECK_PROMPT, DECK_SCHEMA))
    out.append(("deck-scan", "pdf", DATA / "deck-scan.pdf", DECK_PROMPT, DECK_SCHEMA))
    return out


def content(kind, path, prompt):
    data = base64.standard_b64encode(path.read_bytes()).decode()
    if kind == "pdf":
        block = {"type": "document", "source": {"type": "base64", "media_type": "application/pdf", "data": data}}
    else:
        mt = "image/png" if path.suffix == ".png" else "image/jpeg"
        block = {"type": "image", "source": {"type": "base64", "media_type": mt, "data": data}}
    return [{"role": "user", "content": [block, {"type": "text", "text": prompt}]}]


# --- commands ------------------------------------------------------------------------------------------------------
def prep():
    DATA.mkdir(exist_ok=True)
    for k, p in BILLING_SHOTS.items():
        shutil.copy(ROOT / p, DATA / f"{k}{pathlib.Path(p).suffix}")
    shutil.copy(ROOT / "07-managed-agents/screenshots/01-session-trace.jpg", DATA / "trace.jpg")
    deck = ROOT / "11-code-exec-skills/out/pptx-haiku-high/credit-research.pdf"
    shutil.copy(deck, DATA / "deck-text.pdf")
    with tempfile.TemporaryDirectory() as t:  # image-only copy: 150 dpi pages, no text layer
        subprocess.run(["pdftoppm", "-r", "150", "-jpeg", str(deck), f"{t}/p"], check=True)
        pages = sorted(pathlib.Path(t).glob("p-*.jpg"))
        subprocess.run(["img2pdf", "-o", str(DATA / "deck-scan.pdf"), *map(str, pages)], check=True)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    ct = chart_truth()
    fig, ax = plt.subplots(figsize=(9, 4.5), dpi=120)
    ax.bar(list(ct), list(ct.values()), color="#4878a8")
    ax.set_ylabel("mean latency (s)")
    ax.set_title("Trial 09: mean latency per config")
    ax.set_yticks(range(0, int(max(ct.values())) + 10, 10))
    ax.grid(axis="y", alpha=0.4)
    plt.xticks(rotation=30, ha="right")
    fig.tight_layout()
    fig.savefig(DATA / "chart.png")
    plt.close(fig)
    rows = table_truth()
    fig, ax = plt.subplots(figsize=(10, 9), dpi=110)
    ax.axis("off")
    t = ax.table(cellText=rows, colLabels=TABLE_COLS, loc="upper center", cellLoc="left")
    t.auto_set_font_size(False)
    t.set_fontsize(7.5)
    t.scale(1, 1.05)
    fig.tight_layout()
    fig.savefig(DATA / "table.png", bbox_inches="tight")
    plt.close(fig)
    for f in sorted(DATA.iterdir()):
        print(f.name, f.stat().st_size)


def client():
    import anthropic
    return anthropic.Anthropic(max_retries=4)


def tokens():
    c, out = client(), {}
    for key, kind, path, prompt, schema in items():
        out[key] = {}
        for model in PRICES:
            r = c.messages.count_tokens(model=model, messages=content(kind, path, prompt),
                                        output_config={"format": {"type": "json_schema", "schema": schema}})
            out[key][model] = r.input_tokens
        print(key, out[key])
    RAW.mkdir(exist_ok=True)
    (RAW / "tokens.json").write_text(json.dumps(out, indent=1))


def cost(model, u):
    pin, pout = PRICES[model]
    return (u["input_tokens"] * pin + u.get("cache_creation_input_tokens", 0) * pin * 1.25
            + u.get("cache_read_input_tokens", 0) * pin * 0.05 + u["output_tokens"] * pout) / 1e6


def run(config, rep):
    model, effort = CONFIGS[config]
    c, results = client(), []
    for key, kind, path, prompt, schema in items():
        t0 = time.time()
        r = c.messages.create(model=model, max_tokens=16000, messages=content(kind, path, prompt),
                              output_config={"effort": effort,
                                             "format": {"type": "json_schema", "schema": schema}})
        dt = time.time() - t0
        u = r.usage.model_dump(exclude_none=True)
        text = next((b.text for b in r.content if b.type == "text"), None)
        try:
            parsed = json.loads(text) if text else None
        except json.JSONDecodeError:
            parsed = None
        row = {"key": key, "model": model, "effort": effort, "stop_reason": r.stop_reason, "usage": u,
               "cost_usd": round(cost(model, u), 6), "latency_s": round(dt, 2), "output": parsed, "text": text}
        results.append(row)
        print(f"{key:10} {r.stop_reason:9} in={u['input_tokens']:6} out={u['output_tokens']:5} "
              f"${row['cost_usd']:.4f} {dt:5.1f}s")
    RAW.mkdir(exist_ok=True)
    (RAW / f"{config}-r{rep}.json").write_text(json.dumps(results, indent=1, ensure_ascii=False))
    print(f"total ${sum(x['cost_usd'] for x in results):.4f}")


# --- grading -------------------------------------------------------------------------------------------------------
def norm(v):
    if isinstance(v, str):
        return " ".join(v.replace("–", "-").replace("—", "-").lower().split())
    return v


def same(a, b):
    if a is None or b is None:
        return a is None and b is None
    if isinstance(b, float) or isinstance(a, float):
        return isinstance(a, (int, float)) and abs(a - b) < 0.005
    if isinstance(b, list):
        return isinstance(a, list) and len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    return norm(a) == norm(b)


def fields(key, out):
    """(checked, right, misses) for one item. Deck tables count one point per cell."""
    late_truth()
    truth = TRUTH[key]
    checked, right, misses = 0, 0, []
    if key == "chart":  # right when the label matches and the height is within 1.5 s (2.5% of the 60 s axis)
        got = [[b.get("label"), b.get("value")] for b in (out or {}).get("bars", [])]
        errs = []
        for i, (label, want) in enumerate(truth["bars"]):
            g = got[i] if i < len(got) else [None, None]
            checked += 1
            ok = norm(g[0]) == norm(label) and isinstance(g[1], (int, float)) and abs(g[1] - want) <= 1.5
            right += ok
            if isinstance(g[1], (int, float)):
                errs.append(abs(g[1] - want))
            if not ok:
                misses.append(f"bars[{i}]: {g!r} != {[label, want]!r}")
        if errs:
            misses.append(f"mean abs error {sum(errs) / len(errs):.2f} s")
        return checked, right, misses
    if key == "table":
        truth = {"rows": truth["rows"]}
    for f, want in truth.items():
        got = (out or {}).get(f)
        if (key.startswith("deck") or key == "table") and isinstance(want, list):
            for i, row in enumerate(want):
                g = got[i] if isinstance(got, list) and i < len(got) else None
                for j, cell in enumerate(row):
                    gc = g[j] if isinstance(g, list) and j < len(g) else None
                    checked += 1
                    if same(gc, cell):
                        right += 1
                    else:
                        misses.append(f"{f}[{i}][{j}]: {gc!r} != {cell!r}")
            continue
        checked += 1
        if same(got, want):
            right += 1
        else:
            misses.append(f"{f}: {got!r} != {want!r}")
    return checked, right, misses


def grade():
    summary = {}
    for f in sorted(RAW.glob("*-r*.json")):
        config, rep = f.stem.rsplit("-r", 1)
        rows = json.loads(f.read_text())
        print(f"\n== {f.stem}")
        groups = {}
        for row in rows:
            ch, ok, misses = fields(row["key"], row["output"])
            g = "billing" if row["key"].startswith("b") else row["key"]
            acc = groups.setdefault(g, [0, 0, 0.0, 0, 0, 0.0])
            acc[0] += ch; acc[1] += ok; acc[2] += row["cost_usd"]
            acc[3] += row["usage"]["input_tokens"]; acc[4] += row["usage"]["output_tokens"]; acc[5] += row["latency_s"]
            for m in misses:
                print(f"  {row['key']}: {m}")
        for g, (ch, ok, c, ti, to, lat) in groups.items():
            print(f"  {g:10} {ok}/{ch}  in={ti} out={to} ${c:.4f} {lat:.1f}s")
            summary.setdefault(config, {}).setdefault(g, []).append(
                {"rep": rep, "right": ok, "checked": ch, "cost": round(c, 5), "in": ti, "out": to,
                 "latency": round(lat, 1)})
    (RAW / "grades.json").write_text(json.dumps(summary, indent=1))


if __name__ == "__main__":
    cmd, *args = sys.argv[1:] or ["grade"]
    {"prep": prep, "tokens": tokens, "run": run, "grade": grade}[cmd](*args)
