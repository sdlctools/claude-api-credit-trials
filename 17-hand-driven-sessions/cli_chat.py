#!/usr/bin/env python3
"""A chat over `claude -p --resume`: every line you type is one headless run that continues the same session.

  ./run.sh cli <name> [--cwd DIR] [--model M] [--ttl 5m|1h] [--turn-cap USD] [--session-cap USD] [--script turns.json]

Start it again with the same name to go on with the session. Commands: /cost, /allow <rule>, /quit.
Enter sends, Alt+Enter starts a new line, and a multi-line paste is one message.
A headless run can't ask for permission: what isn't allowed is refused, shown, and can be allowed for the next turn.
"""
import argparse, json, os, subprocess, sys, time, uuid

import common as C


def turn(s, a, text):
    left = min(a.turn_cap, a.session_cap - s.meta["spent"])
    if left <= 0.01:
        sys.exit(f"Session cap ${a.session_cap} reached.")
    new = s.meta["id"] is None
    sid = s.meta["id"] or str(uuid.uuid4())
    allow = ["Read", "Edit", "Write", *s.meta["allow"]]
    cmd = ["claude", "-p", "--session-id" if new else "--resume", sid, "--model", s.meta["model"],
           "--output-format", "stream-json", "--verbose", "--max-budget-usd", f"{left:.2f}",
           "--permission-mode", "acceptEdits", "--tools", ",".join(C.TOOLS), "--allowedTools", ",".join(allow),
           "--strict-mcp-config", "--no-chrome", "--disable-slash-commands", "--setting-sources", ""]
    env = {k: os.environ[k] for k in ("HOME", "PATH", "TERM", "ANTHROPIC_PROFILE") if k in os.environ}
    env["CLAUDE_CONFIG_DIR"] = str(s.config)
    env["ENABLE_PROMPT_CACHING_1H" if a.ttl == "1h" else "FORCE_PROMPT_CACHING_5M"] = "1"
    t0, first, reqs, answer, result = time.time(), None, {}, "", None
    p = subprocess.Popen(cmd, cwd=s.meta["cwd"], env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    p.stdin.write(text)
    p.stdin.close()
    try:
        for line in p.stdout:
            try:
                m = json.loads(line)
            except json.JSONDecodeError:
                continue
            if m.get("type") == "assistant":
                first = first or time.time()
                reqs[m["message"]["id"]] = m["message"]["usage"]
                for b in m["message"]["content"]:
                    if b["type"] == "text":
                        print(b["text"], flush=True)
                    elif b["type"] == "tool_use":
                        what = b["input"].get("command") or b["input"].get("file_path") or ""
                        print(f"\033[2m  {b['name']}: {C.one_line(what)}\033[0m", flush=True)
            elif m.get("type") == "result":
                result = m
        p.wait()
    except KeyboardInterrupt:
        p.terminate()
        print("\n(stopped; the session keeps what was done)")
    if result is None:
        print(f"No result (exit {p.returncode}).")
        if new and p.returncode not in (0, None) and not reqs:
            return None
    s.meta["id"] = sid
    r = result or {}
    rec = C.turn_record(text, s.meta["model"], list(reqs.values()), r.get("total_cost_usd"), t0, first, r.get("result"),
                        [d.get("tool_input") for d in r.get("permission_denials") or []],
                        {"usage": r.get("usage"), "model_usage": r.get("modelUsage"), "subtype": r.get("subtype"), "ttl": a.ttl})
    # The answer's own output count is only complete in the result, so the turn is priced from its usage.
    rec["cost"] = round(C.cost_of(s.meta["model"], r["usage"]), 6) if r.get("usage") else 0.0
    rec = s.log(rec)
    for d in rec["denials"]:
        print(f"\033[33m  refused: {(d or {}).get('command') or d}   (/allow Bash(<command>:*) to allow it next time)\033[0m")
    C.footer(rec)
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("name"); ap.add_argument("--cwd", default="."); ap.add_argument("--model", default="claude-opus-5-6")
    ap.add_argument("--ttl", choices=["5m", "1h"], default="1h"); ap.add_argument("--script")
    ap.add_argument("--say", metavar="TEXT", help="send one message, print the answer and exit")
    ap.add_argument("--allow", action="append", default=[])
    ap.add_argument("--turn-cap", type=float, default=0.75); ap.add_argument("--session-cap", type=float, default=3.0)
    a = ap.parse_args()
    C.check_env()
    s = C.Session(a.name, "cli", a.cwd, a.model)
    s.meta["allow"] = list(dict.fromkeys(s.meta["allow"] + a.allow)); s.save()
    print(f"claude -p --resume | {s.meta['model']} | {s.meta['cwd']} | {'session ' + s.meta['id'] if s.meta['id'] else 'new session'}\n")
    if a.say:
        rec = turn(s, a, a.say)
        sys.exit(0 if rec and rec["subtype"] == "success" else 1)
    if a.script:
        for text in C.script_turns(a.script):
            turn(s, a, text)
        return
    keys, prompt = C.Keyboard(), C.prompt_session()
    while True:
        try:
            text = prompt.prompt("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print(); break
        if not text:
            continue
        if text in ("/quit", "/exit", "quit", "exit", "q"):
            break
        if text == "/cost":
            print(f"{s.meta['turns']} turns, ${s.meta['spent']:.3f}")
        elif text.startswith("/allow "):
            s.meta["allow"].append(text[7:].strip()); s.save(); print("allowed:", ", ".join(s.meta["allow"]))
        else:
            keys.off()
            try:
                turn(s, a, text)
            finally:
                keys.on()


if __name__ == "__main__":
    main()
