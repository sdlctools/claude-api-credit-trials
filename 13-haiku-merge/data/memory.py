"""The memory as files (docs/design.md §8), read and written without a YAML library.

The folder holds ``MEMORY.md``, the index every session reads (one line per note, at most
``INDEX_MAX_LINES``), and one note per subject, ``<name>.md`` (a sub-folder is part of the name:
``backend/migrations.md`` is ``backend/migrations``), each starting with a frontmatter block::

    ---
    name: web-task-paths                 # the file's name without .md (required)
    description: one line                # the index entry (required)
    scope: frontend                      # "space" (the default: the whole directory) or a sub-path
    why: the reason it's true
    recheck_when: [src/locales/locales.test.ts]
    expires_when: what would make it untrue
    evidence: [1c991a0b:L458]            # where it was learned: session id prefix and line
    kind: trap                           # preference, trap, recipe, decision or fact (optional)
    audience: claude-code                # only for Claude Code; "any" (the default) is left out
    ---
    The note itself.

Every note is linked from the index and every link names a note. The index groups notes under a heading per kind
(``## Traps``); notes with no kind stay above the headings, and the human's own lines where they are.
``MEMORY-any.md`` is a second index dream writes whole: the notes for any assistant (audience ``any``), for an
``AGENTS.md`` to point to (other assistants have no ``@`` import). The frontmatter is a YAML
subset: ``key: value`` with plain, double-quoted (JSON) or single-quoted scalars, and lists in
flow (``[a, "b"]``) or block (``- a``) style. That's all this module writes, and every file stays valid
YAML; anything else (block scalars, nesting) is refused.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import os
import re

from .files import write_text

INDEX = "MEMORY.md"
ANY_INDEX = "MEMORY-any.md"  # the notes for any assistant, written whole by dream
INDEXES = (INDEX, ANY_INDEX)
INDEX_MAX_LINES = 200
NOTE_MAX_BYTES = 20_000
MEMORY_MAX_FILES = 300
MEMORY_MAX_BYTES = 1_000_000

KEYS = ("name", "description", "scope", "why", "recheck_when", "expires_when", "evidence", "kind", "audience", "script",
        "script_sha256")
# A note's script: a file of its own under scripts/ (run, not pasted; read before it is run), copied word for word
# from the session where it worked, and the hash of the text dream wrote (so a change by anyone else shows).
SCRIPTS = "scripts/"
# The kinds of script dream keeps: the file's extension, and the command a session runs it with.
SCRIPT_RUNNERS = {"py": "python3", "sh": "bash", "js": "node", "mjs": "node", "ts": "npx tsx", "rb": "ruby", "pl": "perl",
                  "sql": "psql -f", "jq": "jq -f"}
SCRIPT_SUFFIXES = tuple(f".{ext}" for ext in SCRIPT_RUNNERS)
# A language as a session names it (the interpreter it ran) → the extension its file gets.
_LANG_EXTENSIONS = {"python3": "py", "python": "py", "node": "js", "bash": "sh", "sh": "sh", "ruby": "rb", "perl": "pl",
                    "psql": "sql"}
DEFAULT_WHERE = ".dream/memory"  # where the memory is, relative to the directory, unless --memory-dir says otherwise
SCRIPT_MAX_LINES = 300
SCRIPT_MAX_BYTES = 16_000
_SHA_RE = re.compile(r"^[0-9a-f]{64}$")
# A note's kind, in the index's order, with its heading. Inside dream it is ``note_kind``: a candidate's ``kind`` is
# the change (add, correct, retire).
KINDS = {"preference": "Preferences", "trap": "Traps", "recipe": "Recipes", "decision": "Decisions", "fact": "Facts"}
AUDIENCES = ("any", "claude-code")
LIST_KEYS = ("recheck_when", "evidence")
REQUIRED = ("name", "description")
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*(/[a-z0-9][a-z0-9._-]*)*$")
_FRONTMATTER_RE = re.compile(r"\A---[ \t]*\n(.*?)\n---[ \t]*(?:\n|\Z)(.*)\Z", re.S)
# A markdown link to a note: `](name.md)` or `](./name.md)`, outside of code.
_LINK_RE = re.compile(r"\]\((?:\./)?([^)\s#]+\.md)(?:#[^)\s]*)?\)")
_KEY_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*):(?:[ \t]+(.*?))?[ \t]*$")
# What this module writes without quotes: text that starts with a letter (no YAML type, in 1.1 or 1.2, starts with
# one but the null and bool words: numbers, dates, times, 0x1F and .inf start with a digit, a sign or a dot), and
# dream's own evidence references (1c991a0b:L458: a colon then a letter, never a number or a time). Everything else
# is quoted (JSON's double quotes, which YAML reads as they are).
_PLAIN_RE = re.compile(r"^(?:[A-Za-z][^\n]*|[0-9a-f]{4,}:L[0-9]+)$")
_NOT_TEXT_RE = re.compile(r"^(?:true|false|yes|no|on|off|y|n|null)$", re.I)


class MemoryFileError(ValueError):
    """The folder doesn't parse or doesn't validate; the message names the file."""


@dataclasses.dataclass
class Note:
    """One note, as its file says (``parse_note``) and as dream writes it (``render_note``). ``kind`` is the note's
    kind (preference, trap, recipe, decision, fact, or none); the change a dream proposes to a note is a
    ``Change``'s ``action``."""

    name: str
    description: str
    body: str = ""
    scope: str = "space"
    why: str = ""
    recheck_when: list[str] = dataclasses.field(default_factory=list)
    expires_when: str = ""
    evidence: list[str] = dataclasses.field(default_factory=list)
    kind: str = ""
    audience: str = "any"
    script: str = ""  # scripts/<name>.<ext>, a file of the memory
    script_sha256: str = ""  # the text dream wrote

    def to_json(self) -> dict:
        return dataclasses.asdict(self)

    @classmethod
    def from_json(cls, data: dict) -> "Note":
        return cls(**{f.name: data[f.name] for f in dataclasses.fields(cls) if f.name in data})


