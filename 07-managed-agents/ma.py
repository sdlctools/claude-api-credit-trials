#!/usr/bin/env python3
"""Trial 07: Managed Agents on the Max credit. Trial 02's bug fix, run by a hosted agent in Anthropic's sandbox.

Run through the maxcredits profile only, on this one command:
  env -i HOME=$HOME PATH=$PATH ANTHROPIC_PROFILE=maxcredits uv run -q --no-project --with anthropic python ma.py <cmd>

  setup          -> creates the environment and the agent once; IDs in state.json (not secrets)
  run <name>     -> one session, two turns; raw/<name>-events.jsonl, raw/<name>-session-*.json, outputs/<name>/
  usage <name>   -> re-reads the session's usage (idle check); appends to raw/<name>-usage.jsonl
  followup <name> <label> <text> -> one more turn in the same session
"""
import json, pathlib, sys, time

import anthropic

HERE = pathlib.Path(__file__).resolve().parent
RAW, OUT, STATE = HERE / "raw-5.6", HERE / "outputs-5.6", HERE / "state-5.6.json"  # the 5.5 round: raw/, ...
TASK = HERE.parent / "02-claude-p" / "task-template"
MODEL = "claude-opus-5-6"
BUDGET_CENTS = "100"  # hard cap per session: $1.00

TURN1 = ("stats.py and test_stats.py are in /mnt/session/uploads/ (read-only). Copy them to /workspace, fix stats.py "
         "so all tests pass, don't change the tests, run them with `python3 -m unittest -q`, and list the bugs you "
         "fixed. Then copy the fixed stats.py to /mnt/session/outputs/.")
TURN2 = ("In /workspace, add one test to test_stats.py: the median of [-3, 1, 4, -1] is 0.0. Run the tests again, "
         "then copy test_stats.py to /mnt/session/outputs/. Answer in two lines.")

client = anthropic.Anthropic()


def dump(obj):
    return obj.model_dump(mode="json") if hasattr(obj, "model_dump") else obj


def save(path, obj):
    path.write_text(json.dumps(dump(obj), indent=1, default=str))


def setup():
    if STATE.exists():
        sys.exit(f"{STATE} exists: setup runs once")
    env = client.beta.environments.create(
        name="usingapi-t07-sandbox-5-6",
        config={"type": "cloud", "networking": {"type": "limited"}},  # no hosts, no package managers
    )
    agent = client.beta.agents.create(
        name="usingapi-t07-bugfixer-5-6",
        model={"id": MODEL},
        system="You fix small Python bugs in the sandbox. Be brief.",
        tools=[{
            "type": "agent_toolset_20260401",
            # always_allow: the sandbox has no network and no secrets, and nobody watches to answer a pause
            "default_config": {"enabled": True, "permission_policy": {"type": "always_allow"}},
            "configs": [{"name": "web_fetch", "enabled": False}, {"name": "web_search", "enabled": False}],
        }],
    )
    save(RAW / "setup-environment.json", env)
    save(RAW / "setup-agent.json", agent)
    STATE.write_text(json.dumps({"environment_id": env.id, "agent_id": agent.id, "agent_version": agent.version}, indent=1))
    print(env.id, agent.id, agent.version)


def turn(sid, text, log, t0, label):
    """Open the stream, send one message, log every event until the session is idle again."""
    marks = {"label": label, "sent": None, "first_event": None, "first_tool": None, "idle": None, "requests": []}
    with client.beta.sessions.events.stream(session_id=sid) as stream:
        client.beta.sessions.events.send(
            session_id=sid, events=[{"type": "user.message", "content": [{"type": "text", "text": text}]}])
        marks["sent"] = round(time.monotonic() - t0, 2)
        for ev in stream:
            t = round(time.monotonic() - t0, 2)
            d = dump(ev)
            log.write(json.dumps({"t": t, "turn": label, **d}, default=str) + "\n")
            log.flush()
            if marks["first_event"] is None and ev.type not in ("user.message", "session.status_running"):
                marks["first_event"] = t
            if ev.type == "agent.tool_use" and marks["first_tool"] is None:
                marks["first_tool"] = t
            if ev.type == "agent.message":
                print("".join(b.text for b in ev.content if b.type == "text"))
            if ev.type == "span.model_request_end":
                marks["requests"].append(d.get("model_usage"))
            if ev.type == "session.error":
                print("session.error:", d)
            if ev.type == "session.status_idle":
                reason = ev.stop_reason.type
                marks["idle"], marks["stop_reason"] = t, reason
                if reason != "requires_action":
                    break
            if ev.type == "session.status_terminated":
                marks["idle"], marks["stop_reason"] = t, "terminated"
                break
    return marks


