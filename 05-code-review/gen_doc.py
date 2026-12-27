#!/usr/bin/env python3
"""Write the dream-cli review document from out/merged.json and out/verified.json.

  gen_doc.py <path>   -> the Markdown review (the head below is written by hand; the findings are generated)
"""
import json, pathlib, sys
from collections import Counter

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "out"
merged = json.loads((OUT / "merged.json").read_text())
verdict = {d["mid"]: d for g in json.loads((OUT / "verified.json").read_text()) for d in g["verdicts"]}
sev_n = Counter(f["severity"] for f in merged)
stat_n = Counter(d["status"] for d in verdict.values())
both = sum(1 for f in merged if len(set(f["models"])) == 2)
only_f = sum(1 for f in merged if set(f["models"]) == {"fable-5-2"})
lowered = sum(1 for f in merged if verdict.get(f['mid'], {}).get('severity_after') not in (None, f['severity']))
only_o = sum(1 for f in merged if set(f["models"]) == {"opus-5-5"})

HEAD = f"""# Code review, 2026-12-05

A full code review of `development` at `1f24ef6`: everything after the first review's plan (docs/review.md,
2026-11-28) was carried out. The question asked: is dream-cli ready to be used in real projects, and what must change
first? Nothing in the code was changed by this review.

## How it was made

- **Two independent reviewers**, Claude Opus 5.5 and Claude Fable 5.2 (effort high), each read the same snapshot:
  CLAUDE.md, every doc, docs/review.md and all of `dream/` with line numbers (233K tokens). Each reviewed nine areas
  in turn: A1 reading sessions, A2 grounding and the memory format, A3 the dream run, the lock and apply, A4 the
  archive, init, scan and collect, A5 the CLI and terminal, A6 safety across the package, A7 the follow-up of the
  first review, A8 the tests, A9 docs, packaging and CI. They were run as Batch API jobs over a shared cached prefix.
- **Merged:** their 242 findings became {len(merged)} distinct problems ({sev_n['high']} high, {sev_n['medium']} medium,
  {sev_n['low']} low). {both} were found by both models, {only_f} by Fable only, {only_o} by Opus only. Fable's
  safety area (A6) was refused by the API's safety classifier; Opus's A6 covers it, and both models reported safety
  findings from the other areas.
- **Verified:** every high and medium finding ({len(verdict)}) was then checked by running code, in a throwaway clone
  at `1f24ef6` with dream pointed away from real settings, the archive and `claude`, as the tests do. Outcome:
  {stat_n['reproduced']} **reproduced**, {stat_n['confirmed-by-reading']} **confirmed by reading** (CI and Claude
  Code behaviour that can't be run here), {stat_n['not-reproduced']} **not reproduced**. The verifier lowered
  {lowered} severities; the findings show both. Two reproductions (M1, M5) were re-run by hand. The low findings come from reading
  only; they are listed, not verified.
- **Cost:** about $35 of API credit in total. The per-model answers, the merged and verified JSON and the scripts are
  in `~/claude-api-credit-trials/05-code-review/`.

## 0. Summary

The first review's plan holds. Of its 14 bugs, Fable counts 12 fixed as described and Opus 10, with the rest
partly fixed; `records.py`, `run.py`, `project.py`, `stream.py`, `paths.py`, `files.py` and `views.py` carry the
concepts they were made for. The two reviewers' status tables of that plan mostly agree (§8 below). The new problems are of a different kind. The first review was about the same
concept living in several places. This one is mostly about **trust**: what dream believes without checking.

1. **dream trusts its own files.** Whatever sits in `.dream/` is taken as dream's own output: an `applying.json` plan
   is executed with any path in it (M1, writes the project's CLAUDE.md), a kept script's text in `result.json` isn't
   covered by the hash the tick approves (M2), `sources.json` arrives through git and widens a dream past the roots
   (M4), `run.json`'s absolute paths are followed after a move (M35). The fix is one rule: everything read from
   `.dream/` is validated as untrusted input (paths stay inside the memory, hashes cover every byte that is written).
2. **Redaction misses the common secrets.** `NAME_PASSWORD=…`, quoted values, JSON keys, URL credentials and
   unterminated private keys all pass `redact()` and `has_secret()` unchanged (M5), and the archive's patterns miss
   even the shapes they target, because they run on raw JSON (M6). The archive is where dream keeps sessions past
   Claude Code's 30-day cleanup, so this is the most urgent finding for real use.
3. **"The human's words" is still too wide.** A quote takes the kind of its whole record, so system reminders,
   pastes and Claude's own question inside an answer count as the human speaking (M7), and the interruption and
   slash-command markers match anywhere in a turn (M8). Evidence can be grounded in text the human never typed.
4. **The dreamer is not isolated** from Claude Code's configuration: it runs inside the project, loads its CLAUDE.md
   and the memory that imports, and inherits the user's permission rules and hooks (M3); its Read/Grep/Glob rules
   carry no path scope (M18); and its allow-list is pinned by no test (M53).
5. **Archive and collect lose and duplicate data:** an interrupted collect appends the same lines again (M9),
   `dream forget ""` deletes the whole archive (M26), a forgotten session comes back on the next collect (M27).

None of these needs a new architecture; each needs one owner for a rule that is now assumed. The suggested order of
work is at the end (§9).

## Severity and verification at a glance

| | high | medium | low |
| - | - | - | - |
| Findings | {sev_n['high']} | {sev_n['medium']} | {sev_n['low']} |
| Reproduced or confirmed | {sum(1 for f in merged if f['severity']=='high' and verdict.get(f['mid'],{}).get('status') in ('reproduced','confirmed-by-reading'))} | {sum(1 for f in merged if f['severity']=='medium' and verdict.get(f['mid'],{}).get('status') in ('reproduced','confirmed-by-reading'))} | not checked |
"""