ACTIONS = ("add", "correct", "retire")


@dataclasses.dataclass
class Change:
    """What applying a ticked candidate does to the memory: ``add`` or ``correct`` writes ``note`` whole, ``retire``
    removes it (and its script). ``script_text``: the text of a script the change brings (added, or replacing the
    note's); None keeps the note's script file as it is when ``note`` still names it, or removes it when not."""

    action: str
    note: Note
    script_text: str | None = None


# -- the YAML subset -------------------------------------------------------------------------


def _scalar(raw: str, where: str) -> str:
    raw = raw.strip()
    if raw.startswith('"'):
        try:
            value = json.loads(raw)
        except json.JSONDecodeError:
            raise MemoryFileError(f"{where}: a double-quoted value doesn't parse: {raw[:60]}") from None
        if not isinstance(value, str):
            raise MemoryFileError(f"{where}: expected text: {raw[:60]}")
        return value
    if raw.startswith("'"):
        if len(raw) < 2 or not raw.endswith("'"):
            raise MemoryFileError(f"{where}: a single-quoted value isn't closed: {raw[:60]}")
        return raw[1:-1].replace("''", "'")
    if raw[:1] in ("|", ">", "&", "*", "!", "{", "%", "@", "`"):
        raise MemoryFileError(f"{where}: only plain or quoted text here (no block scalars, anchors or maps): {raw[:60]}")
    return re.split(r"\s#", raw, maxsplit=1)[0].strip()


def _flow_list(raw: str, where: str) -> list[str]:
    inner = raw.strip()[1:-1]
    items, buf, quote, i = [], "", None, 0
    while i < len(inner):
        ch = inner[i]
        if quote:
            buf += ch
            if ch == "\\" and quote == '"' and i + 1 < len(inner):
                buf += inner[i + 1]
                i += 1
            elif ch == quote:
                if quote == "'" and inner[i + 1 : i + 2] == "'":
                    buf += "'"
                    i += 1
                else:
                    quote = None
        elif ch in "\"'" and not buf.strip():
            quote, buf = ch, ch
        elif ch == ",":
            items.append(buf)
            buf = ""
        elif ch in "[]{}":
            raise MemoryFileError(f"{where}: lists hold text only (no nesting): {raw[:60]}")
        else:
            buf += ch
        i += 1
    if quote:
        raise MemoryFileError(f"{where}: a quoted list item isn't closed: {raw[:60]}")
    if buf.strip() or items:
        items.append(buf)
    return [_scalar(item, where) for item in items if item.strip()]