def run(name):
    st = json.loads(STATE.read_text())
    files = []
    for fn in ("stats.py", "test_stats.py"):
        with open(TASK / fn, "rb") as f:
            files.append(client.files.upload(file=(fn, f, "text/x-python")))
    t0 = time.monotonic()
    session = client.beta.sessions.create(
        agent={"type": "agent", "id": st["agent_id"], "version": st["agent_version"]},
        environment_id=st["environment_id"],
        title=f"usingapi T07 {name}",
        resources=[{"type": "file", "file_id": f.id, "mount_path": f"/{f.filename}"} for f in files],
        budget={"type": "limit", "max_list_cost": {"amount": BUDGET_CENTS, "currency": "USD"}},
    )
    created = round(time.monotonic() - t0, 2)
    print(f"session {session.id} created in {created}s, status {session.status}")
    print(f"Trace: https://platform.claude.com/workspaces/default/sessions/{session.id}")
    save(RAW / f"{name}-session-created.json", session)
    marks = {"session_id": session.id, "created_s": created, "uploaded_file_ids": [f.id for f in files], "turns": []}
    with open(RAW / f"{name}-events.jsonl", "w") as log:
        for label, text in (("turn1", TURN1), ("turn2", TURN2)):
            m = turn(session.id, text, log, t0, label)
            s = client.beta.sessions.retrieve(session_id=session.id)
            m["usage_after"] = dump(s.usage)
            marks["turns"].append(m)
            save(RAW / f"{name}-session-after-{label}.json", s)
            print(f"--- {label}: idle at {m['idle']}s ({m.get('stop_reason')}); usage {json.dumps(m['usage_after'])}")
            if m.get("stop_reason") != "end_turn":
                break
    marks["outputs"] = download(session.id, name)
    (RAW / f"{name}-marks.json").write_text(json.dumps(marks, indent=1, default=str))
    print(json.dumps({k: v for k, v in marks.items() if k != "turns"}, default=str))


def download(sid, name, wait=15):
    """The session's file list also holds copies of the uploaded inputs, and an output can take over 3 s to appear:
    wait, then keep the newest file per name."""
    time.sleep(wait)
    newest = {}
    for f in client.beta.files.list(scope_id=sid, betas=["managed-agents-2026-04-01"]).data:
        if f.filename not in newest or str(f.created_at) > str(newest[f.filename].created_at):
            newest[f.filename] = f
    od = OUT / name
    od.mkdir(parents=True, exist_ok=True)
    for f in newest.values():
        client.beta.files.download(f.id).write_to_file(od / f.filename)
    return [{"name": f.filename, "id": f.id, "bytes": f.size_bytes, "created_at": str(f.created_at)} for f in newest.values()]


def followup(name, label, text):
    """One more turn in the same session (e.g. after the 5-minute cache expired); appends to the same logs."""
    mp = RAW / f"{name}-marks.json"
    marks = json.loads(mp.read_text())
    sid = marks["session_id"]
    before = dump(client.beta.sessions.retrieve(session_id=sid).usage)
    with open(RAW / f"{name}-events.jsonl", "a") as log:
        m = turn(sid, text, log, time.monotonic(), label)
    s = client.beta.sessions.retrieve(session_id=sid)
    m["usage_before"], m["usage_after"] = before, dump(s.usage)
    save(RAW / f"{name}-session-after-{label}.json", s)
    marks["turns"].append(m)
    marks["outputs"] = download(sid, name)
    mp.write_text(json.dumps(marks, indent=1, default=str))
    print(f"--- {label}: idle at {m['idle']}s ({m.get('stop_reason')}); requests {m['requests']}")
    print(f"usage before {json.dumps(before)}\nusage after  {json.dumps(m['usage_after'])}")


def usage(name):
    sid = json.loads((RAW / f"{name}-marks.json").read_text())["session_id"]
    s = client.beta.sessions.retrieve(session_id=sid)
    row = {"at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "status": s.status, "usage": dump(s.usage),
           "stats": dump(getattr(s, "stats", None))}
    with open(RAW / f"{name}-usage.jsonl", "a") as f:
        f.write(json.dumps(row, default=str) + "\n")
    print(json.dumps(row, default=str))


if __name__ == "__main__":
    RAW.mkdir(exist_ok=True)
    cmd, *args = sys.argv[1:] or ["?"]
    {"setup": setup, "run": run, "usage": usage, "followup": followup}.get(cmd, lambda *_: sys.exit(__doc__))(*args)
