#!/usr/bin/env python3
"""Trial 11 (T13): code execution, the Files API and Agent Skills on the credit.

Usage (through run.sh, which puts the maxcredits profile on this one command):
  skills.py upload                -> raw/files.json (file IDs of data/api-runs.csv and data/trials.md)
  skills.py run <job> <config>    -> raw/<job>-<config>.json, generated files in out/<job>-<config>/
  skills.py summary

Jobs: analyze (code execution only), xlsx (Anthropic xlsx skill), pptx (Anthropic pptx skill).
"""
import json, pathlib, sys, time

import anthropic

HERE = pathlib.Path(__file__).resolve().parent
RAW, OUT, DATA = HERE / "raw-5.6", HERE / "out-5.6", HERE / "data"  # the 5.5 round: raw/, out/

PRICES = {"claude-haiku-5-5": (0.10, 0.50), "claude-sonnet-5-6": (2.0, 10.0), "claude-opus-5-6": (4.0, 20.0)}
CACHE_READ = {"claude-haiku-5-5": 0.10, "claude-sonnet-5-6": 0.05, "claude-opus-5-6": 0.05}
CONFIGS = {"haiku-high": ("claude-haiku-5-5", "high"), "sonnet-high": ("claude-sonnet-5-6", "high"),
           "opus-medium": ("claude-opus-5-6", "medium")}
TOOL = {"type": "code_execution_20260521", "name": "code_execution"}

ANALYZE = """`api-runs.csv` (in your container) logs every API call of two trials: one row per run, with its trial,
config, model, effort, task, rep, token counts, searches, latency_s, cost_usd and score (0-1, empty when not graded).
Use code to answer exactly:

1. `cost_by_model`: total cost_usd per model, rounded to 4 decimals.
2. `best_review_config`: in trial 09-model-ladder, the config with the highest mean score on task review-real
   (ties: the cheaper mean cost wins), and `best_review_mean_cost`: its mean cost_usd on that task, rounded to 4.
3. `corr_output_latency`: Pearson correlation of output_tokens and latency_s over the 09-model-ladder rows, rounded to 3.
4. `web_share`: the share of the total cost_usd that comes from 10-web-research rows, rounded to 4.
5. `cheapest_per_point`: in 09-model-ladder, over graded rows only, the config with the lowest sum(cost_usd) / sum(score).

End with one line of JSON and nothing after it, with exactly these keys:
{"cost_by_model": {...}, "best_review_config": "...", "best_review_mean_cost": 0.0, "corr_output_latency": 0.0,
 "web_share": 0.0, "cheapest_per_point": "..."}"""

XLSX = """Build an Excel workbook from `api-runs.csv` (in your container) and save it as `/mnt/user-data/outputs/credit-runs.xlsx`
(or your skill's usual output folder). Three sheets, no more:

1. `Runs`: all rows as an Excel table with a header row, frozen panes and sensible number formats (cost in $ with
   4 decimals).
2. `By config`: one row per config of trial 09-model-ladder with runs, total cost, mean cost, mean score and mean
   latency. Every number must be an Excel formula over `Runs` (COUNTIFS / SUMIFS / AVERAGEIFS), not a pasted value.
   Add a chart of mean score (y) against mean cost (x) per config, or a bar chart of both if a scatter is not possible.
3. `Web`: the 10-web-research rows summarised: per config and task, cost, searches and latency, again as formulas.

Recalculate the workbook so the cached values are present, and check it has no formula errors."""

PPTX = """Make a 6-slide PowerPoint deck from `trials.md` (in your container) for a busy engineering manager: what
the research into spending a $100 API credit found, and what to use for which job. Save it as
`credit-research.pptx` in your skill's output folder.

Slides: 1 title; 2 the setup and the money (spent / left / deadline); 3 the trials at a glance (a compact table or
grid, not a wall of text); 4 cost of the same job across ways of running it; 5 which model and mode for which job;
6 what's next. Clean, consistent design; no slide with more than about 60 words; no overflowing text.

Then render the slides to images (one PNG per slide, or a PDF) with whatever the sandbox offers, look at them,
fix any layout problem you see, and save the final renders next to the deck."""

# The same deck, looking only at small files: viewing an image in the sandbox costs about one token per base64 character
# of the file (viewcost.py), so the size of the render decides the price of the job.
PPTX_SMALL = PPTX + """

Before you view any image, make a small copy of it and view only that: a JPEG at most 1000 px wide, under 40 KB
(check the size with stat). Never view a PNG. The final renders you save can stay full size."""

JOBS = {"analyze": (ANALYZE, "api-runs.csv", None), "xlsx": (XLSX, "api-runs.csv", "xlsx"),
        "pptx": (PPTX, "trials.md", "pptx"), "pptxsmall": (PPTX_SMALL, "trials.md", "pptx")}


def client():
    return anthropic.Anthropic(max_retries=4)


def upload():
    c = client()
    ids = {}
    for name, mime in (("api-runs.csv", "text/csv"), ("trials.md", "text/markdown")):
        f = c.files.upload(file=(name, (DATA / name).read_bytes(), mime))
        ids[name] = f.id
        print(name, f.id, f.size_bytes)
    RAW.mkdir(exist_ok=True)
    (RAW / "files.json").write_text(json.dumps(ids, indent=1))


def cost(model, u):
    pin, pout = PRICES[model]
    return (u.get("input_tokens", 0) * pin + u.get("output_tokens", 0) * pout
            + (u.get("cache_creation_input_tokens") or 0) * pin * 1.25
            + (u.get("cache_read_input_tokens") or 0) * pin * CACHE_READ[model]) / 1e6