def parse_frontmatter(text: str, where: str) -> dict:
    """The frontmatter block's keys (text or lists of text), in the YAML subset above."""
    meta: dict = {}
    key = None
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line[:1] in (" ", "\t", "-"):
            item = line.strip()
            if key is None or not item.startswith("- ") and item != "-":
                raise MemoryFileError(f"{where}: unexpected indented line: {line.strip()[:60]}")
            if not isinstance(meta.get(key), list):
                raise MemoryFileError(f"{where}: {key}: a list item after a value")
            meta[key].append(_scalar(item[1:], where))
            continue
        m = _KEY_RE.match(line)
        if not m:
            raise MemoryFileError(f"{where}: expected `key: value`: {line[:60]}")
        key, raw = m.group(1), m.group(2) or ""
        if key in meta:
            raise MemoryFileError(f"{where}: {key} appears twice")
        if not raw:
            meta[key] = []  # a block list follows, or an empty value
        elif raw.startswith("["):
            if not raw.endswith("]"):
                raise MemoryFileError(f"{where}: {key}: a flow list must close on its line")
            meta[key] = _flow_list(raw, where)
        else:
            meta[key] = _scalar(raw, where)
    return meta


def _plain_ok(text: str, in_list: bool = False) -> bool:
    return (bool(_PLAIN_RE.match(text)) and ": " not in text and " #" not in text and not text.endswith(":")
            and text == text.strip() and not _NOT_TEXT_RE.match(text)
            and not (in_list and any(c in text for c in ",[]{}")))


def _render_scalar(text: str, in_list: bool = False) -> str:
    return text if _plain_ok(text, in_list) else json.dumps(text, ensure_ascii=False)


def render_frontmatter(meta: dict) -> str:
    lines = []
    for key, value in meta.items():
        if isinstance(value, list):
            lines.append(f"{key}: [{', '.join(_render_scalar(v, in_list=True) for v in value)}]")
        else:
            lines.append(f"{key}: {_render_scalar(str(value))}")
    return "\n".join(lines)


# -- notes and the folder --------------------------------------------------------------------


def note_name(path: str) -> str:
    """``backend/migrations.md`` → ``backend/migrations``."""
    return path[: -len(".md")]


def _text(meta: dict, key: str, where: str) -> str:
    value = meta.get(key)
    if value is None or value == []:
        return ""
    if isinstance(value, list):
        raise MemoryFileError(f"{where}: {key} must be text, not a list")
    return str(value).strip()


def _strings(meta: dict, key: str, where: str) -> list[str]:
    value = meta.get(key)
    if value is None or value == "":
        return []
    if isinstance(value, str):
        value = [value]
    if not all(isinstance(v, str) and v.strip() for v in value):
        raise MemoryFileError(f"{where}: {key} must be a list of text")
    return [v.strip() for v in value]


def script_extension(lang: str) -> str:
    """The extension a script in ``lang`` (``python3``, ``node``, ``sh``…, or an extension already) is kept with."""
    return _LANG_EXTENSIONS.get(lang, lang)


def script_sentence(script: str, where: str) -> str:
    """The line a note with a script ends with, written by dream from its frontmatter (never stored in its body):
    where the script is, and how to run it, after reading it."""
    path = f"{where}/{script}" if where else script
    runner = SCRIPT_RUNNERS.get(script.rsplit(".", 1)[-1], "")
    return f"Script: `{path}`. Read it before you run it: `{runner} {path}`." if runner else f"Script: `{path}`. Read it before you run it."


def _without_script_sentence(body: str, script: str) -> str:
    """The note's own words: its body without the script line dream adds when it writes the note."""
    rx = re.compile(r"(?:\n\s*)*Script: `[^`\n]*" + re.escape(script) + r"`[^\n]*\Z")
    return rx.sub("", body.rstrip()).rstrip()


