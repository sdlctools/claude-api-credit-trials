#!/usr/bin/env python3
"""Grade the survey runs against GitHub: does each repo exist, is the license right, is the date close?

Usage: python3 check.py  -> raw/check.json and a table on stdout. Needs `gh` signed in (read-only API calls).
"""
import json, pathlib, re, subprocess
from datetime import date

HERE = pathlib.Path(__file__).resolve().parent
RAW = HERE / "raw-5.6"  # the 5.5 round: raw/
_cache = {}


def gh_repo(url):
    m = re.match(r"https?://(?:www\.)?github\.com/([^/\s]+)/([^/\s#?]+)", url or "")
    if not m:
        return None
    full = f"{m.group(1)}/{m.group(2).removesuffix('.git')}"
    if full.lower() not in _cache:
        p = subprocess.run(["gh", "api", f"repos/{full}"], capture_output=True, text=True)
        if p.returncode:
            _cache[full.lower()] = {"exists": False}
        else:
            d = json.loads(p.stdout)
            rel = subprocess.run(["gh", "api", f"repos/{full}/releases/latest", "--jq", ".published_at"],
                                 capture_output=True, text=True)
            _cache[full.lower()] = {"exists": True, "full_name": d["full_name"],
                                    "license": (d.get("license") or {}).get("spdx_id") or "none",
                                    "pushed_at": d["pushed_at"][:10], "language": d.get("language"),
                                    "latest_release": rel.stdout.strip()[:10] if rel.returncode == 0 else None,
                                    "archived": d.get("archived")}
    return _cache[full.lower()]


def norm_license(s):
    s = (s or "").lower().replace("license", "").strip()
    for k, v in {"mit": "mit", "apache": "apache-2.0", "gpl-3": "gpl-3.0", "gplv3": "gpl-3.0", "agpl": "agpl-3.0",
                 "bsd-3": "bsd-3-clause", "bsd-2": "bsd-2-clause", "isc": "isc", "mpl": "mpl-2.0",
                 "unlicense": "unlicense", "none": "none", "no license": "none", "unknown": "unknown"}.items():
        if k in s:
            return v
    return s or "unknown"


def text_of(o):
    return "".join(b.get("text", "") for r in o["responses"] for b in r["content"] if b["type"] == "text")


def tools_json(text):
    i = text.rfind('{"tools"')
    if i < 0:
        return []
    try:
        return json.loads(text[i:text.rindex("}") + 1])["tools"]
    except json.JSONDecodeError:
        return []


def main():
    rows, report = [], {}
    for f in sorted(RAW.glob("survey-*.json")):
        o = json.loads(f.read_text())
        text = text_of(o)
        blocks = [b for r in o["responses"] for b in r["content"]]
        cites = [c for b in blocks if b["type"] == "text" for c in (b.get("citations") or [])]
        code_calls = sum(1 for b in blocks if b["type"] == "server_tool_use" and b["name"] == "code_execution")
        nested = sum(1 for b in blocks if b["type"] == "server_tool_use" and b.get("caller"))
        tl = tools_json(text)
        res = []
        for t in tl:
            g = gh_repo(t.get("repo"))
            r = {"name": t.get("name"), "repo": t.get("repo"), "github": g}
            if g and g["exists"] and g["license"] in ("none", "NOASSERTION"):
                r["license_claim"], r["license_true"] = None, g["license"]  # no LICENSE file: not checkable via API
            if g and g["exists"] and g["license"] not in ("none", "NOASSERTION"):
                r["license_ok"] = (norm_license(t.get("license")) == norm_license(g["license"])
                                   or (norm_license(t.get("license")) == "unknown"))
                r["license_claim"], r["license_true"] = t.get("license"), g["license"]
            if g and g["exists"]:
                la = (t.get("last_activity") or "unknown")[:10]
                truths = [x for x in (g["pushed_at"], g["latest_release"]) if x]
                try:
                    r["date_off_days"] = min(abs((date.fromisoformat(la) - date.fromisoformat(x)).days) for x in truths)
                except ValueError:
                    r["date_off_days"] = None
            res.append(r)
        report[o["config"]] = {"tools": res, "citations": len(cites), "cited_urls": len({c.get("url") for c in cites}),
                               "code_execution_calls": code_calls, "nested_tool_calls": nested, "words": len(text.split())}
        ok = [r for r in res if r["github"] and r["github"]["exists"]]
        lic = [r for r in ok if r.get("license_claim") and norm_license(r["license_claim"]) != "unknown"]
        dated = [r for r in ok if r.get("date_off_days") is not None]
        rows.append((o["config"], o["cost_usd"], o["wall_s"], len(tl), len(ok),
                     sum(1 for r in res if r["github"] is None), sum(r["license_ok"] for r in lic), len(lic),
                     sum(1 for r in dated if r["date_off_days"] <= 7), len(dated), len(cites), code_calls))
    (RAW / "check.json").write_text(json.dumps(report, indent=1))
    print("| Config | Cost | Time | Tools listed | Repo exists | Not on GitHub | License right (checkable) | Date within 7 d | Citations | Code exec calls |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for c, cost, wall, n, ok, nong, lo, ln, do, dn, ci, ce in rows:
        print(f"| {c} | ${cost:.3f} | {wall:.0f} s | {n} | {ok} | {nong} | {lo}/{ln} | {do}/{dn} | {ci} | {ce} |")
    allrepos = {r["github"]["full_name"].lower() for v in report.values() for r in v["tools"]
                if r["github"] and r["github"]["exists"]}
    print(f"\nDistinct real repos across all runs: {len(allrepos)}")
    for c, v in report.items():
        mine = {r["github"]["full_name"].lower() for r in v["tools"] if r["github"] and r["github"]["exists"]}
        print(f"  {c}: {len(mine)} of {len(allrepos)} ({len(mine) / max(len(allrepos), 1):.0%})")


if __name__ == "__main__":
    main()
