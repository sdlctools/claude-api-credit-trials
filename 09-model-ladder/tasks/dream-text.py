"""Text helpers shared by the digest and the checks: redaction and cutting (docs/design.md §4)."""

from __future__ import annotations

import re

# (pattern, keeps its first group): a secret is replaced, a "password=" prefix kept.
_SECRET_RES = [
    (re.compile(r"\b(?:sk-ant-|sk-)[A-Za-z0-9_-]{16,}"), False),
    (re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})"), False),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), False),
    (re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}"), False),
    (re.compile(r"(?i)\b(bearer\s+)[A-Za-z0-9._~+/-]{16,}=*"), True),
    (re.compile(r"(?i)\b((?:password|passwd|secret|token|api[_-]?key)\s*[=:]\s*)[^\s\"']{6,}"), True),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.S), False),
]
REDACTED = "[redacted]"
# What a terminal would act on rather than show: C0 controls but tab and newline (ESC starts colour, title and
# clipboard sequences; CR overwrites a line), DEL, C1 controls (CSI and OSC have one-byte forms), and the
# bidirectional overrides and isolates that make text read differently from what it holds.
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u200e\u200f\u202a-\u202e\u2066-\u2069]")


def clean(text: str) -> str:
    """``text`` from a transcript or a model with what a terminal would act on removed (docs/design.md §10): it is
    shown, never obeyed. A CR before a newline goes; one alone becomes a space."""
    return _CONTROL_RE.sub(lambda m: " " if m.group() == "\r" else "", (text or "").replace("\r\n", "\n"))


def redact(text: str) -> str:
    """``text`` with values that look like secrets replaced by ``[redacted]``."""
    for rx, keeps in _SECRET_RES:
        text = rx.sub((lambda m: m.group(1) + REDACTED) if keeps else (lambda m: REDACTED), text)
    return text


def has_secret(text: str) -> bool:
    return redact(text) != text


def cut(text: str, limit: int) -> str:
    """``text`` stripped, and if longer than ``limit``, its start with the original length."""
    text = clean(text).strip()
    return text if len(text) <= limit else text[:limit].rstrip() + f" …[cut, {len(text)} chars]"


def short(text: str, limit: int) -> str:
    """``text`` on one line, at most ``limit`` characters, ending in "…" when cut (for tables)."""
    text = " ".join(clean(text).split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def plural(count: int, word: str) -> str:
    return f"{count} {word}" + ("" if count == 1 else "s")


def one_line(text: str, limit: int) -> str:
    """``text`` on one line (whitespace collapsed), cut to ``limit``."""
    return cut(" ".join((text or "").split()), limit)