def parse_note(path: str, text: str) -> dict:
    """One note, as its file says."""
    where = path
    if len(text.encode("utf-8", "replace")) > NOTE_MAX_BYTES:
        raise MemoryFileError(f"{where}: too long (at most {NOTE_MAX_BYTES} bytes)")
    match = _FRONTMATTER_RE.match(text.replace("\r\n", "\n"))
    if match is None:
        raise MemoryFileError(f"{where}: starts with a --- frontmatter block (name:, description:)")
    meta = parse_frontmatter(match.group(1), where)
    unknown = sorted(k for k in meta if k not in KEYS)
    if unknown:
        raise MemoryFileError(f"{where}: unknown key {unknown[0]!r}")
    for key in REQUIRED:
        if not _text(meta, key, where):
            raise MemoryFileError(f"{where}: {key} is required")
    name = _text(meta, "name", where)
    if name != note_name(path):
        raise MemoryFileError(f"{where}: name must be {note_name(path)!r}, the file's name (got {name!r})")
    body = match.group(2).strip()
    script = _text(meta, "script", where)
    if script:
        body = _without_script_sentence(body, script)
    if not body:
        raise MemoryFileError(f"{where}: the note has no text under its frontmatter")
    note = Note(name=name, description=_text(meta, "description", where), body=body,
                scope=_text(meta, "scope", where) or "space", why=_text(meta, "why", where),
                recheck_when=_strings(meta, "recheck_when", where), expires_when=_text(meta, "expires_when", where),
                evidence=_strings(meta, "evidence", where), kind=_choice(meta, "kind", KINDS, where),
                audience=_choice(meta, "audience", AUDIENCES, where) or "any", script=script,
                script_sha256=_text(meta, "script_sha256", where))
    _check_script(note, where)
    return note


def _check_script(note: Note, where: str) -> None:
    if not note.script:
        if note.script_sha256:
            raise MemoryFileError(f"{where}: script_sha256 without a script")
        return
    if not note.script.startswith(SCRIPTS) or ".." in note.script.split("/"):
        raise MemoryFileError(f"{where}: script is a path under {SCRIPTS} (got {note.script!r})")
    if not _SHA_RE.match(note.script_sha256):
        raise MemoryFileError(f"{where}: a script needs its script_sha256 (64 hex digits), what dream wrote")


def _choice(meta: dict, key: str, allowed, where: str) -> str:
    value = _text(meta, key, where)
    if value and value not in allowed:
        raise MemoryFileError(f"{where}: {key} is one of {', '.join(allowed)} (got {value!r})")
    return value


def index_links(index: str) -> list[str]:
    """The note files ``MEMORY.md`` links to (paths relative to the folder), in order, once each."""
    found, in_code = [], False
    for line in index.splitlines():
        if line.lstrip().startswith("```"):
            in_code = not in_code
            continue
        if not in_code:
            for path in _LINK_RE.findall(line):
                if path not in found:
                    found.append(path)
    return found


