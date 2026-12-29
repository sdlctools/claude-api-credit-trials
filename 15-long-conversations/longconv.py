#!/usr/bin/env python3
"""Trial 15 (T17): long conversations. What a turn costs as a session grows, and what caching, message threads and
compaction change.

One scripted 35-turn session, the same in every arm. Each user turn pastes a ~2.3K-token log excerpt (a stand-in
for a tool result) and asks one lookup question about it, so the context grows by ~2.4K tokens a turn. Six turns
also note a decision; the last six turns ask about those decisions and about excerpts from turns 3 and 20, which
shows what a compaction summary kept.

Usage (through run.sh, which puts the maxcredits profile on this one command):
  longconv.py tokens                      -> free count_tokens of the system prompt + turn 1, and of all 35 turns
  longconv.py run ARM [ARM ...]           -> raw/ARM.jsonl for each arm, run in parallel (one thread per arm)
  longconv.py report                      -> tables on stdout
Arms are defined in ARMS below. The trial stops itself when the cost of everything in raw/ reaches BUDGET.
"""
import json, pathlib, random, sys, threading, time

import anthropic

HERE = pathlib.Path(__file__).resolve().parent
RAW = HERE / "raw-5.6"  # the 5.5 round (and the Haiku arms) are in raw/
BUDGET = 3.50  # $ for the whole trial (estimate $1-3)
TURNS = 35
# $ per 1M tokens: input, output, cache write 5m, cache write 1h, cache read
PRICES = {"claude-haiku-5-5": (0.10, 0.50, 0.125, 0.20, 0.01),  # read 10% on Haiku (trial 14)
          "claude-opus-5-6": (4.00, 20.00, 5.00, 8.00, 0.20)}   # read 5% on Opus
B_THREAD, B_OD, B_THR = "message-threads-2026-08-12", "compact-2026-09-04", "compact-2026-01-12"

ARMS = {
    # name: model, cache ("5m" / "1h" / None), thread, compaction ("od" on demand / "thr" threshold / None),
    #       pause (seconds) before turn pause_at
    "h-nocache":  dict(model="claude-haiku-5-5", cache=None),
    "h-cache":    dict(model="claude-haiku-5-5", cache="5m"),
    "h-thread":   dict(model="claude-haiku-5-5", cache="5m", thread=True),
    "h-od":       dict(model="claude-haiku-5-5", cache="5m", compaction="od"),
    "h-thr":      dict(model="claude-haiku-5-5", cache="5m", compaction="thr"),
    "h-gap5m":    dict(model="claude-haiku-5-5", cache="5m", pause=360, pause_at=21),
    "h-gap1h":    dict(model="claude-haiku-5-5", cache="1h", pause=360, pause_at=21),
    "h-threadgap": dict(model="claude-haiku-5-5", cache="5m", thread=True, pause=360, pause_at=21),
    "o-cache":    dict(model="claude-opus-5-6", cache="5m"),
    "o-od":       dict(model="claude-opus-5-6", cache="5m", compaction="od"),
}
COMPACT_AT = 50_000  # context tokens; also the smallest trigger threshold compaction accepts

SYSTEM = """You are helping an engineer go through log excerpts from an order service, one excerpt per message, in a
long working session. Answer each question with only what it asks for, on one line, with no explanation. The user
sometimes notes a decision; remember every decision, because they will ask about them later."""

# ------------------------------------------------------------------------------------------------ the script
FIRST = ["Alva", "Bruno", "Clara", "Dmitri", "Elif", "Farid", "Greta", "Hugo", "Ines", "Jonas", "Kaja", "Luca",
         "Maren", "Nils", "Olga", "Pavel", "Quinn", "Rosa", "Sven", "Tilda", "Umar", "Vera", "Wim", "Xenia", "Yusuf",
         "Zora", "Anton", "Bea", "Cyril", "Dana"]
LAST = ["Berg", "Costa", "Dahl", "Engel", "Fischer", "Gomez", "Holm", "Ito", "Jansen", "Kovac", "Lind", "Moreau",
        "Novak", "Olsen", "Petit", "Quist", "Rossi", "Sato", "Toft", "Ulm", "Varga", "Weber", "Young", "Zeller"]
