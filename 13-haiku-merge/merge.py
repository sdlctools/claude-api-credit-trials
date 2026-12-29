#!/usr/bin/env python3
"""Trial 13 (T20): several Haiku 5.5 high reviews merged, against one Opus 5.5 high review.

Usage (through run.sh, which puts the maxcredits profile on this one command):
  merge.py prep                        -> data/ (review B's sources at dream-cli ac85599), raw/runs/A/ (trial 09's runs)
  merge.py run <target> <config> <rep> -> raw/runs/<target>/<config>-r<rep>.json     (target B only; A is reused)
  merge.py merge <target> <merger>     -> raw/merges/<target>/<merger>.json          (merges every haiku-high run)
  merge.py judge                       -> raw/judgments.jsonl (every run and merge not judged yet)
  merge.py report                      -> tables on stdout

Calls go through trial 09's ladder.call (streaming, adaptive thinking, effort, structured output, same system prompt).
"""
import itertools, json, pathlib, shutil, subprocess, sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT, RAW, DATA = HERE.parent, HERE / "raw-5.6", HERE / "data"
RAW55 = HERE / "raw"  # the 5.5 round; its Haiku reviews and Haiku merges are reused as they are
L09 = ROOT / "09-model-ladder"
sys.path.insert(0, str(L09))

DREAM = pathlib.Path.home() / "projects/dream-cli"
COMMIT = "ac85599"  # the commit trial 05 reviewed
CONFIGS = {"haiku-high": ("claude-haiku-5-5", "high"), "opus-high": ("claude-opus-5-6", "high"),
           "sonnet-low": ("claude-sonnet-5-6", "low"), "sonnet-high": ("claude-sonnet-5-6", "high"),
           "opus-medium": ("claude-opus-5-6", "medium")}
MERGERS = {"haiku-high": ("claude-haiku-5-5", "high"), "opus-medium": ("claude-opus-5-6", "medium")}
JUDGE = ("claude-opus-5-5", "medium")  # the same judge in both rounds, so the scores compare


def numbered(text):
    return "\n".join(f"{i:3d}  {l}" for i, l in enumerate(text.splitlines(), 1))


# ------------------------------------------------------------------------------------------------ review B
CONTEXT_B = """Review `dream/check.py` and `dream/memory.py` from dream-cli. dream reads Claude Code session transcripts
(JSONL, one record per line: the human's prompts, the assistant's text, tool calls and tool output), asks a model
("the dream") to propose memory notes, each with evidence quoted from the transcripts, and checks what it returns
(check.py). It writes proposal.md, where the human ticks candidates (a line per candidate); `dream apply` then writes
exactly the ticked candidates into the project's memory folder `.dream/memory/` (memory.py). A note may keep a
script copied from a transcript's tool input, written to `scripts/<name>.<ext>`. `dream status` later flags memory
files changed outside dream by comparing hashes. The index MEMORY.md (one line per note, with its description) is
loaded into every Claude Code session through an @-import in CLAUDE.md. Transcripts can hold hostile text (web pages,
READMEs read by tools), so these checks are a security boundary: nothing may become memory without the human's
tick, and what the human reviews must be what is written.

Report the bugs and design flaws that matter (correctness, security, data integrity), most important first, at most
12. For each give the file, the function, a line number in that file, and what goes wrong."""