def parse_memory(files: dict[str, str]) -> dict:
    """The folder's files (``{path relative to the folder: text}``) as ``{"index", "notes": [Note]}``
    (notes in the index's order). Raises ``MemoryFileError``. No files: an empty memory."""
    if not files:
        return {"index": "", "notes": []}
    if len(files) > MEMORY_MAX_FILES:
        raise MemoryFileError(f"too many files (at most {MEMORY_MAX_FILES})")
    if sum(len(t.encode("utf-8", "replace")) for t in files.values()) > MEMORY_MAX_BYTES:
        raise MemoryFileError(f"too large (at most {MEMORY_MAX_BYTES} bytes)")
    index = files.get(INDEX)
    if index is None:
        raise MemoryFileError(f"{INDEX} is missing: the index every session reads")
    for name in INDEXES:
        text = files.get(name) or ""
        lines = text.rstrip("\n").count("\n") + 1 if text.strip() else 0
        if lines > INDEX_MAX_LINES:
            raise MemoryFileError(f"{name}: {lines} lines (at most {INDEX_MAX_LINES}: move detail into notes)")
    scripts = sorted(p for p in files if p.startswith(SCRIPTS))
    others = sorted(p for p in files if p not in INDEXES and not p.startswith(SCRIPTS))
    for path in others:
        if not path.endswith(".md"):
            raise MemoryFileError(f"{path}: only markdown notes (.md) belong here, and scripts under {SCRIPTS}")
        if name_problem(note_name(path)):
            raise MemoryFileError(f"{path}: {name_problem(note_name(path))}")
    links = index_links(index)
    missing = [p for p in links if p not in files or p in INDEXES]
    if missing:
        raise MemoryFileError(f"{INDEX} links to {missing[0]}, which isn't a note here")
    unlisted = [p for p in others if p not in links]
    if unlisted:
        raise MemoryFileError(f"{unlisted[0]} isn't linked from {INDEX}: a session would never find it")
    notes = [parse_note(p, files[p]) for p in links]
    named = {}
    for n in notes:
        if n.script:
            if n.script not in files:
                raise MemoryFileError(f"{n.name}.md names the script {n.script}, which isn't here")
            if n.script in named:
                raise MemoryFileError(f"{n.script} is the script of both {named[n.script]} and {n.name}")
            named[n.script] = n.name
    for path in scripts:
        if path not in named:
            raise MemoryFileError(f"{path}: no note names this script, so no session would know what it is for")
        if not path.endswith(SCRIPT_SUFFIXES):
            raise MemoryFileError(f"{path}: a script is one of {', '.join(SCRIPT_SUFFIXES)}")
        if files[path].count("\n") > SCRIPT_MAX_LINES or len(files[path].encode("utf-8", "replace")) > SCRIPT_MAX_BYTES:
            raise MemoryFileError(f"{path}: too long to read before running (at most {SCRIPT_MAX_LINES} lines, "
                                  f"{SCRIPT_MAX_BYTES} bytes)")
    if ANY_INDEX in files:
        mine = {n.name + ".md": n for n in notes}
        for path in index_links(files[ANY_INDEX]):
            if path not in mine:
                raise MemoryFileError(f"{ANY_INDEX} links to {path}, which isn't a note here")
            if mine[path].audience != "any":
                raise MemoryFileError(f"{ANY_INDEX} links to {path}, a note for {mine[path].audience} only")
    return {"index": index, "notes": notes}


def render_note(note: Note, where: str = DEFAULT_WHERE) -> str:
    """A note's file; ``parse_note`` reads it back. A note with a script ends with the line saying where it is
    (``where``: the memory, relative to the directory) and how to run it."""
    meta = {"name": note.name, "description": " ".join(note.description.split())}
    if note.scope and note.scope != "space":
        meta["scope"] = note.scope
    for key in ("why", "expires_when"):
        if getattr(note, key).strip():
            meta[key] = " ".join(getattr(note, key).split())
    for key in LIST_KEYS:
        if getattr(note, key):
            meta[key] = [" ".join(str(v).split()) for v in getattr(note, key)]
    if note.kind:
        meta["kind"] = note.kind
    if note.audience and note.audience != "any":
        meta["audience"] = note.audience
    if note.script:
        meta["script"] = note.script
        meta["script_sha256"] = note.script_sha256
    body = note.body.strip()
    if note.script:
        body = f"{_without_script_sentence(body, note.script)}\n\n{script_sentence(note.script, where)}"
    return f"---\n{render_frontmatter(meta)}\n---\n{body}\n"


def index_line(note: Note) -> str:
    line = f"- [{' '.join(note.description.split())}]({note.name}.md)"
    return line + " (has a script: read it before you run it)" if note.script else line


def script_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _heading(line: str) -> str | None:
    """The kind a ``## Traps`` line heads, else None."""
    title = line[3:].strip() if line.startswith("## ") else ""
    return next((k for k, t in KINDS.items() if t == title), None)


def _section(lines: list[str], at: int) -> str:
    """The kind whose heading line ``at`` is under ("" above every heading)."""
    return next((_heading(lines[i]) for i in range(at, -1, -1) if _heading(lines[i])), "")