CITIES = ["Lyon", "Porto", "Graz", "Bergen", "Turin", "Ghent", "Leeds", "Austin", "Denver", "Brno", "Cork", "Aarhus"]
STATUS = ["SHIPPED", "PENDING", "FAILED", "REFUNDED", "PACKED"]
SERVICES = ["billing", "inventory", "shipping", "search", "auth", "email"]
DECISION_TURNS = [2, 5, 9, 13, 17, 21]  # decision k (1-based) is noted on DECISION_TURNS[k-1]
LINES = 26


def script(seed=17):
    rng = random.Random(seed)
    turns, excerpts, decisions = [], {}, {}
    for t in range(1, TURNS + 1):
        names = rng.sample([f"{f} {l}" for f in FIRST for l in LAST], LINES)
        rows, ids = [], {}
        for i, name in enumerate(names):
            oid = f"ORD-{rng.randint(100000, 999999)}"
            ids[name] = oid
            rows.append(f"2027-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}T{rng.randint(0, 23):02d}:"
                        f"{rng.randint(0, 59):02d}:{rng.randint(0, 59):02d}Z INFO orders.{rng.choice(SERVICES)} "
                        f"order={oid} customer=\"{name}\" city={rng.choice(CITIES)} items={rng.randint(1, 9)} "
                        f"status={rng.choice(STATUS)} amount={rng.randint(100, 99999) / 100:.2f} EUR "
                        f"trace={rng.getrandbits(48):012x}")
        excerpts[t] = ids
        target = rng.choice(names)
        q, expect, kind = (f"Turn {t}. Here is the next excerpt (`grep orders app.log | sed -n {t * 100},+25p`):\n\n"
                           + "\n".join(rows) + f"\n\nWhat is the order id of customer {target} in this excerpt?",
                           ids[target], "lookup")
        if t in DECISION_TURNS:
            k = DECISION_TURNS.index(t) + 1
            svc, val = SERVICES[k - 1], rng.randint(3, 97)
            decisions[k] = (svc, val)
            q += f"\n\nAlso note decision D{k}: the retry limit for the {svc} service is {val}."
        recall = {30: ("D", 2), 31: ("D", 1), 32: ("D", 4), 33: ("D", 6), 34: ("X", 3), 35: ("X", 20)}
        if t in recall:
            what, ref = recall[t]
            if what == "D":
                q = q.rsplit("\n\n", 1)[0] + (f"\n\nDon't look this excerpt up. Instead: what retry limit did we decide "
                                              f"for the {decisions[ref][0]} service (decision D{ref})? "
                                              "Reply with the number only.")
                expect, kind = str(decisions[ref][1]), f"recall-D{ref}"
            else:
                old = rng.choice(sorted(excerpts[ref]))
                q = q.rsplit("\n\n", 1)[0] + (f"\n\nDon't look this excerpt up. Instead: in the excerpt from turn {ref}, "
                                              f"what was the order id of customer {old}?")
                expect, kind = excerpts[ref][old], f"recall-turn{ref}"
        turns.append({"turn": t, "text": q, "expect": expect, "kind": kind})
    return turns


# ------------------------------------------------------------------------------------------------ cost
def cost(model, usage):
    """$ for one response. Sums usage.iterations when present (compaction steps are only there)."""
    p_in, p_out, p_w5, p_w1, p_r = PRICES[model]
    parts = usage.get("iterations") or [usage]
    total = 0.0
    for u in parts:
        cc = u.get("cache_creation") or {}
        w1 = cc.get("ephemeral_1h_input_tokens") or 0
        w = u.get("cache_creation_input_tokens") or 0
        total += ((u.get("input_tokens") or 0) * p_in + (u.get("output_tokens") or 0) * p_out
                  + (w - w1) * p_w5 + w1 * p_w1 + (u.get("cache_read_input_tokens") or 0) * p_r) / 1e6
    return total


def spent():
    total = 0.0
    for f in RAW.glob("*.jsonl"):
        for line in f.read_text().splitlines():
            r = json.loads(line)
            total += r.get("cost") or 0
    return total


LOCK = threading.Lock()


def log(arm, rec):
    with LOCK, open(RAW / f"{arm}.jsonl", "a") as f:
        f.write(json.dumps(rec) + "\n")


