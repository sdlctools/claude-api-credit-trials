#!/usr/bin/env python3
"""Trial 05: a full code review of dream-cli, run as one Batch API job on two models.

Every request shares one long prefix (the rules, the docs, the whole `dream/` package, with line numbers), cached
with a 1-hour TTL and warmed once per model by a `max_tokens: 0` call; only the last block (the area to review)
differs. 9 areas x 2 models = 18 requests in one batch.

Usage:
  review.py build             -> raw/requests.jsonl, raw/prefix.txt
  review.py prewarm           -> raw/prewarm-<model>.json (one sync max_tokens:0 call per model)
  review.py submit            -> raw/batch-created.json
  review.py poll              -> raw/batch-poll.jsonl, raw/batch-ended.json, raw/batch-results.jsonl
  review.py collect           -> out/<model>/<area>.md and out/findings.json
  review.py report            -> tokens and cost per request and per model

All calls go through `ant --profile maxcredits` (the Max credits org).
"""
import json, os, subprocess, sys, time, pathlib, re, tempfile
from datetime import datetime, timezone

HERE = pathlib.Path(__file__).resolve().parent
RAW, OUT = HERE / "raw-5.6", HERE / "out-5.6"  # the 5.5 round: raw/, out/
REPO = pathlib.Path.home() / "projects/dream-cli"
REF = "1f24ef6"  # development, 2026-11-28 (after the first review's plan)

MODELS = {  # $ per 1M tokens: input, output, 1h cache write, cache read
    "claude-opus-5-6": dict(effort="high", inp=4.0, out=20.0, w1h=8.0, read=0.20),
}
KEPT = HERE / "out/findings.json"  # Fable 5.2 is unchanged: its findings of the first round are reused
BATCH = 0.5
# TAG=redo switches the batch files to raw/redo-*.json(l): a second batch beside the first.
TAG = os.environ.get("TAG", "batch")
MAX_TOKENS = 128000  # 48K cut off 8 of 9 Fable answers in the first round

PREFIX_FILES = ["CLAUDE.md", "README.md", "pyproject.toml", "dream.sh",
                "docs/design.md", "docs/safety.md", "docs/integrity.md", "docs/collecting.md",
                "docs/roadmap.md", "docs/measurements.md", "docs/releasing.md", "docs/next.md",
                "docs/review.md"]  # then every file under dream/

SYSTEM = """You are a senior Python reviewer doing a full code review of dream-cli before it is used in real projects.

The user message starts with a snapshot of the repository at commit {ref}: its rules (CLAUDE.md), its docs \
(the design, the safety study and the integrity decision, the roadmap, the handoff in docs/next.md, and \
docs/review.md: a previous architectural review of 2026-11-28 whose plan was then carried out), and the whole \
package dream/. Every file is shown with line numbers as `<n>| <line>`. The tests are not in the snapshot; one \
request gets them.

Each request asks you to review one area, named at the end. In that area, look for:
- correctness bugs, races, wrong edge cases, error handling that hides failures;
- broken project rules (CLAUDE.md) and broken safety promises (docs/safety.md, docs/integrity.md): writes outside \
the allowed places, transcripts not treated as untrusted data, secrets that leak, memory written without the \
human's tick;
- fragile contracts between modules, and leftovers of the refactor that followed the previous review: concepts \
still defined twice, dead code, half-moved responsibilities, code that contradicts the design;
- performance only where it is real for this tool (thousands of sessions, large transcripts).

Rules for findings:
- Report only what you can tie to specific lines, with a concrete failure scenario: which input or state leads \
to which wrong result. No style nits, no naming preferences, no "consider adding tests" without a named gap.
- Prefer fewer solid findings over many guesses; say your confidence honestly.
- For each finding, say how to verify it without calling a model: a shell command or a short Python snippet run \
in a checkout with its .venv (pytest, `python -c`, or the `dream` CLI on a temp directory).
- If a finding is one that docs/review.md already reported, cite its section and say whether it is still open, \
partly fixed, or came back. Also say briefly when you checked a previous finding of your area and it is fixed.
- Something important outside your area: report it too, with category "outside-area".

Answer format: first a short assessment of the area (at most 6 sentences). Then all findings as one JSON array \
in a ```json fenced block, each object with exactly these keys:
{{"id": "<area id>-<n>", "title": "<one line>", "severity": "high|medium|low", "category": \
"bug|safety|rule|contract|refactor-leftover|performance|test-gap|docs|outside-area", "locations": \
["dream/x.py:123", ...], "description": "...", "failure_scenario": "...", "suggested_fix": "...", \
"confidence": "high|medium|low", "verify": "...", "prior_review": "<section and status, or null>"}}
After the JSON block, nothing else."""

