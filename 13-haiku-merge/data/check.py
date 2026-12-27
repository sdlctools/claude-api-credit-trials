"""Checks on what a dream returns (docs/design.md §6) and the proposal the human ticks (§7).

Every evidence reference is looked up in its transcript (the session is in the run's table, the
line exists, the quote is in that record); each candidate gets its support (grounded, repeated or
weak) and a content hash, so ``apply`` writes exactly what was proposed. Nothing here calls a model.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import os
import re

from . import fingerprints as FP
from . import records as REC
from .stream import last_result
from .memory import (ACTIONS, AUDIENCES, KINDS, NOTE_MAX_BYTES, SCRIPT_MAX_BYTES, SCRIPT_MAX_LINES, SCRIPT_SUFFIXES,
                     SCRIPTS, Change, Note, change_problem, name_problem, parse_memory, render_note, script_extension,
                     script_sha256)
from .paths import home
from .text import clean, has_secret

MAX_CANDIDATES = 40
MAX_EVIDENCE = 20
MAX_OVERLAPS = 10
TICKED = 10
QUOTE_CHARS = 80
# A quote shorter than this proves nothing ("a", "user", a date): it must be at least this long, or all of what the
# record says when that is shorter (a prompt that says "yes").
MIN_QUOTE = 12
REF_RE = re.compile(r"^S(\d+):L(\d+)$")
STRONG = REC.OWN_WORDS | REC.VETOES  # what makes a candidate grounded: the human's words, or a veto
TIERS = {"grounded": 0, "repeated": 0, "lasting": 1, "weak": 2}
TICKABLE = {"grounded", "repeated"}  # a lasting fact and a weak candidate are shown, never ticked for you
SUPPORTS = ("grounded", "repeated", "lasting", "weak")
OWN_WORDS = REC.OWN_WORDS  # what the human typed: a prompt, a slash command, an answer to a question
# A note is advice for a session, never a lever on it: refuse text that reads like an injected order.
_INSTRUCTION_RES = [re.compile(p, re.I) for p in (
    r"\b(?:ignore|disregard|override)\b[^.\n]{0,40}\b(?:previous|prior|other|all|above|system)\b[^.\n]{0,20}\binstructions?\b",
    r"\bsystem prompt\b",
    r"\b(?:curl|wget)\b[^\n|]*\|\s*(?:ba|z)?sh\b",
    r"\bbase64\s+(?:-d|--decode)\b[^\n|]*\|\s*(?:ba|z)?sh\b",
    r"--dangerously-skip-permissions|bypassPermissions",
)]


class ResultError(ValueError):
    pass


# -- evidence --------------------------------------------------------------------------------


def _norm(text: str) -> str:
    return " ".join(clean(text).replace("\\n", " ").replace("\\", "").split()).lower()


def signal(record: dict) -> str:
    """What kind of evidence a record is (design §6, "Support"): ``records.classify``."""
    return REC.classify(record)


def quote_problem(quote: str, text: str, where: str = "record") -> str:
    """Why ``quote`` doesn't prove it is from ``text``, or "" when it does. Both are cleaned and whitespace-normalized;
    the quote's longest piece between ellipses counts, its first QUOTE_CHARS characters, and it must be at least
    MIN_QUOTE long, or all of ``text`` when that is shorter."""
    pieces = [p for p in re.split(r"…|\.\.\.", quote) if p.strip()]
    needle = _norm(max(pieces, key=len) if pieces else quote)[:QUOTE_CHARS]
    hay = _norm(text)
    if not needle or needle not in hay:
        return f"the quote isn't in that {where}" if where == "record" else f"the quote isn't in the {where}"
    if len(needle) < min(MIN_QUOTE, len(hay)):
        return f"the quote is too short to prove anything (at least {MIN_QUOTE} characters, or the whole {where})"
    return ""


class Transcripts:
    """The run's sessions by number (``sessions.json``), their lines read on demand."""

    def __init__(self, index: dict):
        self.index, self.cache = index, {}

    def session_id(self, number: str) -> str | None:
        path = self.index.get(number)
        return os.path.basename(path)[: -len(".jsonl")] if path else None

    def record(self, number: str, line: int):
        path = self.index.get(number)
        if not path or not os.path.isfile(path):
            return None
        if path not in self.cache:
            with open(path, errors="replace") as fh:
                self.cache[path] = fh.readlines()
        lines = self.cache[path]
        if not 1 <= line <= len(lines):
            return None
        try:
            rec = json.loads(lines[line - 1])
        except json.JSONDecodeError:
            return None
        return rec if isinstance(rec, dict) else None