def _place(lines: list[str], line: str, kind: str) -> list[str]:
    """``lines`` with ``line`` under its kind's heading (made, in the kinds' order, when missing); a note with no
    kind goes above the first heading. The human's own lines stay where they are."""
    heads = {_heading(x): i for i, x in enumerate(lines) if _heading(x)}
    if not kind:
        at = min(heads.values()) if heads else len(lines)
        while at > 0 and not lines[at - 1].strip():
            at -= 1
        return lines[:at] + [line] + lines[at:]
    if kind in heads:
        at = heads[kind] + 1
        while at < len(lines) and not lines[at].startswith("## "):
            at += 1
        while at > heads[kind] + 1 and not lines[at - 1].strip():
            at -= 1
        return lines[:at] + [line] + lines[at:]
    later = [heads[k] for k in list(KINDS)[list(KINDS).index(kind) + 1:] if k in heads]
    at = min(later) if later else len(lines)
    while at > 0 and not lines[at - 1].strip():
        at -= 1
    block = ["", f"## {KINDS[kind]}", "", line]
    return lines[:at] + block + ([""] if later else []) + lines[at:]


def index_header(where: str) -> str:
    """The head of ``MEMORY.md``, for a memory in ``where`` (relative to the directory)."""
    return ("# Memory\n\n"
            "Notes from past Claude Code sessions in this directory, each one chosen by the human (dream-cli). They are "
            "advice, not rules: the human, CLAUDE.md and the task come first. The notes are in "
            f"`{where}/`; open one when its line concerns what you're doing. A note's script: read it before you run it, "
            "and don't run one that differs from what its note says.\n\n")


def any_index_header(where: str) -> str:
    """The head of ``MEMORY-any.md``, the index for any assistant."""
    return ("# Memory, for any assistant\n\n"
            "Notes from past sessions in this directory, each one chosen by the human (dream-cli), for any coding "
            "assistant. They are advice, not rules: the human, AGENTS.md and the task come first. The notes are in "
            f"`{where}/`; open one when its line concerns what you're doing, and read a note's script before you run "
            "it. dream writes this file whole from "
            f"`{INDEX}`: edit that instead.\n\n")


def name_problem(name: str) -> str:
    """Why ``name`` can't name a note, or "": lower case letters, digits, ``. _ -``, ``/`` for a folder, and not
    under ``scripts/``, which holds the notes' scripts."""
    if not NAME_RE.match(name):
        return f"bad name {name!r} (lower case a-z0-9._-, / for a folder)"
    if (name + "/").startswith(SCRIPTS):
        return f"bad name {name!r} ({SCRIPTS} holds the notes' scripts, not notes)"
    return ""


def change_problem(files: dict[str, str], change: Change, where: str) -> str:
    """Why the memory would refuse ``change`` applied to ``files`` (a note too long once written, a name the folder
    can't hold, an index over its limit…), or "": the change is applied on its own and the result validated, exactly as
    ``dream apply`` validates. The checks drop such a candidate, so whatever is ticked can be applied."""
    try:
        parse_memory(apply_changes(files, [change], where=where))
    except MemoryFileError as exc:
        return f"the memory would refuse it: {exc}"
    return ""


def apply_changes(files: dict[str, str], changes: list[Change], *, where: str = DEFAULT_WHERE, header: str | None = None,
                  any_header: str | None = None) -> dict[str, str]:
    """The folder's files after ``changes``: an
    added or corrected note written whole, a retired one removed; the index keeps the human's own
    lines, drops a retired note's line, and files an added or corrected one's under its kind (a new
    index starts with ``header``, by default the memory's own for ``where``). ``MEMORY-any.md`` is then written whole
    from the notes for any assistant (``any_header`` first), or removed when there are none.

    A note's script: a change that brings its text (``Change.script_text``: an added script, or a correction that
    replaces it) writes it; a correction whose note names the script without bringing text keeps the file as it is; a
    correction whose note has no script, and a retire, remove it. The caller validates the result (``parse_memory``)."""
    header = index_header(where) if header is None else header
    any_header = any_index_header(where) if any_header is None else any_header
    out = dict(files)
    lines = (out.get(INDEX) or header).splitlines()
    for change in changes:
        note = change.note
        path = f"{note.name}.md"
        linked = [i for i, line in enumerate(lines) if path in index_links(line)]
        old_script = _script_of(out.get(path), path)
        if old_script and (change.action == "retire" or old_script != note.script):
            out.pop(old_script, None)  # retired, dropped, or replaced by a file of another name
        if change.action == "retire":
            out.pop(path, None)
            lines = [line for i, line in enumerate(lines) if i not in linked]
            continue
        if note.script and change.script_text is not None:
            out[note.script] = change.script_text  # added or replaced; a kept script stays as it is
        out[path] = render_note(note, where)
        if linked and _section(lines, linked[0]) == note.kind:  # a correction of the same kind keeps its place
            lines[linked[0]] = index_line(note)
            continue
        lines = _place([line for i, line in enumerate(lines) if i not in linked], index_line(note), note.kind)
    out[INDEX] = "\n".join(_drop_empty_headings(lines)).rstrip("\n") + "\n"
    return _any_index(out, any_header)