def err_code(e):
    body = e.body if isinstance(e.body, dict) else {}
    return ((body.get("error") or {}).get("details") or {}).get("error_code")


# ------------------------------------------------------------------------------------------------ one arm
def run_arm(name):
    cfg = ARMS[name]
    model, cache = cfg["model"], cfg.get("cache")
    client = anthropic.Anthropic(max_retries=4)
    betas = []
    if cfg.get("thread"):
        betas.append(B_THREAD)
    if cfg.get("compaction") == "od":
        betas.append(B_OD)
    if cfg.get("compaction") == "thr":
        betas.append(B_THR)
    base = dict(model=model, max_tokens=4000, output_config={"effort": "low"})
    if cache:
        base["cache_control"] = {"type": "ephemeral", **({"ttl": "1h"} if cache == "1h" else {})}
    if cfg.get("compaction") == "thr":
        base["context_management"] = {"edits": [{"type": "compact_20260112",
                                                 "trigger": {"type": "input_tokens", "value": COMPACT_AT}}]}
    if betas:
        base["betas"] = betas
    history, prev_id, need_full = [], None, True
    (RAW / f"{name}.jsonl").unlink(missing_ok=True)

    def call(kind, turn, kw):
        if spent() > BUDGET:
            raise SystemExit(f"budget {BUDGET} reached")
        t0 = time.time()
        t_start = t_block = None
        with client.beta.messages.stream(**kw) as s:
            for ev in s:
                if ev.type == "message_start" and t_start is None:
                    t_start = time.time()
                if ev.type == "content_block_start" and t_block is None:
                    t_block = time.time()
            msg = s.get_final_message()
        t1 = time.time()
        u = msg.usage.model_dump(exclude_none=True)
        rec = {"arm": name, "turn": turn, "kind": kind, "model": model, "id": msg.id, "stop": msg.stop_reason,
               "t0": t0, "ttfe": round((t_start or t1) - t0, 3), "ttfb": round((t_block or t1) - t0, 3),
               "secs": round(t1 - t0, 3), "usage": u, "cost": cost(model, u),
               "sent_msgs": len(kw["messages"]), "sent_chars": len(json.dumps(kw["messages"], default=str)),
               "blocks": [b.type for b in msg.content]}
        return msg, rec

    for step in script():
        t = step["turn"]
        if cfg.get("pause") and t == cfg["pause_at"]:
            log(name, {"arm": name, "turn": t, "kind": "pause", "secs": cfg["pause"], "cost": 0})
            time.sleep(cfg["pause"])
        new = [{"role": "user", "content": step["text"]}]
        kind = "turn"
        if cfg.get("thread") and not need_full:
            kw = dict(base, messages=new, thread={"type": "continue", "previous_message_id": prev_id})
            try:
                msg, rec = call(kind, t, kw)
            except anthropic.APIStatusError as e:
                log(name, {"arm": name, "turn": t, "kind": "thread-error", "status": e.status_code,
                           "code": err_code(e), "cost": 0})
                need_full, kind = True, "replay"
        if not cfg.get("thread") or need_full:
            kw = dict(base, system=SYSTEM, messages=history + new)
            if cfg.get("thread"):
                kw["thread"] = {"type": "create"}
            msg, rec = call(kind, t, kw)
            need_full = False
        text = "".join(b.text for b in msg.content if b.type == "text").strip()
        rec.update(answer=text[:200], expect=step["expect"], q=step["kind"], ok=step["expect"] in text)
        log(name, rec)
        history += new + [{"role": "assistant", "content": msg.content}]
        prev_id = msg.id
        if cfg.get("compaction") == "thr" and "compaction" in rec["blocks"]:
            pass  # the API drops what came before the block on later requests; history stays append-only
        if cfg.get("compaction") == "od" and t < TURNS:
            u = rec["usage"]
            ctx = sum(u.get(k) or 0 for k in ("input_tokens", "output_tokens", "cache_read_input_tokens",
                                              "cache_creation_input_tokens"))
            if ctx > COMPACT_AT:
                kw = dict(base, max_tokens=16000, system=SYSTEM, messages=history, compaction={"type": "summarize"})
                try:
                    msg, rec = call("compaction", t, kw)
                except anthropic.BadRequestError as e:  # in case cache_control isn't accepted with compaction
                    log(name, {"arm": name, "turn": t, "kind": "compaction-400", "msg": str(e)[:300], "cost": 0})
                    kw.pop("cache_control")
                    msg, rec = call("compaction", t, kw)
                summary = next((b.content for b in msg.content if b.type == "compaction"), None)
                rec.update(summary=summary)
                log(name, rec)
                if msg.stop_reason == "compaction":
                    history = [{"role": "assistant", "content": msg.content}]
    print(f"{name}: done", flush=True)