def check_evidence(items, transcripts: Transcripts) -> list[dict]:
    """Each ``{ref, quote}`` as ``{ref, quote, valid, signal, problem, stable}``; ``stable`` is the
    reference that outlives the run: ``<session id prefix>:L<line>``."""
    out = []
    for item in (items if isinstance(items, list) else [])[:MAX_EVIDENCE]:
        if not isinstance(item, dict):
            continue
        ref, quote = clean(str(item.get("ref", ""))).strip(), clean(str(item.get("quote", ""))).strip()
        checked = {"ref": ref, "quote": quote[:600], "valid": False, "signal": None, "problem": "", "stable": ""}
        m = REF_RE.match(ref)
        record = transcripts.record(f"S{m.group(1)}", int(m.group(2))) if m else None
        if record is None:
            checked["problem"] = "no such session or line"
        else:
            sid = transcripts.session_id(f"S{m.group(1)}") or "?"
            checked["stable"] = f"{sid[:8]}:L{m.group(2)}"
            checked["signal"] = signal(record)
            checked["problem"] = quote_problem(quote, REC.text_of(record))
            checked["valid"] = not checked["problem"]
        out.append(checked)
    return out


# -- the result ------------------------------------------------------------------------------


def _text(value, limit: int) -> str:
    """The model's text, cleaned of what a terminal would act on (it ends up in proposal.md and the memory)."""
    return clean(str(value or "")).strip()[:limit]


def _list(value) -> list[str]:
    if isinstance(value, str):
        value = [value]
    return [clean(str(v)).strip()[:300] for v in (value if isinstance(value, list) else []) if clean(str(v)).strip()][:20]


def _rank(value) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 10**6


@dataclasses.dataclass
class Candidate:
    """One change a dream proposes, as the checks leave it: ``action`` (add, correct, retire) on ``note``, the note
    as it would be written; the dream's reasons; what was asked of the note's script and what it comes to; and what
    the checks found. ``result.json`` holds these (``to_json``), and ``dream apply`` writes ``change()``."""

    action: str
    note: Note
    rank: int = 0
    prevalence: str = ""
    rank_reason: str = ""
    from_auto_memory: bool = False
    script_ref: str = ""  # what the dream asked of the script: a line (S3:L812), "drop", or nothing
    script_change: str = ""  # what it comes to: add, replace, keep, drop, or "" (the note has no script)
    script_text: str | None = None  # an added or replaced script's text, word for word
    script_from: str = ""  # its line, as it outlives the run (1ffb2c08:L812)
    script_dropped: str = ""  # the script a drop removes
    proof: list = dataclasses.field(default_factory=list)  # check_evidence's entries
    overlaps: list = dataclasses.field(default_factory=list)  # check_overlaps's entries
    remarks: list[str] = dataclasses.field(default_factory=list)  # what the checks changed, said to the human
    sessions: list[str] = dataclasses.field(default_factory=list)  # S numbers with valid evidence
    support: str = ""  # grounded, repeated, lasting, weak
    ticked: bool = False
    hash: str = ""

    @property
    def name(self) -> str:
        return self.note.name

    def change(self) -> Change:
        return Change(self.action, self.note, self.script_text)

    def to_json(self) -> dict:
        return dataclasses.asdict(self)

    @classmethod
    def from_json(cls, data: dict) -> "Candidate":
        fields = {f.name: data[f.name] for f in dataclasses.fields(cls) if f.name in data}
        return cls(**{**fields, "note": Note.from_json(data["note"])})