AREAS = [
    ("A1", "Reading sessions: what a transcript record is",
     "dream/transcript.py, dream/records.py, dream/stream.py, dream/digest.py, dream/text.py",
     "Is every Claude Code record kind classified in exactly one place now (previous review §1.1, §2.1, §2.2)? "
     "Can unusual records (sidechains, compaction summaries, tool results with images, truncated or malformed "
     "lines, huge lines) crash the reader or be misclassified? Does the digest stay within its size limits, and "
     "does it keep transcript text clearly marked as data for the dream? Does stream.py always end with one event "
     "(§1.13), also on a crash or a killed claude?"),
    ("A2", "Grounding and the memory format",
     "dream/check.py, dream/notes.py, dream/memory.py, dream/fingerprints.py, dream/seen.py, dream/schema.json",
     "Can a candidate's evidence still be faked or trivially matched (§1.1, §1.7)? Do the checks and the memory "
     "agree on what a note may be (§1.11)? Is every file dream writes valid YAML frontmatter and within the fixed "
     "format in CLAUDE.md (MEMORY.md at most 200 lines, the fields, scripts/ with script_sha256)? Can two notes "
     "collide on a name or file? Are fingerprints stable and is a repeat across runs detected correctly?"),
    ("A3", "The dream run, the lock and apply",
     "dream/runs.py, dream/run.py, dream/dreamer.py, dream/review.py, dream/prompt.md, dream/files.py, "
     "dream/project.py, dream/paths.py",
     "Is every write to .dream/ under the one lock (§1.3)? Is apply really atomic and recoverable "
     "(applying.json, §1.12): what happens on a crash at each step, a second apply, a concurrent dream? Does a dream "
     "count in one step (§1.14)? Is the headless claude call really read-only (its flags, tools, permissions, "
     "environment), and what if claude is missing, hangs, or returns garbage? Is the prompt clear that transcripts "
     "are data, not instructions? Is the layout version handled (.dream/layout.json) without compatibility code?"),
    ("A4", "The archive, init, scan and collect",
     "dream/archive.py, dream/sessions.py, dream/folders.py, dream/scan.py, dream/config.py, dream/log.py, "
     "dream/status.py",
     "Does collect stay inside the ticked roots (§1.10) and never open a session to list it (dream init)? Are "
     "secrets redacted before anything is archived, and what slips through the redaction? Are the summaries beside "
     "archived sessions kept consistent with the session (stale summary after the session grows, partial writes)? "
     "Symlinks, worktrees, renamed or moved projects, two projects with the same name, very many sessions."),
    ("A5", "The command line and terminal front end",
     "dream/cli.py, dream/views.py, dream/report.py, dream/ask.py, dream/tui.py, dream/render.py, dream/terminal.py, "
     "dream/clock.py",
     "Does every command's --json output match what views.py draws (one source of the data)? Exit codes and errors: "
     "does a failure ever exit 0 or print a traceback? Are prompt_toolkit and rich imported only where CLAUDE.md "
     "allows, with the plain fallback really working? Can a tick in the UI select something other than what the "
     "human saw (index shifts, filtering, `apply --take`)? Is every 'now' from clock.py and every terminal check "
     "from terminal.py?"),
    ("A6", "Safety across the whole package",
     "the whole of dream/, against CLAUDE.md, docs/safety.md and docs/integrity.md",
     "Go through every place dream writes a file, runs a process, or passes transcript text to a model. Check each "
     "promise: never write ~/.claude or a directory's CLAUDE.md; outside .dream/ only ~/.config/dream/config.json "
     "and the archive; nothing becomes memory without the human's tick; the dream is read-only; transcripts are "
     "data (prompt injection from a transcript into the dream, into a note, into a kept script that later runs); "
     "secrets don't reach memory notes or the archive. Kept scripts deserve special care: what can make dream "
     "write or run a script the human didn't see?"),
    ("A7", "Follow-up of the previous review",
     "docs/review.md (2026-11-28) against the current code",
     "Go through docs/review.md section by section (§1.1-§1.14 bugs, §2 abstractions, §3 layering, §4 migrations, "
     "§5 performance, §6 heuristics, §7 smaller items, §7b tests, §8 docs). For each item say: fixed, partly fixed, "
     "still open, or not applicable now, with the lines that show it. Report as findings only the items that are "
     "not fully fixed, and any new problem a fix introduced. Put the per-item status table in the assessment "
     "before the JSON block (this area may use up to 40 lines for it)."),
    ("A8", "The tests",
     "tests/ (given below, after the snapshot), against the package",
     "Do the tests keep the CLAUDE.md test rules (no real settings or archive, no date or terminal dependence, no "
     "model calls, neutral fixtures)? Which important behaviours have no test: the lock and apply crash paths, "
     "redaction, the safety promises, the --json contracts, kept scripts? Which tests can pass while the code is "
     "wrong (assertions too weak, mocks that hide the real path)? Which are flaky (timing, ordering, filesystem)?"),
    ("A9", "Docs against code, packaging and CI",
     "docs/*.md, README.md, pyproject.toml, dream.sh, and .github/workflows (given below)",
     "Where do the design (§ sections the code cites), the README and the safety docs say something the code doesn't "
     "do, or the reverse? Does the wheel hold what it needs (prompt.md, schema.json) and nothing it shouldn't? Do "
     "the workflows run the checks CLAUDE.md lists, pin their actions, and keep release secrets safe? Does dream.sh "
     "work from any directory?"),
]


