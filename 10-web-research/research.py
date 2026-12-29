#!/usr/bin/env python3
"""Trial 10 (T12): web search + web fetch on the credit.

Usage (through run.sh, which puts the maxcredits profile on this one command):
  research.py run <job> <config>     -> raw/<job>-<config>.json  (every response of the turn, usage, cost)
  research.py summary                -> one line per run: searches, fetches, tokens, cost, time

Jobs: `facts` (4 questions with known answers) and `survey` (a cited research report).
Configs: model + effort + whether dynamic filtering is on (default for the 20260318 tools) or off (`direct`).
"""
import json, pathlib, sys, time

import anthropic

HERE = pathlib.Path(__file__).resolve().parent
RAW = HERE / "raw-5.6"  # the 5.5 round (and the Haiku runs) are in raw/

PRICES = {"claude-haiku-5-5": (0.10, 0.50), "claude-sonnet-5-6": (2.0, 10.0), "claude-opus-5-6": (4.0, 20.0),
          "claude-opus-5-5": (4.0, 20.0)}
CACHE_READ = {"claude-haiku-5-5": 0.10, "claude-sonnet-5-6": 0.05, "claude-opus-5-6": 0.05, "claude-opus-5-5": 0.05}
SEARCH_USD = 0.01  # $10 per 1,000 searches; web fetch has no fee beyond tokens

CONFIGS = {
    "haiku-low": ("claude-haiku-5-5", "low", True), "haiku-high": ("claude-haiku-5-5", "high", True),
    "sonnet-high": ("claude-sonnet-5-6", "high", True),
    "opus-medium": ("claude-opus-5-6", "medium", True), "opus-medium-direct": ("claude-opus-5-6", "medium", False),
    "opus55-medium": ("claude-opus-5-5", "medium", True),  # same-day control for the 5.6 round
    # repeats of the 5.6 round's survey: one run per config is too noisy to rank them
    "opus-medium-2": ("claude-opus-5-6", "medium", True), "opus55-medium-2": ("claude-opus-5-5", "medium", True),
    "haiku-high-2": ("claude-haiku-5-5", "high", True), "haiku-high-3": ("claude-haiku-5-5", "high", True),
    "sonnet-high-2": ("claude-sonnet-5-6", "high", True),
    "haiku-high-nocache": ("claude-haiku-5-5", "high", True),  # same as haiku-high, without top-level cache_control
}

FACTS = """Answer these four questions using web search; cite your sources.
1. On the Claude API, what does Anthropic's web search tool cost per 1,000 searches, in US dollars?
2. Does Anthropic's web fetch tool charge anything per fetch beyond token costs (yes or no)?
3. In a web search citation (`web_search_result_location`), at most how many characters of `cited_text` are returned?
4. What is the newest stable Python 3 release (version number) listed on python.org today?

End with one line of JSON and nothing after it:
{"q1_usd": <number>, "q2_extra_charge": <true|false>, "q3_max_chars": <integer>, "q4_python": "<version>"}"""

SURVEY = """Research the open-source tools that archive, search, browse or analyse Claude Code session transcripts
(the JSONL files Claude Code writes under ~/.claude/projects). Find as many distinct tools as you can; aim for 8 or
more. Prefer tools with a public source repository.

For each tool give: its name; the URL of its source repository; what it does, in one sentence; its main language;
its license; and the date of its latest release or commit, if you can find it. Cite a source for each tool.

Then end with a short comparison (at most 150 words): the features most of them share, and a gap none of them fills.

After the report, add one line of JSON and nothing after it, listing every tool:
{"tools": [{"name": "...", "repo": "https://...", "language": "...", "license": "...", "last_activity": "YYYY-MM-DD or unknown"}]}"""

JOBS = {"facts": (FACTS, 5, 3), "survey": (SURVEY, 10, 10)}  # prompt, search max_uses, fetch max_uses


def tools(direct, searches, fetches):
    extra = {"allowed_callers": ["direct"]} if direct else {}
    return [
        {"type": "web_search_20260318", "name": "web_search", "max_uses": searches, **extra},
        {"type": "web_fetch_20260318", "name": "web_fetch", "max_uses": fetches, "max_content_tokens": 15000,
         "citations": {"enabled": True}, **extra},
    ]


def cost(model, u):
    pin, pout = PRICES[model]
    return (u.get("input_tokens", 0) * pin + u.get("output_tokens", 0) * pout
            + (u.get("cache_creation_input_tokens") or 0) * pin * 1.25
            + (u.get("cache_read_input_tokens") or 0) * pin * CACHE_READ[model]) / 1e6


def run(job, cfg):
    model, effort, dynamic = CONFIGS[cfg]
    prompt, n_search, n_fetch = JOBS[job]
    client = anthropic.Anthropic(max_retries=4)
    messages = [{"role": "user", "content": prompt}]
    params = dict(model=model, max_tokens=64000, output_config={"effort": effort},
                  tools=tools(not dynamic, n_search, n_fetch))
    if not cfg.endswith("nocache"):
        params["cache_control"] = {"type": "ephemeral"}
    responses, container = [], None
    t0 = time.monotonic()
    for _ in range(8):  # the first request plus up to 7 pause_turn resumes
        extra = {"container": container} if container else {}
        with client.messages.stream(messages=messages, **params, **extra) as s:
            msg = s.get_final_message()
        d = msg.model_dump(mode="json")
        responses.append(d)
        if d.get("container"):
            container = d["container"]["id"]
        if msg.stop_reason != "pause_turn":
            break
        messages.append({"role": "assistant", "content": d["content"]})
    wall = time.monotonic() - t0

    tot = {"input_tokens": 0, "output_tokens": 0, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0,
           "web_search_requests": 0, "web_fetch_requests": 0}
    for d in responses:
        u = d["usage"]
        for k in ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"):
            tot[k] += u.get(k) or 0
        st = u.get("server_tool_use") or {}
        tot["web_search_requests"] += st.get("web_search_requests") or 0
        tot["web_fetch_requests"] += st.get("web_fetch_requests") or 0
    token_cost = cost(model, tot)
    search_cost = tot["web_search_requests"] * SEARCH_USD
    out = {"job": job, "config": cfg, "model": model, "effort": effort, "dynamic_filtering": dynamic,
           "wall_s": round(wall, 1), "requests": len(responses), "stop_reason": responses[-1]["stop_reason"],
           "usage": tot, "token_cost_usd": round(token_cost, 5), "search_cost_usd": round(search_cost, 4),
           "cost_usd": round(token_cost + search_cost, 5), "responses": responses}
    RAW.mkdir(exist_ok=True)
    (RAW / f"{job}-{cfg}.json").write_text(json.dumps(out, indent=1))
    print(line(out))


def line(o):
    u = o["usage"]
    return (f"{o['job']:7} {o['config']:19} {o['stop_reason']:9} req {o['requests']} search {u['web_search_requests']:2} "
            f"fetch {u['web_fetch_requests']:2} in {u['input_tokens']:7,} cw {u['cache_creation_input_tokens']:7,} "
            f"cr {u['cache_read_input_tokens']:8,} out {u['output_tokens']:6,} {o['wall_s']:6.1f}s "
            f"tokens ${o['token_cost_usd']:.4f} + searches ${o['search_cost_usd']:.2f} = ${o['cost_usd']:.4f}")


def summary():
    for f in sorted(RAW.glob("*-*.json")):
        print(line(json.loads(f.read_text())))


if __name__ == "__main__":
    if sys.argv[1] == "run":
        run(sys.argv[2], sys.argv[3])
    else:
        summary()