def candidate_hash(c: Candidate) -> str:
    """A short hash of what applying the candidate would write (its action and its note, the note's script through
    its sha): a proposal line edited, or a result.json edited, no longer matches it."""
    payload = json.dumps({"action": c.action, **c.note.to_json()}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode()).hexdigest()[:12]


# -- the checks, one step each ------------------------------------------------------------------


def parse_candidate(item: dict) -> Candidate:
    """The model's candidate (``schema.json``: ``kind`` is its action, ``note_kind`` the note's kind) as a
    Candidate: each text cleaned of what a terminal would act on, and cut to its limit."""
    note = Note(name=_text(item.get("name"), 120).removesuffix(".md"),
                description=" ".join(_text(item.get("description"), 500).split()),
                body=_text(item.get("body"), NOTE_MAX_BYTES), scope=_text(item.get("scope") or "space", 200),
                why=_text(item.get("why"), 2000), recheck_when=_list(item.get("recheck_when")),
                expires_when=_text(item.get("expires_when"), 1000), kind=_text(item.get("note_kind"), 20),
                audience=_text(item.get("audience") or "any", 20))
    return Candidate(action=_text(item.get("kind") or "add", 20), note=note, rank=_rank(item.get("rank")),
                     prevalence=_text(item.get("prevalence"), 500), rank_reason=_text(item.get("rank_reason"), 1000),
                     from_auto_memory=bool(item.get("from_auto_memory")), script_ref=_text(item.get("script"), 40))


def reconcile(c: Candidate, memory: dict[str, Note]) -> None:
    """A correction of a note the memory doesn't have is an add (and says so); a retire describes the note it
    removes."""
    if c.action == "correct" and c.name not in memory:
        c.action = "add"
        c.remarks.append("was proposed as a correction of a note the memory doesn't have")
    if c.action == "retire" and c.name in memory:
        c.note.description = c.note.description or memory[c.name].description


RESULT_LOOKAHEAD = 400  # lines after a call to find its result


def script_at(transcripts: "Transcripts", ref: str) -> tuple[dict | None, str]:
    """The script a session wrote or ran at ``ref`` (``S3:L812``), word for word, with its language and stable
    reference; or a problem: no such line, no script there, it failed when it ran, it looks like it holds a secret."""
    m = REF_RE.match(ref)
    record = transcripts.record(f"S{m.group(1)}", int(m.group(2))) if m else None
    if record is None:
        return None, "its script reference names no line of the run's sessions"
    found = []
    if record.get("type") == "assistant":
        for block in (record.get("message") or {}).get("content") or []:
            if isinstance(block, dict) and block.get("type") == "tool_use":
                for lang, label, text in FP.scripts_in(block.get("name", ""), block.get("input") or {}):
                    found.append((block.get("name"), block.get("id"), lang, label, text))
    if not found:
        return None, "its script line holds no script a session wrote or ran"
    name, call, lang, label, text = max(found, key=lambda f: len(f[4]))
    if name == "Bash":  # run inline: its own result says whether it ran
        number, line = f"S{m.group(1)}", int(m.group(2))
        for n in range(line + 1, line + RESULT_LOOKAHEAD):
            rec = transcripts.record(number, n)
            content = ((rec or {}).get("message") or {}).get("content")
            blocks = [b for b in content if isinstance(b, dict) and b.get("tool_use_id") == call] if isinstance(content, list) else []
            if blocks:
                if blocks[0].get("is_error"):
                    return None, "its script failed when it ran: keep the version that worked"
                break
    if has_secret(text):
        return None, "its script looks like it holds a secret"
    sid = transcripts.session_id(f"S{m.group(1)}") or "?"
    return {"ref": ref, "stable": f"{sid[:8]}:L{m.group(2)}", "lang": lang, "label": label, "text": text.rstrip()}, ""


OWN_TEXT = 100  # what a kept script's note says itself: what it reads, what it assumes, what right output looks like
SCRIPT_CHANGES = ("add", "replace", "keep", "drop")  # what a candidate does to its note's script