ORDER = """
## 9. Suggested order of work

Each step is one branch, as with the first review's plan.

1. **Untrusted `.dream/`** (M1, M2, M4, M35, M20, M32, M34): one validator for every file dream reads back from
   `.dream/` (paths stay inside the memory, the tick's hash covers the script text, sources stay inside the roots and
   are confirmed by the human, run paths are relative). Tests that plant each file.
2. **Redaction** (M5, M6, M16, M17): one redactor, run on decoded values not raw JSON, with a table of secret shapes
   and tests for each; a script's text goes through the same cleaning.
3. **What counts as the human's words** (M7, M8, M13, M14, M15, M45, M42): classify quotes by the span they come from,
   not by their whole record; markers only at the start of a turn.
4. **The dreamer's isolation** (M3, M18, M53, M21, M12): run it from a scratch directory with its own settings, scope
   its read rules to the sessions it may read, and pin the allow-list with a test.
5. **Archive and collect** (M9, M26, M27, M28, M44, M43, M10, M11): append by record id, not by line count; `forget`
   requires a full id; a forgotten session stays forgotten.
6. **The run's lifecycle and the lock** (M25, M36, M24, M37, M19, M29, M33): a dead dream is detected, decisions are
   read under the lock, the ticked set is checked as a whole.
7. **Front end, contracts, tests and CI** (the rest of the medium findings): then the low findings, which come from
   reading only and should be checked as they are picked up.
"""


def esc(s):
    return (s or "").replace("|", "\\|").replace("\n", " ")


def locs(f, n=4):
    l = f.get("locations") or []
    return ", ".join(f"`{x}`" for x in l[:n]) + (" …" if len(l) > n else "")


def verdict_line(f):
    d = verdict.get(f["mid"])
    if not d:
        return "not verified (low findings come from reading only)"
    s = d["status"].replace("-", " ")
    after = d.get("severity_after")
    return s + (f"; severity after verification: **{after}**" if after and after != f["severity"] else "")


def detail(f, full):
    d = verdict.get(f["mid"], {})
    out = [f"### {f['mid']}. {f['title']}\n",
           f"**{f['severity']}**, {f['category']}. Found by {', '.join(sorted(set(f['models'])))} "
           f"({', '.join(f['sources'])}). **{verdict_line(f).capitalize()}.**\n",
           f"Where: {locs(f, 8)}\n"]
    if full:
        out.append(f"{f['description']}\n")
        out.append(f"**Failure:** {f['failure_scenario']}\n")
    else:
        out.append(f"{f['description']}\n")
    if d.get("evidence"):
        out.append(f"**Evidence:** {d['evidence']}\n")
    if d.get("notes"):
        out.append(f"**Verifier's note:** {d['notes']}\n")
    out.append(f"**Fix:** {f['suggested_fix']}\n")
    if f.get("prior_review"):
        out.append(f"First review: {f['prior_review']}\n")
    if f.get("notes"):
        out.append(f"Merge note: {f['notes']}\n")
    return "\n".join(out)