def git_show(path):
    return subprocess.run(["git", "-C", str(REPO), "show", f"{REF}:{path}"], capture_output=True, text=True,
                          check=True).stdout


def git_files(prefix):
    out = subprocess.run(["git", "-C", str(REPO), "ls-tree", "-r", "--name-only", REF, prefix],
                         capture_output=True, text=True, check=True).stdout
    return [f for f in out.splitlines() if f]


def numbered(path):
    lines = git_show(path).splitlines()
    body = "\n".join(f"{i:>4}| {l}" for i, l in enumerate(lines, 1))
    return f'<file path="{path}" lines="{len(lines)}">\n{body}\n</file>\n'


def build():
    RAW.mkdir(exist_ok=True)
    files = PREFIX_FILES + git_files("dream/")
    prefix = (f"# Snapshot of dream-cli at commit {REF}\n\n"
              + "".join(numbered(f) for f in files)
              + "\n# End of snapshot\n")
    (RAW / "prefix.txt").write_text(prefix)
    tests = [f for f in git_files("tests/") if not f.endswith(".jsonl")]
    extra = {"A8": "".join(numbered(f) for f in tests)
                   + "\n(tests/fixtures/rich.jsonl, 58 KB of neutralized transcript records, is left out.)\n",
             "A9": "".join(numbered(f) for f in git_files(".github/"))}
    n = 0
    with open(RAW / "requests.jsonl", "w") as out:
        for model, m in MODELS.items():
            for aid, title, scope, ask in AREAS:
                tail = ""
                if aid in extra:
                    tail = f"# Extra files for this area\n\n{extra[aid]}\n"
                question = (f"{tail}# Your area: {aid}, {title}\n\nScope: {scope}.\n\nQuestions to answer, "
                            f"beyond the general checklist:\n{ask}\n\nUse {aid}-1, {aid}-2, … as finding ids.")
                out.write(json.dumps({"custom_id": f"{model.replace('claude-', '')}--{aid}",
                                      "params": params(model, m, question)}) + "\n")
                n += 1
    print(f"{n} requests; prefix {len(prefix):,} chars, {len(files)} files; tests extra "
          f"{len(extra['A8']):,} chars")