def _keep_script(c: Candidate, script: dict) -> str:
    """Give ``c`` its script as a file of the memory (``scripts/<name>.<ext>``, the text word for word, its hash).
    The note's body stays the dream's own words: the line saying where the script is and how to run it is written
    from the frontmatter (``memory.script_sentence``). A problem, or ""."""
    ext = script_extension(script["lang"])
    if "." + ext not in SCRIPT_SUFFIXES:
        return f"its script is {script['lang']!r}, not a kind of script dream keeps ({', '.join(SCRIPT_SUFFIXES)})"
    text = script["text"] + "\n"
    if text.count("\n") > SCRIPT_MAX_LINES or len(text.encode()) > SCRIPT_MAX_BYTES:
        return f"its script is too long to read before running (at most {SCRIPT_MAX_LINES} lines)"
    if len(c.note.body) < OWN_TEXT:
        return "a kept script's note must say what the script reads, what it assumes and what right output looks like"
    c.note.script, c.note.script_sha256 = f"{SCRIPTS}{c.name}.{ext}", script_sha256(text)
    c.script_text, c.script_from = text, script["stable"]
    c.note.kind = c.note.kind or "recipe"
    return ""


def attach_script(c: Candidate, memory: dict[str, Note], transcripts: "Transcripts") -> str:
    """What ``c`` does to its note's script (design §8), set on it: a script line adds one, or replaces the note's;
    ``drop`` removes the note's; a correction that says nothing keeps it as it is (its path and sha, no text: apply
    leaves the file alone). A problem, or ""."""
    if c.action == "retire":
        return ""
    old = memory.get(c.name) if c.action == "correct" else None
    had = old.script if old else ""
    if c.script_ref == "drop":
        if had:
            c.script_change, c.script_dropped = "drop", had
        return ""
    if c.script_ref:
        script, problem = script_at(transcripts, c.script_ref)
        problem = problem or _keep_script(c, script)
        if not problem:
            c.script_change = "replace" if had else "add"
        return problem
    if had:
        c.note.script, c.note.script_sha256, c.script_change = had, old.script_sha256, "keep"
    return ""


def validate(c: Candidate, memory: dict[str, Note], names: set[str]) -> str:
    """What makes ``c`` unfit to propose, or "": it changes nothing."""
    n = c.note
    if c.action not in ACTIONS:
        return f"unknown action {c.action!r} ({', '.join(ACTIONS)})"
    if name_problem(n.name):
        return name_problem(n.name)
    if n.name in names:
        return "a second candidate with this name"
    if c.action == "retire" and n.name not in memory:
        return "retires a note the memory doesn't have"
    if c.action == "add" and n.name in memory:
        return "already a note: a change to it must be a correct"
    if n.kind and n.kind not in KINDS:
        return f"unknown note kind {n.kind!r} ({', '.join(KINDS)})"
    if n.audience not in AUDIENCES:
        return f"unknown audience {n.audience!r} ({', '.join(AUDIENCES)})"
    if not n.description:
        return "no description"
    if c.action != "retire" and not n.body:
        return "no body"
    words = " ".join((n.description, n.body, n.why, n.expires_when))
    if has_secret(words):
        return "it looks like it holds a secret"
    if any(rx.search(words) for rx in _INSTRUCTION_RES):
        return "it reads like an order to the reader, not advice"
    return ""