def main(path):
    parts = [HEAD]
    parts.append("\n## 1. High findings\n")
    parts += [detail(f, True) for f in merged if f["severity"] == "high"]
    parts.append("\n## 2. Medium findings\n")
    parts.append("| # | Finding | Category | Where | Verified |\n| - | - | - | - | - |")
    for f in merged:
        if f["severity"] == "medium":
            parts.append(f"| {f['mid']} | {esc(f['title'])} | {f['category']} | {locs(f, 2)} | {esc(verdict_line(f))} |")
    parts.append("\nEach in full:\n")
    parts += [detail(f, False) for f in merged if f["severity"] == "medium"]
    parts.append("\n## 3. Low findings (from reading, not verified)\n")
    parts.append("| # | Finding | Category | Where |\n| - | - | - | - |")
    for f in merged:
        if f["severity"] == "low":
            parts.append(f"| {f['mid']} | {esc(f['title'])} | {f['category']} | {locs(f, 2)} |")
    parts.append(FOLLOWUP)
    parts.append(ORDER)
    pathlib.Path(path).write_text("\n".join(parts).rstrip() + "\n")
    print("wrote", path)


FOLLOWUP = """
## 8. The first review, item by item

Both reviewers went through docs/review.md section by section (area A7). Where they differ, the cell says so.

| Item | Status | Notes |
| - | - | - |
| §1.1 evidence classification | partly fixed | One classifier in `records.py`; text the human didn't type still counts as theirs (M7, M8) |
| §1.2 a correction drops its script | fixed | New gap: the script's text isn't covered by the hash (M2) |
| §1.3 apply outside the lock | fixed | Decisions are still gathered outside it (M36) |
| §1.4 two token totals | fixed | |
| §1.5 two rules for an opened note | fixed | |
| §1.6 self-overlap by text equality | fixed | |
| §1.7 trivial quotes | fixed | |
| §1.8 frontmatter not YAML | fixed | |
| §1.9 tests on the real date | fixed in the package | Some tests still date files by the real clock (M57) |
| §1.10 collect outside the roots | fixed (Fable) / partly (Opus) | The roots prefilter isn't canonical (M43); `sources.json` widens a dream (M4) |
| §1.11 checks vs memory | fixed per candidate | The ticked set isn't checked as a whole (M29) |
| §1.12 apply not atomic | fixed | New hole: the plan is executed on trust (M1); recovery can't tell finished from cut short (M34) |
| §1.13 `--progress json` | fixed (Fable) / partly (Opus) | `--dry-run` is refused outside the try; the shared callback can leave claude running (M24) |
| §1.14 the end of a dream | fixed | |
| §2.1 one record model | partly | cwd and entrypoint readers and some wording outside `records.py` |
| §2.2 one pass, a cached summary | partly | Summaries unused when both copies exist (M49) |
| §2.3 a Run | fixed | Dead `_load` helpers and duplicate constants left |
| §2.4 the `.dream/` folder | fixed | `.dream/memory` literal still at `memory.py:59`, `check.py:390` |
| §2.5 the dream's stream | fixed | Dead `dreamer._RESULT_RE` |
| §2.6 the memory format's owner | partly | Copies remain |
| §2.7 checking vs transforming | fixed | |
| §2.8 paths | partly | |
| §3.1 cli.py views and logic | partly | `cmd_init`, `cmd_collect`, `cmd_forget`, `cmd_review` still print inline |
| §3.2 parameters threaded | open | 13 parameters at `runs.py:150-152` |
| §3.3 front end chosen twice | open | |
| §3.4 one clock, one terminal | fixed | Test hooks remain in `tui.py` and `log.py` |
| §4 migrations | fixed | |
| §5 performance | partly | Git per note and per candidate; memory parsed several times |
| §6 heuristics and wording | partly | The deny-list is still presented as a defence |
| §7 smaller items | mostly open | `collect --from` sub-agents (M28), digest budget (M50), duplicate proposal lines, chmod order, script detection |
| §7b tests | partly | The three leftovers in docs/next.md are still open (M56 is the first of them) |
| §8 docs | fixed | New stale claims in safety.md and integrity.md (M51) |
"""

if __name__ == "__main__":
    main(sys.argv[1])
