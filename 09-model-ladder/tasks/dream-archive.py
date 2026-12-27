"""``dream collect``: an archive of the sessions under the roots, kept past Claude Code's cleanup (docs/design.md §3,
"Keeping sessions").

Claude Code deletes a transcript some 30 days after its last change. The archive keeps a copy of every session
under the roots ticked in ``dream init`` (and only those), laid out like Claude Code's own folder, so a session is
found the same way in either place and belongs to its project by the ``cwd`` it records. Files stay plain
``.jsonl``: the dream reads transcripts with Grep and Read. A copy only grows: Claude Code appends to a session, so
collecting again appends the new complete lines, and line numbers (evidence references) stay the original's. Lines
holding what looks like a secret are redacted as they are copied. ``dream forget`` takes sessions out.
"""

from __future__ import annotations

import contextlib
import fcntl
import hashlib
import json
import os
import re

from . import clock
from .files import write_json
from .folders import under_roots
from .paths import canonical, under
from .sessions import _first_cwd, archive_dir, keep_summary, kept_summary, projects_dir, slug, summarize, summary_path
from .text import redact

INDEX = "index.json"
_SESSION_ID_RE = re.compile(r'"sessionId":\s*"')
REDACTED_LINE = {"type": "dream-redacted", "note": "a line that held what looked like a secret, left out when collected"}


@contextlib.contextmanager
def _locked():
    """One collect at a time (a SessionEnd hook can fire for two sessions at once)."""
    top = archive_dir()
    os.makedirs(top, mode=0o700, exist_ok=True)
    with open(os.path.join(top, ".lock"), "w") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        try:
            yield top
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


def load_index() -> dict:
    path = os.path.join(archive_dir(), INDEX)
    if not os.path.exists(path):
        return {}
    with open(path) as fh:
        return json.load(fh)


def _save_index(index: dict) -> None:
    write_json(os.path.join(archive_dir(), INDEX), index, sort_keys=True)


def _head(line: bytes) -> str:
    return hashlib.sha256(line).hexdigest()[:16]


def _clean(line: bytes) -> tuple[bytes, bool]:
    """The line as it goes into the archive: with what looks like a secret redacted, still valid JSON."""
    text = line.decode("utf-8", errors="replace")
    cleaned = redact(text)
    if cleaned == text:
        return line, False
    try:
        json.loads(cleaned)
    except json.JSONDecodeError:
        cleaned = json.dumps(REDACTED_LINE) + "\n"
    return cleaned.encode(), True


def _complete_lines(path: str) -> list[bytes]:
    """The file's complete lines (a session being written may end mid-line: that part waits for the next collect)."""
    with open(path, "rb") as fh:
        data = fh.read()
    lines = data.split(b"\n")
    return [line + b"\n" for line in lines[:-1]]


def copy_into(source: str, rel: str, index: dict) -> tuple[str, int]:
    """Bring the archive's copy at ``rel`` up to ``source``: ``(what happened, lines redacted)``. What happened is
    ``new``, ``grown``, ``same``, or ``kept`` (the archive's copy is longer, as an import's can be)."""
    lines = _complete_lines(source)
    if not lines:
        return "same", 0
    target = os.path.join(archive_dir(), rel)
    entry = index.get(rel)
    head = _head(lines[0])
    if entry and os.path.exists(target) and entry.get("head") == head:
        if len(lines) < entry["lines"]:
            return "kept", 0
        if len(lines) == entry["lines"]:
            return "same", 0
        new, mode, what = lines[entry["lines"]:], "ab", "grown"
    elif entry and os.path.exists(target) and len(lines) <= entry["lines"]:
        return "kept", 0  # a different start, and no longer: the archive never trades lines for fewer
    else:
        new, mode, what = lines, "wb", "new"
    os.makedirs(os.path.dirname(target), mode=0o700, exist_ok=True)
    redacted = 0
    with open(target, mode) as fh:
        os.chmod(target, 0o600)
        for line in new:
            cleaned, changed = _clean(line)
            redacted += changed
            fh.write(cleaned)
    st = os.stat(source)
    os.utime(target, (st.st_atime, st.st_mtime))  # its last activity is the session's, not the copy's
    index[rel] = {"lines": len(lines), "head": head, "source": source,
                  "collected": clock.stamp()}
    return what, redacted


def _session_files(folder: str):
    """A Claude Code session folder's transcripts: ``<id>.jsonl`` and its sub-agents' ``<id>/subagents/*.jsonl``."""
    for name in sorted(os.listdir(folder)):
        path = os.path.join(folder, name)
        if name.endswith(".jsonl") and os.path.isfile(path):
            yield path
            subagents = os.path.join(folder, name[: -len(".jsonl")], "subagents")
            if os.path.isdir(subagents):
                for sub in sorted(os.listdir(subagents)):
                    if sub.endswith(".jsonl"):
                        yield os.path.join(subagents, sub)