KEY_B = [
    "M2: candidate_hash (check.py) covers the action and the note's JSON but not Candidate.script_text, the script "
    "apply actually writes; nothing compares script_sha256(script_text) with note.script_sha256, so a script text "
    "edited in result.json is written as if ticked.",
    "M14: ground() gives support 'repeated', which is in TICKABLE (ticked by default), whenever valid evidence spans "
    "two sessions, whatever its signal: tool output or assistant text alone (e.g. a hostile page quoted in two "
    "sessions) makes a candidate ticked by default.",
    "M15: quote_problem checks only the longest piece of a quote split at ellipses, and only its first QUOTE_CHARS "
    "(80) characters, but check_evidence keeps up to 600 characters marked valid and shown with a check mark; the "
    "rest of the quote is unverified model text.",
    "M16: a kept script's text (copied from the transcript's tool input) skips clean()/control-character stripping "
    "(only has_secret runs), so escape sequences or bidi overrides reach proposal.md and the memory files.",
    "M17: validate() runs the secret check and the 'reads like an order' patterns only over description, body, why "
    "and expires_when; scope and recheck_when, which render_note writes into the note, are unchecked (and scope's "
    "whitespace isn't collapsed, so a tab then '#' turns into a comment).",
    "M21: a note's description goes as-is into its MEMORY.md index line and validate doesn't refuse @path tokens; as "
    "MEMORY.md is @-imported by CLAUDE.md, a description can make every session import an arbitrary file.",
    "M29: candidates are validated one at a time (change_problem applies each alone to the memory), but limits add up "
    "across changes (index lines, number of files, total bytes), so a ticked set can pass every check and still be "
    "refused as a whole by apply.",
    "M31: script_sha256 is computed over the script text as copied (CRLF or lone CR kept), but read_dir reads files "
    "in text mode with universal newlines, so a script with CR line endings never matches its hash and is flagged "
    "'changed outside dream' from the moment it is applied.",
    "M32: multi-line model or transcript text (scope, quotes, reasons, findings, notes) is written unescaped into "
    "proposal.md, which ticks()/set_ticks parse line by line, so a newline can forge a candidate line or break the "
    "parse and make apply and review refuse the run.",
]
SCHEMA_B = {"type": "object", "additionalProperties": False, "required": ["bugs"], "properties": {"bugs": {
    "type": "array", "items": {"type": "object", "additionalProperties": False,
                               "required": ["file", "function", "line", "problem"],
                               "properties": {"file": {"type": "string"}, "function": {"type": "string"},
                                              "line": {"type": "integer"}, "problem": {"type": "string"}}}}}}


def source_b():
    return {f: (DATA / pathlib.Path(f).name).read_text() for f in ("dream/check.py", "dream/memory.py")}


def prompt_b():
    parts = [CONTEXT_B]
    for f, text in source_b().items():
        parts.append(f"{f}:\n```python\n{numbered(text)}\n```")
    return "\n\n".join(parts)


def targets():
    import tasks
    return {
        "A": {"prompt": tasks.REVIEW, "key": tasks.REVIEW_KEY, "schema": tasks.BUGHUNT_SCHEMA},
        "B": {"prompt": prompt_b(), "key": KEY_B, "schema": SCHEMA_B},
    }


# ------------------------------------------------------------------------------------------------ commands
def prep():
    DATA.mkdir(exist_ok=True)
    for f in ("dream/check.py", "dream/memory.py"):
        text = subprocess.run(["git", "-C", str(DREAM), "show", f"{COMMIT}:{f}"], capture_output=True, text=True,
                              check=True).stdout
        (DATA / pathlib.Path(f).name).write_text(text)
    a = RAW / "runs" / "A"
    a.mkdir(parents=True, exist_ok=True)
    for cfg in ("opus-high", "sonnet-low"):
        for f in sorted((L09 / "raw-5.6/runs" / cfg).glob("review-real-r*.json")):
            shutil.copy(f, a / f"{cfg}-{f.stem.split('-')[-1]}.json")
    print(sorted(p.name for p in a.iterdir()))


def ladder():
    import ladder as L
    L.MAX_TOKENS = 64000  # trial 09's 32K cut off a Haiku high review of B mid-answer (raw/capped/)
    return L


def run(target, config, rep):
    assert target == "B", "review A reuses trial 09's runs"
    out = RAW / "runs" / target / f"{config}-r{rep}.json"
    if out.exists():
        print("exists", out.name)
        return
    t = targets()[target]
    r = ladder().call(*CONFIGS[config], t["prompt"], t["schema"])
    r.update(config=config, target=target, rep=int(rep))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(r, indent=1))
    print(f"{target} {config} r{rep} {r['stop_reason']} in {r['usage']['input_tokens']} out "
          f"{r['usage']['output_tokens']} {r['latency_s']}s ${r['cost_usd']:.4f}")


MERGE = """Below are {n} independent reviews of the same code, made by the same reviewer in separate runs, followed by
the code. Merge them into one list for an engineer who will fix the findings:
- one item per distinct problem: reports of the same cause in the same place are one item;
- read the code for every item and drop any that is not a real problem; keep real ones even if only one review has
  them, since a single review often catches what the others miss;
- for each item give the file, the function, a line number, what goes wrong (keep the clearest, most specific
  wording, from any review), and `runs`: how many of the {n} reviews reported it;
- most important first, and no limit on the count.

{reviews}

The code under review, as given to the reviewers:

{prompt}"""
MERGE_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["bugs"], "properties": {"bugs": {
    "type": "array", "items": {"type": "object", "additionalProperties": False,
                               "required": ["file", "function", "line", "problem", "runs"],
                               "properties": {"file": {"type": "string"}, "function": {"type": "string"},
                                              "line": {"type": "integer"}, "problem": {"type": "string"},
                                              "runs": {"type": "integer"}}}}}}


