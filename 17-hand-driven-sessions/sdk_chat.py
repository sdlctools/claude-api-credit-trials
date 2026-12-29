#!/usr/bin/env python3
"""A chat on the Agent SDK: one Claude Code child stays open for the whole conversation and asks before it acts.

  ./run.sh sdk <name> [--cwd DIR] [--model M] [--ttl 5m|1h] [--session-cap USD] [--script turns.json]

Start it again with the same name to go on with the session. Commands: /cost, /quit. Ctrl-C stops the running turn.
Enter sends, Alt+Enter starts a new line, and a multi-line paste is one message.
Reading in the folder and harmless commands (ls, cat…) just run; an edit or any other command asks first: y (once), a (always in this
session: all edits, or this exact command), or anything else as the reason for no.
"""
import argparse, asyncio, signal, sys, time

from claude_agent_sdk import (AssistantMessage, ClaudeAgentOptions, ClaudeSDKClient, PermissionResultAllow,
                              PermissionResultDeny, ResultMessage, TextBlock, ToolUseBlock, UserMessage)

import common as C


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("name"); ap.add_argument("--cwd", default="."); ap.add_argument("--model", default="claude-opus-5-6")
    ap.add_argument("--ttl", choices=["5m", "1h"], default="1h"); ap.add_argument("--script", help="send the messages of a JSON file; every edit and command is approved")
    ap.add_argument("--say", metavar="TEXT", help="send one message, print the answer and exit")
    ap.add_argument("--allow", action="append", default=[], metavar="Edit|Write|'Bash:<exact command>'",
                    help="approve this without asking, in this session from now on")
    ap.add_argument("--session-cap", type=float, default=3.0)
    a = ap.parse_args()
    C.check_env()
    s = C.Session(a.name, "sdk", a.cwd, a.model)
    s.meta["allow"] = list(dict.fromkeys(s.meta["allow"] + a.allow)); s.save()
    asked, keys, work = [], C.Keyboard(), C.Working()
    ask_lock = asyncio.Lock()  # two calls at once: one question at a time

    async def approve(tool, inp, ctx):
        what = inp.get("command") or inp.get("file_path") or str(inp)[:200]
        asked.append({"tool": tool, "what": what[:300], "full": what})
        key = f"Bash:{what}" if tool == "Bash" else tool  # "always" for a command means that command, not the shell
        if a.script or key in s.meta["allow"]:
            return PermissionResultAllow(updated_input=inp)
        if not sys.stdin.isatty():
            work.say(f"  refused, nobody to ask: {tool}: {what}   (--allow '{key}')")
            return PermissionResultDeny(message="Refused: nobody is at the keyboard to approve it. Don't look for a way around it.")
        async with ask_lock:
            return await ask(tool, inp, what, key)

    async def ask(tool, inp, what, key):
        work.stop()
        print(f"\033[33m  {tool}: {what}\033[0m", flush=True)
        if tool == "Edit":
            print("\033[31m- " + inp.get("old_string", "").replace("\n", "\n- ") + "\033[0m\n\033[32m+ "
                  + inp.get("new_string", "").replace("\n", "\n+ ") + "\033[0m")
        elif tool == "Write":
            text = inp.get("content", "").splitlines()
            print("\033[32m+ " + "\n+ ".join(text[:40]) + (f"\n+ … {len(text) - 40} more lines" if len(text) > 40 else "") + "\033[0m")
        keys.on()
        try:
            answer = (await C.PromptSession().prompt_async("  allow? [y = once, a = always, or why not] ")).strip()
        finally:
            keys.off()
        work.start()
        if answer.lower() in ("y", "yes"):
            return PermissionResultAllow(updated_input=inp)
        if answer.lower() == "a":
            s.meta["allow"].append(key); s.save()
            return PermissionResultAllow(updated_input=inp)
        return PermissionResultDeny(message=f"The user refused this call: {answer}" if answer else "The user refused this call.")

    opts = ClaudeAgentOptions(
        model=s.meta["model"], cwd=s.meta["cwd"], resume=s.meta["id"], tools=C.TOOLS,
        can_use_tool=approve, setting_sources=[], strict_mcp_config=True, max_budget_usd=a.session_cap,
        system_prompt={"type": "preset", "preset": "claude_code"},
        env={"CLAUDE_CONFIG_DIR": str(s.config), ("ENABLE_PROMPT_CACHING_1H" if a.ttl == "1h" else "FORCE_PROMPT_CACHING_5M"): "1"})
    print(f"Agent SDK | {s.meta['model']} | {s.meta['cwd']} | {'session ' + s.meta['id'] if s.meta['id'] else 'new session'}\n")

    keys.off()  # while Claude Code starts
    counter = asyncio.create_task(work.run())  # noqa: F841  (kept, or it is collected)
    async with ClaudeSDKClient(options=opts) as client:
        async def turn(text):
            if s.meta["spent"] >= a.session_cap - 0.01:
                sys.exit(f"Session cap ${a.session_cap} reached.")
            t0, first, reqs, result, calls = time.time(), None, {}, None, {}
            asked.clear()
            keys.off()
            work.start()
            loop = asyncio.get_running_loop()
            loop.add_signal_handler(signal.SIGINT, lambda: asyncio.ensure_future(client.interrupt()))
            await client.query(text)
            async for m in client.receive_response():
                if isinstance(m, AssistantMessage):
                    first = first or time.time()
                    if m.usage:
                        reqs[m.message_id] = m.usage
                    for b in m.content:
                        if isinstance(b, TextBlock):
                            work.say(b.text)
                        elif isinstance(b, ToolUseBlock):
                            calls[b.id] = f"{b.name}: {b.input.get('command') or b.input.get('file_path') or ''}"
                elif isinstance(m, UserMessage) and isinstance(m.content, list):
                    # Named once it has run, and only if you weren't asked about it: then it is on the screen already.
                    for b in m.content:
                        what = calls.pop(getattr(b, "tool_use_id", None), None)
                        if what and what not in {f"{x['tool']}: {x['full']}" for x in asked}:
                            work.say(f"\033[2m  {C.one_line(what)}\033[0m")
                elif isinstance(m, ResultMessage):
                    result = m
            loop.remove_signal_handler(signal.SIGINT)
            work.stop()
            keys.on()
            s.meta["id"] = result.session_id
            rec = C.turn_record(text, s.meta["model"], list(reqs.values()), result.total_cost_usd, t0, first, result.result,
                                result.permission_denials, {"usage": result.usage, "model_usage": result.model_usage,
                                                            "subtype": result.subtype, "ttl": a.ttl, "asked": [{"tool": x["tool"], "what": x["what"]} for x in asked]})
            rec["cost"] = round(C.cost_of(s.meta["model"], result.usage), 6)
            C.footer(s.log(rec))
            return result.subtype == "success"

        if a.say:
            return await turn(a.say)
        if a.script:
            for text in C.script_turns(a.script):
                await turn(text)
            return True
        keys.on()
        prompt = C.prompt_session()
        while True:
            try:
                text = (await prompt.prompt_async("> ")).strip()
            except (EOFError, KeyboardInterrupt):
                print(); break
            if text in ("/quit", "/exit", "quit", "exit", "q"):
                break
            if text == "/cost":
                print(f"{s.meta['turns']} turns, ${s.meta['spent']:.3f}")
            elif text:
                await turn(text)
    return True


if __name__ == "__main__":
    sys.exit(0 if asyncio.run(main()) else 1)