def collect(roots: list[str]) -> dict:
    """Copy or grow the archive's copy of every session under ``roots``. Counts of what happened. Only the folders
    under the roots are looked into, and each session there is confirmed by its own ``cwd``."""
    counts = {"new": 0, "grown": 0, "same": 0, "kept": 0, "outside the roots": 0, "redacted lines": 0}
    top = projects_dir()
    inside, counts["outside the roots"] = under_roots(roots, top)  # folders outside the roots: not one file opened
    with _locked():
        index = load_index()
        for f in inside:
            folder = os.path.join(top, f.name)
            skip_parent = None
            for path in _session_files(folder):
                is_subagent = os.sep + "subagents" + os.sep in path
                if not is_subagent:
                    cwd = _first_cwd(path)
                    skip_parent = not cwd or not under(canonical(cwd), roots)
                    if skip_parent:
                        counts["outside the roots"] += 1
                        continue
                elif skip_parent:
                    continue
                rel = os.path.relpath(path, top)
                what, redacted = copy_into(path, rel, index)
                if not is_subagent:
                    counts[what] += 1
                    _summarized(rel, cwd)
                counts["redacted lines"] += redacted
        _save_index(index)
    return counts


def _summarized(rel: str, cwd: str) -> None:
    """The archived session at ``rel`` with its summary beside it, up to date (made when missing or stale): what
    ``dream list`` and ``dream status`` read instead of the transcript."""
    target = os.path.join(archive_dir(), rel)
    if os.path.exists(target) and kept_summary(target) is None:
        keep_summary(summarize(target, cwd))


def is_transcript(path: str) -> str | None:
    """The ``cwd`` of a Claude Code transcript (records with a ``sessionId`` and a ``cwd``), else None."""
    seen_id = False
    with open(path, errors="replace") as fh:
        for number, raw in enumerate(fh):
            seen_id = seen_id or bool(_SESSION_ID_RE.search(raw))
            if seen_id:
                cwd = _first_cwd(path)
                return cwd or None
            if number > 50:
                break
    return None


def import_from(folder: str, roots: list[str]) -> dict:
    """Copy the Claude Code transcripts found anywhere below ``folder`` (kept by hand, before dream did) into the
    archive, each filed by the ``cwd`` it records, the longer copy kept when the archive has it already."""
    counts = {"new": 0, "grown": 0, "same": 0, "kept": 0, "outside the roots": 0, "not a Claude Code transcript": 0,
              "redacted lines": 0}
    with _locked():
        index = load_index()
        for base, dirs, files in os.walk(folder):
            dirs.sort()
            for name in sorted(files):
                if not name.endswith(".jsonl"):
                    continue
                path = os.path.join(base, name)
                cwd = is_transcript(path)
                if not cwd:
                    counts["not a Claude Code transcript"] += 1
                    continue
                if not under(canonical(cwd), roots):
                    counts["outside the roots"] += 1
                    continue
                rel = os.path.join(slug(cwd), name)
                what, redacted = copy_into(path, rel, index)
                counts[what] += 1
                _summarized(rel, cwd)
                counts["redacted lines"] += redacted
        _save_index(index)
    return counts


def forget(match, *, dry_run: bool = False) -> list[str]:
    """Take out of the archive every session (and its sub-agents) for which ``match(rel, entry)`` is true."""
    removed = []
    with _locked() as top:
        index = load_index()
        for rel, entry in sorted(index.items()):
            if match(rel, entry):
                removed.append(rel)
                if not dry_run:
                    with contextlib.suppress(FileNotFoundError):
                        os.remove(os.path.join(top, rel))
                    with contextlib.suppress(FileNotFoundError):  # a session's summary goes with it
                        os.remove(summary_path(os.path.join(top, rel)))
                    del index[rel]
        if not dry_run:
            for base, dirs, files in os.walk(top, topdown=False):  # folders left empty
                if base != top and not os.listdir(base):
                    os.rmdir(base)
            _save_index(index)
    return removed


def session_id(rel: str) -> str:
    """The session a file of the archive belongs to: its own id, or for a sub-agent, its parent's."""
    parts = rel.split("/")
    return parts[1] if len(parts) > 2 and parts[2] == "subagents" else os.path.basename(rel)[: -len(".jsonl")]


def archived_cwds() -> dict[str, str | None]:
    """Each archived session's id and the directory it was started in (its own record says)."""
    out = {}
    top = archive_dir()
    for rel in load_index():
        sid = session_id(rel)
        if sid not in out and "/subagents/" not in rel:
            path = os.path.join(top, rel)
            out[sid] = _first_cwd(path) if os.path.exists(path) else None
    return out


def outside(roots: list[str]) -> set[str]:
    """The archived sessions no longer under ``roots`` (un-ticked in dream init)."""
    return {sid for sid, cwd in archived_cwds().items() if not cwd or not under(canonical(cwd), roots)}