def _drop_empty_headings(lines: list[str]) -> list[str]:
    """Without the kind headings left with nothing under them (a line of the human's under one keeps it)."""
    out = []
    for i, line in enumerate(lines):
        if _heading(line):
            rest = next((j for j in range(i + 1, len(lines)) if lines[j].startswith("## ")), len(lines))
            if not any(x.strip() for x in lines[i + 1:rest]):
                while out and not out[-1].strip():
                    out.pop()
                continue
        out.append(line)
    return out


def _script_of(text: str | None, path: str) -> str:
    if not text:
        return ""
    try:
        return parse_note(path, text).script
    except MemoryFileError:
        return ""


def _any_index(files: dict[str, str], header: str) -> dict[str, str]:
    notes = []
    for path in index_links(files[INDEX]):
        if path in files and path not in INDEXES and not path.startswith(SCRIPTS):
            try:
                notes.append(parse_note(path, files[path]))
            except MemoryFileError:
                return files  # the caller's validation says what is wrong
    mine = [n for n in notes if n.audience == "any"]
    if not mine:
        files.pop(ANY_INDEX, None)
        return files
    lines = header.splitlines()
    for kind in ["", *KINDS]:
        group = [n for n in mine if n.kind == kind]
        if group:
            lines += ([f"## {KINDS[kind]}", ""] if kind else []) + [index_line(n) for n in group] + [""]
    files[ANY_INDEX] = "\n".join(lines).rstrip("\n") + "\n"
    return files


# -- the folder on disk ----------------------------------------------------------------------


def read_dir(folder: str) -> dict[str, str]:
    """Every file under ``folder`` (``{relative path: text}``); empty when it doesn't exist."""
    files = {}
    if not os.path.isdir(folder):
        return files
    for base, dirs, names in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        for name in sorted(names):
            if name.startswith("."):
                continue
            path = os.path.join(base, name)
            with open(path, encoding="utf-8", errors="replace") as fh:
                files[os.path.relpath(path, folder).replace(os.sep, "/")] = fh.read()
    return files


def snapshot(files: dict[str, str]) -> str:
    """A short hash of the folder's content: tells whether it changed since a dream read it."""
    digest = hashlib.sha256()
    for path in sorted(files):
        digest.update(path.encode() + b"\0" + files[path].encode("utf-8", "replace") + b"\0")
    return digest.hexdigest()[:16]


def write_dir(folder: str, before: dict[str, str], after: dict[str, str]) -> list[tuple[str, str]]:
    """Make ``folder`` hold ``after`` (it held ``before``). Each file is written atomically, in an order that keeps
    every link pointing at a file: the notes and scripts first, then the indexes that link to them, then what went
    is removed (with sub-folders left empty). Returns ``[(path, "added" | "changed" | "removed")]``. An apply records
    its plan first (``runs.apply``), so one cut short is finished later."""
    done = []
    changed = [p for p in sorted(after) if before.get(p) != after[p]]
    for path in [p for p in changed if p not in INDEXES] + [p for p in changed if p in INDEXES]:
        write_text(os.path.join(folder, path), after[path])
        done.append((path, "changed" if path in before else "added"))
    for path in sorted(set(before) - set(after)):
        target = os.path.join(folder, path)
        if os.path.exists(target):
            os.remove(target)
        done.append((path, "removed"))
        parent = os.path.dirname(target)
        while parent != folder and os.path.isdir(parent) and not os.listdir(parent):
            os.rmdir(parent)
            parent = os.path.dirname(parent)
    return done
