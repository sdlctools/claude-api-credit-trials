#!/usr/bin/env python3
"""Merge both models' findings into one list (one Opus 5.5 request, sent as a batch).

  merge.py submit   -> raw/merge-created.json
  merge.py poll     -> raw/merge-result.json, out/merged.json
"""
import json, pathlib, sys, time, re
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import review as R

ASK = """Below are the findings of two independent reviewers (models opus-5-5 and fable-5-2) of the Python project \
dream-cli, each reviewing the same 9 areas (A1 reading sessions, A2 grounding and memory format, A3 dream run / lock / \
apply, A4 archive / init / scan / collect, A5 CLI and terminal front end, A6 safety across the package, A7 follow-up of \
the previous review, A8 tests, A9 docs / packaging / CI). Areas overlap, so the same problem is often reported several \
times, by one or both models.

Merge them into one list:
- One merged finding per distinct problem. Two findings are the same problem when fixing one fixes the other.
- Keep the most precise locations, failure scenario and verify step of the merged sources; don't invent new facts.
- severity: the highest a source gave, unless the sources disagree and the lower one explains why; then say so in \
"notes".
- Order: high first, then medium, then low; within a severity, safety and bug before the rest.
- Keep every source id in "sources" (e.g. "opus-5-5:A6-1"), and list which models found it in "models".

Return only a JSON array in a ```json fenced block, each object with exactly these keys:
{"mid": "M<n>", "title", "severity", "category", "locations": [...], "description", "failure_scenario", \
"suggested_fix", "verify", "prior_review", "sources": [...], "models": [...], "notes"}

The findings:
"""


def submit():
    findings = json.loads((R.OUT / "findings.json").read_text())
    keep = ["model", "id", "title", "severity", "category", "locations", "description", "failure_scenario",
            "suggested_fix", "verify", "prior_review", "confidence"]
    compact = [{k: f.get(k) for k in keep} for f in findings]
    params = {"model": "claude-opus-5-5", "max_tokens": 128000, "output_config": {"effort": "high"},
              "messages": [{"role": "user", "content": ASK + json.dumps(compact, ensure_ascii=False)}]}
    c = R.ant(["messages:batches", "create"], {"requests": [{"custom_id": "merge", "params": params}]})
    (R.RAW / "merge-created.json").write_text(json.dumps(c, indent=2))
    print(c["id"], len(compact), "findings in")


def poll():
    bid = json.loads((R.RAW / "merge-created.json").read_text())["id"]
    while (b := R.ant(["messages:batches", "retrieve", "--message-batch-id", bid]))["processing_status"] != "ended":
        print(R.now(), b["request_counts"], flush=True); time.sleep(60)
    r = json.loads(R.ant(["messages:batches", "results", "--message-batch-id", bid], fmt="jsonl").splitlines()[0])
    (R.RAW / "merge-result.json").write_text(json.dumps(r, indent=1))
    m = r["result"]["message"]
    text = "".join(x.get("text", "") for x in m["content"] if x["type"] == "text")
    merged = json.loads(re.search(r"```json\s*(\[.*\])\s*```", text, re.S).group(1))
    (R.OUT / "merged.json").write_text(json.dumps(merged, indent=1, ensure_ascii=False))
    u = m["usage"]
    print(m["stop_reason"], len(merged), "merged;", "in", u["input_tokens"], "out", u["output_tokens"],
          f"cost ${R.cost_of('claude-opus-5-5', u, R.BATCH):.3f}")


if __name__ == "__main__":
    {"submit": submit, "poll": poll}[sys.argv[1]]()