def haiku_runs(target):
    return sorted((RAW55 / "runs" / target).glob("haiku-high-r*.json"))


def merge(target, merger):
    out = RAW / "merges" / target / f"{merger}.json"
    if out.exists():
        print("exists", out)
        return
    runs = haiku_runs(target)
    reviews = "\n\n".join(f"Review {i}:\n{json.loads(f.read_text())['text']}" for i, f in enumerate(runs, 1))
    t = targets()[target]
    prompt = MERGE.format(n=len(runs), reviews=reviews, prompt=t["prompt"])
    r = ladder().call(*MERGERS[merger], prompt, MERGE_SCHEMA)
    r.update(target=target, merger=merger, merged=[f.name for f in runs])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(r, indent=1))
    print(f"merge {target} {merger}: {r['stop_reason']} in {r['usage']['input_tokens']} out "
          f"{r['usage']['output_tokens']} {r['latency_s']}s ${r['cost_usd']:.4f}, "
          f"{len(json.loads(r['text'])['bugs'])} items")


JUDGE_PROMPT = """You grade a code review against an answer key of verified findings about the same code.

Answer key, {n} findings:
{key}

The review to grade (JSON, a list of reported items):
{review}

Return `found`: {n} booleans, one per key finding, true only if some item in the review names that finding's actual
cause: the same place (function or area) and the same problem. A different complaint about the same function, or a
vague one that would not lead an engineer to that problem, does not count. Return `matched_items`: how many review
items match at least one key finding, and `items`: how many items the review has. Keep `notes` to one or two
sentences naming any near miss."""
JUDGE_SCHEMA = {"type": "object", "additionalProperties": False,
                "required": ["found", "matched_items", "items", "notes"],
                "properties": {"found": {"type": "array", "items": {"type": "boolean"}},
                               "matched_items": {"type": "integer"}, "items": {"type": "integer"},
                               "notes": {"type": "string"}}}


def outputs():
    for f in [*sorted((RAW55 / "runs").glob("*/haiku-*.json")), *sorted((RAW / "runs").glob("*/*.json"))]:
        yield f"run/{f.parent.name}/{f.stem}", f.parent.name, f
    for f in [*sorted((RAW55 / "merges").glob("*/haiku-*.json")), *sorted((RAW / "merges").glob("*/*.json"))]:
        yield f"merge/{f.parent.name}/{f.stem}", f.parent.name, f


def rows(name):
    """Rows of the Haiku runs and merges from the 5.5 round, then this round's own."""
    old = [json.loads(l) for l in (RAW55 / name).open()]
    new = [json.loads(l) for l in (RAW / name).open()] if (RAW / name).exists() else []
    return [r for r in old if "/haiku-high" in r["id"]] + new


def judge():
    out = RAW / "judgments.jsonl"
    done = {r["id"] for r in rows("judgments.jsonl")}
    T, L = targets(), ladder()
    for oid, target, f in outputs():
        if oid in done:
            continue
        key = T[target]["key"]
        p = JUDGE_PROMPT.format(n=len(key), key="\n".join(f"{i}. {k}" for i, k in enumerate(key, 1)),
                                review=json.loads(f.read_text())["text"])
        r = L.call(*JUDGE, p, JUDGE_SCHEMA, system="You are a strict, fair grader.")
        j = json.loads(r["text"])
        row = {"id": oid, "found": j["found"][:len(key)], "matched_items": j["matched_items"], "items": j["items"],
               "notes": j["notes"], "judge_cost_usd": r["cost_usd"]}
        with out.open("a") as fh:
            fh.write(json.dumps(row) + "\n")
        print(f"{oid:32} {''.join('x' if b else '.' for b in row['found'])} items {row['items']} "
              f"matched {row['matched_items']} ${r['cost_usd']:.4f}")