def output_file_ids(content):
    """file_ids of files the sandbox created: they sit inside code execution result blocks."""
    found = []

    def walk(x, inside_result):
        if isinstance(x, dict):
            res = inside_result or str(x.get("type", "")).endswith("_tool_result")
            if res and "file_id" in x:
                found.append(x["file_id"])
            for v in x.values():
                walk(v, res)
        elif isinstance(x, list):
            for v in x:
                walk(v, inside_result)
    walk(content, False)
    return list(dict.fromkeys(found))


def run(job, cfg):
    model, effort = CONFIGS[cfg]
    prompt, fname, skill = JOBS[job]
    fid = json.loads((RAW / "files.json").read_text())[fname]
    c = client()
    messages = [{"role": "user", "content": [{"type": "text", "text": prompt},
                                             {"type": "container_upload", "file_id": fid}]}]
    container = {"skills": [{"type": "anthropic", "skill_id": skill, "version": "latest"}]} if skill else None
    params = dict(model=model, max_tokens=64000, output_config={"effort": effort}, tools=[TOOL],
                  cache_control={"type": "ephemeral"})
    responses = []
    t0 = time.monotonic()
    for _ in range(10):
        extra = {"container": container} if container else {}
        with c.messages.stream(messages=messages, **params, **extra) as s:
            msg = s.get_final_message()
        d = msg.model_dump(mode="json")
        responses.append(d)
        if d.get("container"):
            cid = d["container"]["id"]
            container = {"id": cid, **({"skills": container["skills"]} if container and container.get("skills") else {})}
        if msg.stop_reason != "pause_turn":
            break
        messages.append({"role": "assistant", "content": d["content"]})
    wall = time.monotonic() - t0

    tot = {k: 0 for k in ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens",
                          "code_execution_requests")}
    for d in responses:
        u = d["usage"]
        for k in list(tot)[:4]:
            tot[k] += u.get(k) or 0
        st = u.get("server_tool_use") or {}
        tot["code_execution_requests"] += st.get("code_execution_requests") or sum(
            1 for b in d["content"] if b["type"] == "server_tool_use")  # usage didn't report it in this trial
    files = []
    outdir = OUT / f"{job}-{cfg}"
    outdir.mkdir(parents=True, exist_ok=True)
    for fid_out in output_file_ids([d["content"] for d in responses]):
        try:
            meta = c.files.retrieve_metadata(fid_out)
            name = pathlib.Path(meta.filename).name  # never trust a path from the sandbox
            c.files.download(fid_out).write_to_file(outdir / name)
            files.append({"file_id": fid_out, "name": name, "bytes": meta.size_bytes})
        except anthropic.APIError as e:
            files.append({"file_id": fid_out, "error": repr(e)})
    text = "".join(b.get("text", "") for d in responses for b in d["content"] if b["type"] == "text")
    out = {"job": job, "config": cfg, "model": model, "effort": effort, "wall_s": round(wall, 1),
           "requests": len(responses), "stop_reason": responses[-1]["stop_reason"],
           "container": (responses[-1].get("container") or {}).get("id"), "usage": tot,
           "cost_usd": round(cost(model, tot), 5), "files": files, "text": text, "responses": responses}
    (RAW / f"{job}-{cfg}.json").write_text(json.dumps(out, indent=1))
    print(line(out))


def line(o):
    u = o["usage"]
    return (f"{o['job']:8} {o['config']:12} {o['stop_reason']:9} req {o['requests']} code {u['code_execution_requests']:3} "
            f"in {u['input_tokens']:6,} cw {u['cache_creation_input_tokens']:7,} cr {u['cache_read_input_tokens']:9,} "
            f"out {u['output_tokens']:6,} {o['wall_s']:6.1f}s ${o['cost_usd']:.4f}  files {[f.get('name') for f in o['files']]}")


def summary():
    for f in sorted(RAW.glob("*-*.json")):
        print(line(json.loads(f.read_text())))


def recover(job, cfg, src):
    """Copy a file the run saved outside $OUTPUT_DIR into it, in the same container, so it comes back as a file_id."""
    o = json.loads((RAW / f"{job}-{cfg}.json").read_text())
    c = client()
    skill = JOBS[job][2]
    msg = c.messages.create(
        model="claude-haiku-5-5", max_tokens=4000, output_config={"effort": "low"}, tools=[TOOL],
        container={"id": o["container"], **({"skills": [{"type": "anthropic", "skill_id": skill, "version": "latest"}]}
                                             if skill else {})},
        messages=[{"role": "user", "content": f"Run exactly: cp {src} \"$OUTPUT_DIR\"/ && ls -l \"$OUTPUT_DIR\". Reply 'done'."}])
    d = msg.model_dump(mode="json")
    rc = round(cost("claude-haiku-5-5", d["usage"]), 5)
    outdir = OUT / f"{job}-{cfg}"
    got = []
    for fid in output_file_ids(d["content"]):
        meta = c.files.retrieve_metadata(fid)
        name = pathlib.Path(meta.filename).name
        c.files.download(fid).write_to_file(outdir / name)
        got.append({"file_id": fid, "name": name, "bytes": meta.size_bytes})
    o["files"] += got
    o["recovery"] = {"cost_usd": rc, "usage": d["usage"], "files": got}
    (RAW / f"{job}-{cfg}.json").write_text(json.dumps(o, indent=1))
    print("recovered", got, f"${rc}")


if __name__ == "__main__":
    {"upload": lambda: upload(), "run": lambda: run(sys.argv[2], sys.argv[3]), "summary": lambda: summary(),
     "recover": lambda: recover(sys.argv[2], sys.argv[3], sys.argv[4])}[sys.argv[1]]()