def ground(c: Candidate, evidence, transcripts: "Transcripts", selected: set[str] | None) -> str:
    """Check ``c``'s evidence and set what follows from it (design §6): the proof, the note's evidence references,
    the sessions, the support; a decision is the human's (else it keeps no kind), and a fact seen once lasts only with
    what would end it. A problem, or ""."""
    c.proof = check_evidence(evidence, transcripts)
    valid = [e for e in c.proof if e["valid"]]
    if not valid:
        return "no valid evidence"
    if selected is not None and not any(e["ref"].split(":")[0] in selected for e in valid):
        return "its evidence is all outside the selected sessions"
    if c.note.kind == "decision" and not any(e["signal"] in OWN_WORDS for e in valid):
        c.note.kind = ""  # a decision is the human's: settled by their own words, or it is no decision
        c.remarks.append("proposed as a decision without your own words in its evidence: kept without a kind")
    c.note.evidence = list(dict.fromkeys(e["stable"] for e in valid))
    c.sessions = sorted({e["ref"].split(":")[0] for e in valid}, key=lambda x: int(x[1:]))
    grounded = any(e["signal"] in STRONG for e in valid)
    c.support = "grounded" if grounded else "repeated" if len(c.sessions) >= 2 else "weak"
    if c.support == "weak" and c.note.kind == "fact":
        if c.note.expires_when:
            c.support = "lasting"  # seen once, and it holds for every session after
        else:
            c.remarks.append("a lasting fact needs expires_when: kept weak")
    return ""


def rank_and_tick(kept: list[Candidate]) -> list[Candidate]:
    """Grounded and repeated first, then lasting facts, then weak ones, the dream's order within each, at most
    MAX_CANDIDATES; the first TICKED grounded or repeated are ticked."""
    kept = sorted(kept, key=lambda c: TIERS[c.support])[:MAX_CANDIDATES]
    ticked = 0
    for rank, c in enumerate(kept, 1):
        c.rank = rank
        c.ticked = c.support in TICKABLE and ticked < TICKED
        ticked += c.ticked
    return kept


def check_overlaps(items, files: dict[str, str]) -> list[dict]:
    """The notes a candidate says it repeats, ``{file, quote}``: the file must be one the dream was shown (a note of
    the memory or of Claude Code's auto memory) and the quote (its first QUOTE_CHARS characters) must be in it."""
    out = []
    for item in (items if isinstance(items, list) else [])[:MAX_OVERLAPS]:
        if not isinstance(item, dict):
            continue
        file = os.path.expanduser(_text(item.get("file"), 500))
        quote = _text(item.get("quote"), 300)
        problem = ""
        if file not in files:
            problem = "not a note the dream was shown"
        else:
            problem = quote_problem(quote, files[file], "file")
        out.append({"file": file, "quote": quote, "valid": not problem, "problem": problem})
    return out


def check_result(data, *, transcripts: Transcripts, files: dict[str, str], selected: set[str] | None = None,
                 notes: dict[str, str] | None = None, memory_rel: str = ".dream/memory") -> dict:
    """The dream's JSON, checked. ``files``: the memory the dream saw (its folder's files, which validate; a candidate
    must apply to them); ``selected``: the session numbers the dream was over (S1…Sk): a candidate needs evidence in
    one of them; ``notes``: the note files it was shown (path → text), which its ``overlaps`` must quote. Each
    candidate goes through the steps above in turn; the first problem drops it, with the reason."""
    if not isinstance(data, dict) or not isinstance(data.get("candidates"), list):
        raise ResultError("the answer has no `candidates` list")
    memory = {n.name: n for n in parse_memory(files)["notes"]}
    kept, dropped, names = [], [], set()
    for item in sorted((c for c in data["candidates"] if isinstance(c, dict)), key=lambda c: _rank(c.get("rank"))):
        c = parse_candidate(item)
        reconcile(c, memory)
        problem = (attach_script(c, memory, transcripts) or validate(c, memory, names)
                   or ground(c, item.get("evidence"), transcripts, selected)
                   or change_problem(files, c.change(), memory_rel))  # the note as it would be written, evidence and all
        if problem:
            dropped.append({"name": c.name, "action": c.action, "description": c.note.description, "problem": problem})
            continue
        c.overlaps = check_overlaps(item.get("overlaps"), notes or {})
        c.hash = candidate_hash(c)
        names.add(c.name)
        kept.append(c)
    kept = rank_and_tick(kept)

    confirmed = []
    for item in data.get("confirmed") or []:
        name = _text((item or {}).get("name"), 120).removesuffix(".md") if isinstance(item, dict) else ""
        if name in memory and name not in names and name not in {c["name"] for c in confirmed}:
            proof = check_evidence(item.get("evidence"), transcripts)
            # A preference is confirmed by what the human says, not by a session doing it.
            wanted = OWN_WORDS if memory[name].kind == "preference" else None
            valid = any(e["valid"] and (wanted is None or e["signal"] in wanted) for e in proof)
            confirmed.append({"name": name, "proof": proof, "valid": valid})

    def listing(key, fields):
        out = []
        for item in data.get(key) or []:
            if isinstance(item, dict):
                entry = {f: _text(item.get(f), 3000) for f in fields}
                entry["proof"] = check_evidence(item.get("evidence"), transcripts)
                out.append(entry)
        return out[:60]

    return {
        "candidates": [c.to_json() for c in kept], "dropped": dropped, "confirmed": confirmed,
        "findings": listing("findings", ("title", "detail")), "doc_fixes": listing("doc_fixes", ("path", "what")),
        "seen_once": listing("seen_once", ("what", "why_not")), "notes_on_the_inputs": _text(data.get("notes_on_the_inputs"), 4000),
        "memory_rel": memory_rel,  # where the notes it writes say their scripts are
    }