def params(model, m, question, max_tokens=MAX_TOKENS):
    content = [{"type": "text", "text": (RAW / "prefix.txt").read_text(),
                "cache_control": {"type": "ephemeral", "ttl": "1h"}}]
    if question is not None:
        content.append({"type": "text", "text": question})
    return {"model": model, "max_tokens": max_tokens,
            "system": SYSTEM.format(ref=REF),
            "output_config": {"effort": m["effort"]},
            "messages": [{"role": "user", "content": content}]}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def ant(args, body=None, fmt="json"):
    # A large body piped through `input=` can reach ant after it has already looked at stdin and found it
    # empty ("Required flags not set"); a file on stdin is complete from the start.
    stdin = None
    if body is not None:
        stdin = tempfile.TemporaryFile("w+")
        json.dump(body, stdin); stdin.seek(0)
    p = subprocess.run(["ant", "--profile", "maxcredits", *args, "--format", fmt],
                       stdin=stdin if stdin else subprocess.DEVNULL, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(p.stderr.strip() or p.stdout.strip())
    return json.loads(p.stdout) if fmt == "json" else p.stdout


def prewarm():
    """One max_tokens:0 call per model writes the 1h cache entry the batch will read."""
    for model, m in MODELS.items():
        # The cached prefix ends at the snapshot block, so the warm-up sends that block alone.
        t0 = time.monotonic()
        msg = ant(["messages", "create"], params(model, m, None, max_tokens=0))
        rec = {"at": now(), "model": model, "seconds": round(time.monotonic() - t0, 1),
               "stop_reason": msg.get("stop_reason"), "usage": msg["usage"]}
        (RAW / f"prewarm-{model}.json").write_text(json.dumps(rec, indent=2))
        print(model, rec["seconds"], "s", json.dumps(msg["usage"]))


def submit():
    reqs = [json.loads(l) for l in open(RAW / "requests.jsonl")]
    if TAG == "redo":  # the Fable areas that ran out of output tokens, with room to finish
        done = {r["custom_id"] for r in results() if r["result"]["type"] == "succeeded"
                and r["result"]["message"]["stop_reason"] == "end_turn"}
        reqs = [r for r in reqs if r["custom_id"] not in done]
        for r in reqs:
            r["params"]["max_tokens"] = 128000
        print("redo:", [r["custom_id"] for r in reqs])
    created = ant(["messages:batches", "create"], {"requests": reqs})
    created["_submitted_local"] = now()
    (RAW / f"{TAG}-created.json").write_text(json.dumps(created, indent=2))
    print(created["id"], created["processing_status"], created["request_counts"])


def poll(every=60):
    bid = json.loads((RAW / f"{TAG}-created.json").read_text())["id"]
    with open(RAW / f"{TAG}-poll.jsonl", "a") as log:
        while True:
            b = ant(["messages:batches", "retrieve", "--message-batch-id", bid])
            log.write(json.dumps({"at": now(), "status": b["processing_status"], "counts": b["request_counts"]})
                      + "\n"); log.flush()
            print(now(), b["processing_status"], b["request_counts"], flush=True)
            if b["processing_status"] == "ended":
                break
            time.sleep(every)
    (RAW / f"{TAG}-ended.json").write_text(json.dumps(b, indent=2))
    (RAW / f"{TAG}-results.jsonl").write_text(
        ant(["messages:batches", "results", "--message-batch-id", bid], fmt="jsonl"))


def results(all_rows=False):
    """The first batch, then the redo batch overriding it by custom_id; all_rows=True keeps both (for cost)."""
    rows = []
    for tag in ("batch", "redo"):
        f = RAW / f"{tag}-results.jsonl"
        if f.exists():
            rows += [dict(json.loads(l), _tag=tag) for l in open(f) if l.strip()]
    if all_rows:
        return rows
    return list({r["custom_id"]: r for r in rows}.values())


def collect():
    all_findings, problems = [f for f in json.loads(KEPT.read_text()) if f["model"] == "fable-5-2"], []
    for r in results():
        model, aid = r["custom_id"].split("--")
        d = OUT / model; d.mkdir(parents=True, exist_ok=True)
        if r["result"]["type"] != "succeeded":
            problems.append((r["custom_id"], r["result"]["type"], r["result"].get("error"))); continue
        msg = r["result"]["message"]
        text = "".join(b.get("text", "") for b in msg["content"] if b["type"] == "text")
        (d / f"{aid}.md").write_text(text)
        if msg["stop_reason"] != "end_turn":
            problems.append((r["custom_id"], msg["stop_reason"], msg.get("stop_details")))
        m = re.search(r"```json\s*(\[.*\])\s*```", text, re.S)
        if not m:
            problems.append((r["custom_id"], "no json block", None)); continue
        try:
            for f in json.loads(m.group(1)):
                f["model"], f["area"] = model, aid
                all_findings.append(f)
        except json.JSONDecodeError as e:
            problems.append((r["custom_id"], "bad json", str(e)))
    (OUT / "findings.json").write_text(json.dumps(all_findings, indent=1, ensure_ascii=False))
    by = {}
    for f in all_findings:
        by.setdefault((f["model"], f["severity"]), 0); by[(f["model"], f["severity"])] += 1
    print(len(all_findings), "findings;", by)
    for p in problems:
        print("PROBLEM", p)


def cost_of(model, u, factor):
    m = MODELS[model]
    c1h = u.get("cache_creation", {}).get("ephemeral_1h_input_tokens", 0)
    c5m = u.get("cache_creation_input_tokens", 0) - c1h
    return factor * (u["input_tokens"] * m["inp"] + u["output_tokens"] * m["out"] + c1h * m["w1h"]
                     + c5m * m["inp"] * 1.25 + u.get("cache_read_input_tokens", 0) * m["read"]) / 1e6


def report():
    rows, tot = [], {}
    for model in MODELS:
        p = RAW / f"prewarm-{model}.json"
        if p.exists():
            u = json.loads(p.read_text())["usage"]
            c = cost_of(model, u, 1.0)
            rows.append(("prewarm", model, u["input_tokens"], u.get("cache_creation_input_tokens", 0),
                         u.get("cache_read_input_tokens", 0), u["output_tokens"], c))
            tot[model] = tot.get(model, 0) + c
    for r in results(all_rows=True):
        if r["result"]["type"] != "succeeded":
            continue
        model = "claude-" + r["custom_id"].split("--")[0]
        u = r["result"]["message"]["usage"]
        c = cost_of(model, u, BATCH)
        rows.append((r["_tag"] + ":" + r["custom_id"], r["result"]["message"]["stop_reason"], u["input_tokens"], u.get("cache_creation_input_tokens", 0),
                     u.get("cache_read_input_tokens", 0), u["output_tokens"], c))
        tot[model] = tot.get(model, 0) + c
    print(f"{'request':28} {'tier':9} {'input':>8} {'c.write':>8} {'c.read':>8} {'output':>7} {'cost':>7}")
    for row in rows:
        print(f"{row[0]:28} {str(row[1])[:9]:9} {row[2]:>8} {row[3]:>8} {row[4]:>8} {row[5]:>7} ${row[6]:.3f}")
    for m, c in tot.items():
        print(f"total {m}: ${c:.2f}")
    print(f"total: ${sum(tot.values()):.2f}")


if __name__ == "__main__":
    {"build": build, "prewarm": prewarm, "submit": submit, "poll": poll, "collect": collect,
     "report": report}[sys.argv[1]]()
