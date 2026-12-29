#!/usr/bin/env python3
"""Trial 04: the same 40-request job, run as normal calls (sync) and through the Batch API.

Usage:
  job.py build              -> raw/requests.jsonl (40 requests, identical for both runs)
  job.py sync [workers]     -> raw/sync.jsonl     (one line per request: latency, usage)
  job.py batch-submit       -> raw/batch-created.json
  job.py batch-poll         -> raw/batch-poll.jsonl, then raw/batch-results.jsonl
  job.py report             -> cost and timing table from both runs

All API calls go through `ant --profile maxcredits` (the Max credits org).
"""
import json, subprocess, sys, time, pathlib, concurrent.futures as cf
from datetime import datetime, timezone

HERE = pathlib.Path(__file__).resolve().parent
RAW = HERE / "raw-5.6"  # the 5.5 round is in raw/
STDLIB = pathlib.Path("/usr/lib/python3.12")
MODEL = "claude-sonnet-5-6"
PRICE_IN, PRICE_OUT = 2.00, 10.00  # $ per 1M tokens, list
N = 40
SYSTEM = "You review Python source files. Answer in plain text, at most 120 words."
ASK = ("In at most 120 words: what does this module do, and name one edge case or bug risk "
       "a reviewer should check, with the function it is in.")


def ant(args, body=None):
    p = subprocess.run(["ant", "--profile", "maxcredits", *args, "--format", "json"],
                       input=json.dumps(body) if body is not None else None,
                       capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(p.stderr.strip() or p.stdout.strip())
    return json.loads(p.stdout)


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def build():
    RAW.mkdir(exist_ok=True)
    files = sorted(f for f in STDLIB.glob("*.py") if 2048 < f.stat().st_size < 10240)[:N]
    with open(RAW / "requests.jsonl", "w") as out:
        for f in files:
            params = {
                "model": MODEL, "max_tokens": 2048, "system": SYSTEM,
                "output_config": {"effort": "low"},
                "messages": [{"role": "user",
                              "content": f"Module `{f.name}`:\n\n```python\n{f.read_text()}\n```\n\n{ASK}"}],
            }
            out.write(json.dumps({"custom_id": f.stem.strip("_") or f.stem, "params": params}) + "\n")
    print(f"{len(files)} requests -> raw/requests.jsonl")


def load_requests():
    return [json.loads(l) for l in open(RAW / "requests.jsonl")]


def sync(workers=4):
    reqs = load_requests()

    def one(r):
        t0 = time.monotonic()
        msg = ant(["messages", "create"], r["params"])
        return {"custom_id": r["custom_id"], "latency_s": round(time.monotonic() - t0, 2),
                "stop_reason": msg["stop_reason"], "usage": msg["usage"],
                "text": "".join(b.get("text", "") for b in msg["content"] if b["type"] == "text")}

    t0, started = time.monotonic(), now()
    with cf.ThreadPoolExecutor(workers) as ex, open(RAW / "sync.jsonl", "w") as out:
        for res in ex.map(one, reqs):
            out.write(json.dumps(res) + "\n"); out.flush()
            print(res["custom_id"], res["latency_s"], res["usage"]["output_tokens"], flush=True)
    meta = {"started": started, "ended": now(), "wall_s": round(time.monotonic() - t0, 1), "workers": workers}
    (RAW / "sync-meta.json").write_text(json.dumps(meta, indent=2))
    print(meta)


def batch_submit():
    body = {"requests": load_requests()}
    created = ant(["messages:batches", "create"], body)
    created["_submitted_local"] = now()
    (RAW / "batch-created.json").write_text(json.dumps(created, indent=2))
    print(created["id"], created["processing_status"], created["request_counts"])


def batch_poll(every=30):
    bid = json.loads((RAW / "batch-created.json").read_text())["id"]
    with open(RAW / "batch-poll.jsonl", "a") as log:
        while True:
            b = ant(["messages:batches", "retrieve", "--message-batch-id", bid])
            log.write(json.dumps({"at": now(), "status": b["processing_status"],
                                  "counts": b["request_counts"]}) + "\n"); log.flush()
            print(now(), b["processing_status"], b["request_counts"], flush=True)
            if b["processing_status"] == "ended":
                break
            time.sleep(every)
    (RAW / "batch-ended.json").write_text(json.dumps(b, indent=2))
    p = subprocess.run(["ant", "--profile", "maxcredits", "messages:batches", "results",
                        "--message-batch-id", bid, "--format", "jsonl"],
                       capture_output=True, text=True, check=True)
    (RAW / "batch-results.jsonl").write_text(p.stdout)
    print("results:", len(p.stdout.splitlines()), "lines")


def cost(u, factor=1.0):
    return factor * (u["input_tokens"] * PRICE_IN + u["output_tokens"] * PRICE_OUT) / 1e6


def report():
    sync_rows = [json.loads(l) for l in open(RAW / "sync.jsonl")]
    sm = json.loads((RAW / "sync-meta.json").read_text())
    res = [json.loads(l) for l in open(RAW / "batch-results.jsonl")]
    ok = [r for r in res if r["result"]["type"] == "succeeded"]
    created = json.loads((RAW / "batch-created.json").read_text())
    ended = json.loads((RAW / "batch-ended.json").read_text())

    def tot(us):
        return {k: sum(u[k] for u in us) for k in ("input_tokens", "output_tokens")}

    su, bu = tot([r["usage"] for r in sync_rows]), tot([r["result"]["message"]["usage"] for r in ok])
    t_created = datetime.fromisoformat(created["created_at"].replace("Z", "+00:00"))
    t_ended = datetime.fromisoformat(ended["ended_at"].replace("Z", "+00:00"))
    lat = sorted(r["latency_s"] for r in sync_rows)
    print(f"sync : {len(sync_rows)} ok, in {su['input_tokens']}, out {su['output_tokens']}, "
          f"list ${cost(su):.4f}, wall {sm['wall_s']}s ({sm['workers']} workers), "
          f"latency median {lat[len(lat)//2]}s max {lat[-1]}s")
    print(f"batch: {len(ok)}/{len(res)} ok, in {bu['input_tokens']}, out {bu['output_tokens']}, "
          f"list ${cost(bu):.4f}, at 50% ${cost(bu, .5):.4f}, "
          f"turnaround {(t_ended - t_created).total_seconds():.0f}s")


if __name__ == "__main__":
    cmd = sys.argv[1]
    {"build": build, "batch-submit": batch_submit, "batch-poll": batch_poll, "report": report,
     "sync": lambda: sync(int(sys.argv[2]) if len(sys.argv) > 2 else 4)}[cmd]()