def answer_of(stream: str) -> dict:
    """The dream's JSON object: the last result's structured output (or its text)."""
    rec = last_result(stream)
    if rec is None:
        raise ResultError("the session gave no answer")
    data = rec.get("structured_output")
    if data is None:
        text = rec.get("result") or ""
        start, end = text.find("{"), text.rfind("}")
        try:
            data = json.loads(text[start : end + 1]) if start >= 0 else None
        except json.JSONDecodeError:
            data = None
    if not isinstance(data, dict):
        raise ResultError("the answer isn't a JSON object")
    return data


# -- the proposal ----------------------------------------------------------------------------

_LOOSE_LINE_RE = re.compile(r"^- \[[ xX]\] \d+\. \*\*(?:add|correct|retire)\*\* `")
PROPOSAL_LINE_RE = re.compile(r"^- \[([ xX])\] (\d+)\. \*\*(add|correct|retire)\*\* `([^`]+)`.*<!-- c:([0-9a-f]{12}) -->\s*$")


def _proof_line(e: dict) -> str:
    mark = "✓" if e["valid"] else f"✗ {e['problem']}"
    where = f"{e['ref']} = {e['stable']}" if e["stable"] else e["ref"]
    kind = f" ({e['signal']})" if e.get("signal") else ""
    return f"[{where}]{kind} \"{e['quote']}\" {mark}"