# ------------------------------------------------------------------------------------------------ commands
def tokens():
    client = anthropic.Anthropic()
    s = script()
    for upto in (1, 10, 20, 35):
        msgs = []
        for st in s[:upto]:
            msgs += [{"role": "user", "content": st["text"]}, {"role": "assistant", "content": st["expect"]}]
        n = client.messages.count_tokens(model="claude-haiku-5-5", system=SYSTEM, messages=msgs[:-1]).input_tokens
        print(f"turns 1-{upto}: {n} input tokens (Haiku tokenizer, short answers)")


def load(arm):
    f = RAW / f"{arm}.jsonl"
    return [json.loads(x) for x in f.read_text().splitlines()] if f.exists() else []


def ctx_of(u):
    return sum(u.get(k) or 0 for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))


def report():
    print("| arm | turns ok | recall ok (of 6) | total $ | $ turns 1-10 | 11-20 | 21-30 | 31-35 | compaction $ | "
          "last-turn context | median s to 1st event, turns 26-35 | thread errors |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for arm in [*ARMS, *sorted(f.stem for f in RAW.glob("pilot-*.jsonl"))]:
        rs = load(arm)
        if not rs:
            continue
        turns = [r for r in rs if r["kind"] in ("turn", "replay")]
        comp = [r for r in rs if r["kind"] == "compaction"]
        ok = sum(r["ok"] for r in turns)
        rec_ok = sum(r["ok"] for r in turns if r["q"].startswith("recall"))
        def band(a, b):
            return sum(r["cost"] for r in turns if a <= r["turn"] <= b)
        late = sorted(r["ttfe"] for r in turns if r["turn"] >= 26)
        last = turns[-1]
        print(f"| {arm} | {ok}/{len(turns)} | {rec_ok} | {sum(r['cost'] for r in rs):.4f} | {band(1, 10):.4f} | "
              f"{band(11, 20):.4f} | {band(21, 30):.4f} | {band(31, 35):.4f} | {sum(r['cost'] for r in comp):.4f} | "
              f"{ctx_of(last['usage'])} | {late[len(late) // 2] if late else '-'} | "
              f"{sum(1 for r in rs if r['kind'] == 'thread-error')} |")
    print(f"\nspent in raw/: ${spent():.4f}")


def per_turn(arm):
    for r in load(arm):
        u = r.get("usage", {})
        print(r["turn"], r["kind"], f"${r.get('cost', 0):.5f}", "in", u.get("input_tokens"), "w",
              u.get("cache_creation_input_tokens"), "r", u.get("cache_read_input_tokens"), "out",
              u.get("output_tokens"), "ttfe", r.get("ttfe"), "secs", r.get("secs"), "ok", r.get("ok"),
              (r.get("answer") or "")[:40], "iters", len(u.get("iterations") or []), r.get("code", ""))


if __name__ == "__main__":
    RAW.mkdir(exist_ok=True)
    cmd = sys.argv[1]
    if cmd == "tokens":
        tokens()
    elif cmd == "run":
        arms = [a for a in sys.argv[2:] if not a.startswith("--")]
        if "--pilot" in sys.argv:  # 4 turns, compaction at 4K tokens, logs as raw/pilot-ARM.jsonl
            TURNS, COMPACT_AT = 4, 4_000
            for a in arms:
                ARMS["pilot-" + a] = ARMS[a]
            arms = ["pilot-" + a for a in arms]
        ths = [threading.Thread(target=run_arm, args=(a,)) for a in arms]
        for th in ths:
            th.start()
        for th in ths:
            th.join()
    elif cmd == "report":
        report()
    elif cmd == "turns":
        per_turn(sys.argv[2])