EXT_PROMPT = """Below are the known findings about this code from an earlier, much larger review (ids M..), then a new
review's list of items. For every item of the new review, in order, say which known finding it reports (same cause,
same place), or "none" if it matches none of them. An item that is vaguer than a finding but would lead an engineer
to it counts as that finding.

Known findings:
{known}

The new review (JSON):
{review}

Return `items`: one entry per review item, in order, each with `mid` (a known id or "none")."""
EXT_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["items"], "properties": {"items": {
    "type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["mid"],
                               "properties": {"mid": {"type": "string"}}}}}}


def known_b():
    """Trial 05's findings touching check.py or memory.py: title plus the start of the description."""
    merged = json.loads((ROOT / "05-code-review/out/merged.json").read_text())
    rows = [x for x in merged if any(l.startswith(("dream/check.py", "dream/memory.py")) for l in x["locations"])]
    return rows, "\n".join(f"{x['mid']}: {x['title']}. {x['description'][:300]}" for x in rows)


def extjudge():
    out = RAW / "ext-judgments.jsonl"
    done = {r["id"] for r in rows("ext-judgments.jsonl")}
    _, known = known_b()
    L = ladder()
    for oid, target, f in outputs():
        if target != "B" or oid in done or not (oid.startswith("merge/") or "opus-high" in oid or "sonnet" in oid):
            continue
        r = L.call(*JUDGE, EXT_PROMPT.format(known=known, review=json.loads(f.read_text())["text"]), EXT_SCHEMA,
                   system="You are a strict, fair grader.")
        mids = [i["mid"] for i in json.loads(r["text"])["items"]]
        row = {"id": oid, "mids": mids, "judge_cost_usd": r["cost_usd"]}
        with out.open("a") as fh:
            fh.write(json.dumps(row) + "\n")
        key = {k.split(":")[0] for k in KEY_B}
        print(f"{oid:28} items {len(mids)}: key {sum(m in key for m in mids)}, other known "
              f"{sum(m not in key and m != 'none' for m in mids)}, none {mids.count('none')}, "
              f"distinct known {len(set(mids) - {'none'})}  ${r['cost_usd']:.4f}")


def report():
    J = {r["id"]: r for r in rows("judgments.jsonl")}
    for target in ("A", "B"):
        print(f"\n## Review {target}")
        cost = {}
        for oid, tg, f in outputs():
            if tg == target:
                cost[oid] = json.loads(f.read_text())["cost_usd"]
        for cfg in CONFIGS:
            ids = [i for i in J if i.startswith(f"run/{target}/{cfg}-")]
            if not ids:
                continue
            rec = [sum(J[i]["found"]) / len(J[i]["found"]) for i in ids]
            print(f"{cfg:11} single runs: {len(ids)}  recall {[round(x, 2) for x in rec]} mean {sum(rec) / len(rec):.2f}"
                  f"  mean cost ${sum(cost[i] for i in ids) / len(ids):.4f}  patterns "
                  f"{[''.join('x' if b else '.' for b in J[i]['found']) for i in ids]}")
        hk = [i for i in J if i.startswith(f"run/{target}/haiku-high-")]
        n = len(J[hk[0]]["found"])
        mean_cost = sum(cost[i] for i in hk) / len(hk)
        for k in range(1, len(hk) + 1):
            subs = list(itertools.combinations(hk, k))
            u = [sum(any(J[i]["found"][m] for i in s) for m in range(n)) / n for s in subs]
            full = sum(x == 1 for x in u) / len(u)
            print(f"  union of {k} Haiku runs: mean recall {sum(u) / len(u):.2f}, all found in {full:.0%} of "
                  f"{len(subs)} subsets, cost ${k * mean_cost:.4f}")
        for m in MERGERS:
            i = f"merge/{target}/{m}"
            if i in J:
                rc = sum(J[i]["found"]) / n
                print(f"  merged by {m:11}: recall {rc:.2f} {''.join('x' if b else '.' for b in J[i]['found'])} "
                      f"items {J[i]['items']} matched {J[i]['matched_items']}  merge ${cost[i]:.4f}, "
                      f"pipeline ${len(hk) * mean_cost + cost[i]:.4f}")
        print(f"  judge cost ${sum(J[i]['judge_cost_usd'] for i in J if i.split('/')[1] == target):.4f}")


if __name__ == "__main__":
    cmd, *args = sys.argv[1:] or ["report"]
    {"prep": prep, "run": run, "merge": merge, "judge": judge, "extjudge": extjudge, "report": report}[cmd](*args)