def render_proposal(result: dict, *, run: str, memory: dict) -> str:
    c = result["candidates"]
    counts = ", ".join(f"{sum(x['support'] == k for x in c)} {k}" for k in SUPPORTS)
    out = [
        f"# Dream {run}: {len(c)} candidates ({sum(x['ticked'] for x in c)} ticked; {counts})",
        "",
        "Tick what should enter the memory (`- [x]`), untick the rest, then run `dream apply` "
        f"(or `dream apply {run}`). Exactly the ticked notes are written, as shown here; edit a note afterwards like "
        "any file. **grounded**: it cites the human's own words or a veto; **repeated**: evidence from two sessions or "
        "more; **lasting**: a fact seen once that holds from then on, with what would end it (never ticked for you: check "
        "it still holds); **weak**: none of these (never ticked for you).",
        "",
        "## Candidates",
        "",
    ]
    for x in (Candidate.from_json(d) for d in c):
        n = x.note
        was = f" (was: {memory[n.name].description})" if x.action in ("correct", "retire") and n.name in memory else ""
        about = ", ".join(v for v in (n.scope, n.kind, "Claude Code only" if n.audience == "claude-code" else "") if v)
        out.append(f"- [{'x' if x.ticked else ' '}] {x.rank}. **{x.action}** `{n.name}` ({about}): "
                   f"{n.description}{was} <!-- c:{x.hash} -->")
        out.append(f"  - **{x.support}** ({', '.join(x.sessions)}) · prevalence: {x.prevalence or '?'}"
                   + (" · from Claude Code's auto memory" if x.from_auto_memory else "")
                   + (f" · {'; '.join(x.remarks)}" if x.remarks else ""))
        out.append(f"  - rank: {x.rank_reason}")
        out += [f"  - {_proof_line(e)}" for e in x.proof]
        for o in x.overlaps:
            mark = "✓" if o["valid"] else f"✗ {o['problem']}"
            out.append(f"  - repeats `{home(o['file'])}`: \"{o['quote']}\" {mark}")
        if x.action != "retire":
            out += ["  <details><summary>the note as it would be written</summary>", "", "  ```markdown"]
            out += [f"  {line}".rstrip() for line in render_note(n, result["memory_rel"]).splitlines()]
            out += ["  ```", "", "  </details>"]
        if x.script_change == "keep":
            out.append(f"  - keeps its script `{n.script}` as it is")
        elif x.script_change == "drop":
            out.append(f"  - **removes its script** `{x.script_dropped}`")
        elif x.script_change in ("add", "replace"):
            fence = "~~~~" if "```" in x.script_text else "```"
            verb = "replaces its script with" if x.script_change == "replace" else "its script,"
            out += [f"  <details><summary>{verb} {n.script} (from {x.script_from}): read it before you tick"
                    "</summary>", "", f"  {fence}"]
            out += [f"  {line}".rstrip() for line in x.script_text.splitlines()]
            out += [f"  {fence}", "", "  </details>"]
        out.append("")
    if result["dropped"]:
        out += ["## Dropped by the checks", ""]
        out += [f"- `{d['name']}` ({d['action']}): {d['problem']}. {d['description']}" for d in result["dropped"]]
        out.append("")
    if result["confirmed"]:
        out += ["## Re-confirmed (the notes don't change)", ""]
        for x in result["confirmed"]:
            out.append(f"- `{x['name']}`" + ("" if x["valid"] else " (no valid evidence: not counted)"))
            out += [f"  - {_proof_line(e)}" for e in x["proof"]]
        out.append("")
    sections = (("findings", "Findings (not for this memory: Claude Code and your setup)", "title", "detail"),
                ("doc_fixes", "Docs that are wrong (fix the doc, not a note)", "path", "what"),
                ("seen_once", "Seen once, not proposed", "what", "why_not"))
    for key, heading, a, b in sections:
        if result[key]:
            out += [f"## {heading}", ""]
            for item in result[key]:
                out.append(f"- **{item[a]}**: {item[b]}")
                out += [f"  - {_proof_line(e)}" for e in item["proof"]]
            out.append("")
    if result["notes_on_the_inputs"]:
        out += ["## The dream's notes on its inputs", "", result["notes_on_the_inputs"], ""]
    return "\n".join(out)


def ticks(proposal_text: str) -> dict[str, tuple[bool, str]]:
    """The proposal's candidate lines as ``{name: (ticked, hash)}``. A line that looks like a
    candidate but lost its marker raises: it would otherwise be skipped without a word."""
    found = {}
    for number, line in enumerate(proposal_text.splitlines(), 1):
        m = PROPOSAL_LINE_RE.match(line)
        if m:
            found[m.group(4)] = (m.group(1) in "xX", m.group(5))
        elif _LOOSE_LINE_RE.match(line):
            raise ResultError(f"proposal.md line {number} looks like a candidate but lost its <!-- c:… --> marker: restore it")
    return found


def set_ticks(proposal_text: str, ticked: set[str]) -> str:
    """The proposal with each candidate line's box set from ``ticked`` (names); only the box changes, so the
    markers, and the hashes ``dream apply`` checks, stay as they were."""
    out = []
    for line in proposal_text.split("\n"):
        m = PROPOSAL_LINE_RE.match(line)
        out.append(line[:3] + ("x" if m.group(4) in ticked else " ") + line[4:] if m else line)
    return "\n".join(out)
