#!/usr/bin/env python3
"""Trial 16 (T16): fast mode on Opus 5.5. How much faster is it, what does it cost, and does it share the cache?

Every request is streamed and timed: time to the message_start event (TTFB), to the first content block, to the first
text delta, and to the end. Output speed = output tokens / (end - first content block). Fast and standard requests
alternate, one at a time, so both see the same load.

Usage (through run.sh, which puts the maxcredits profile on this one command):
  fast.py probe          -> one tiny fast request: is fast mode open to this org? usage.speed, fast-limit headers
  fast.py tokens         -> free count_tokens of the long-input prompt
  fast.py run SET [...]  -> raw/SET.jsonl; SET is long (long output), short (short answer), cache (long input)
  fast.py report         -> tables on stdout
The trial stops itself when the cost of everything in raw/ reaches BUDGET.
"""
import json, pathlib, random, sys, time, uuid

import anthropic

HERE = pathlib.Path(__file__).resolve().parent
RAW = HERE / "raw"
BUDGET = 1.80  # $ for the whole trial (estimate ~$1)
MODEL = "claude-opus-5-5"
# Opus 5.5 standard $ per 1M: input, output, cache write 5m, cache read. Fast mode is 2x on all of them (docs:
# caching multipliers apply on top of fast pricing).
STD = (4.00, 20.00, 5.00, 0.20)
REPS = 3

LONG = """Write a complete, self-contained Python module `ratelimit.py` that implements a token-bucket rate limiter
with these parts: a `TokenBucket` class (capacity, refill rate per second, thread-safe `acquire(n=1, block=True,
timeout=None)` and `try_acquire(n=1)`), a `KeyedLimiter` that keeps one bucket per key with an LRU cap on the number
of keys, a `@rate_limited(limiter, key_func)` decorator, and an injectable clock for testing. Then write a pytest file
`test_ratelimit.py` with at least 12 tests covering refill, blocking with timeout, the LRU eviction and the decorator,
using a fake clock. Output only the two files as code blocks, with docstrings, no other prose. About 250 lines in
total."""

SHORT = "In one sentence: why does a token bucket allow short bursts while a leaky bucket does not?"


def log_lines(rng, n):
    first = ["Alva", "Bruno", "Clara", "Dmitri", "Elif", "Farid", "Greta", "Hugo", "Ines", "Jonas", "Kaja", "Luca",
             "Maren", "Nils", "Olga", "Pavel", "Quinn", "Rosa", "Sven", "Tilda", "Umar", "Vera", "Wim", "Xenia"]
    last = ["Berg", "Costa", "Dahl", "Engel", "Fischer", "Gomez", "Holm", "Ito", "Jansen", "Kovac", "Lind", "Moreau",
            "Novak", "Olsen", "Petit", "Quist", "Rossi", "Sato", "Toft", "Ulm", "Varga", "Weber", "Young", "Zeller"]
    names = rng.sample([f"{f} {l}" for f in first for l in last], n)
    rows, ids = [], {}
    for name in names:
        oid = f"ORD-{rng.randint(100000, 999999)}"
        ids[name] = oid
        rows.append(f"2027-{rng.randint(1, 12):02d}-{rng.randint(1, 28):02d}T{rng.randint(0, 23):02d}:"
                    f"{rng.randint(0, 59):02d}:{rng.randint(0, 59):02d}Z INFO orders.svc order={oid} "
                    f"customer=\"{name}\" items={rng.randint(1, 9)} amount={rng.randint(100, 99999) / 100:.2f} EUR "
                    f"trace={rng.getrandbits(48):012x}")
    return rows, ids


def cache_prompt(nonce, seed):
    """~12K-token log as a cached system block, a varying question after it. nonce makes the prefix new each run."""
    rng = random.Random(seed)
    rows, ids = log_lines(rng, 150)
    system = [{"type": "text", "text": f"[run {nonce}] You answer questions about this order log with only the "
               "value asked for, on one line.\n\n" + "\n".join(rows), "cache_control": {"type": "ephemeral"}}]
    return system, ids, rng


def cost(usage, speed):
    m = 2.0 if speed == "fast" else 1.0
    cw = sum((usage.get("cache_creation") or {}).values()) or usage.get("cache_creation_input_tokens") or 0
    return round(m * (usage["input_tokens"] * STD[0] + usage["output_tokens"] * STD[1] + cw * STD[2]
                      + (usage.get("cache_read_input_tokens") or 0) * STD[3]) / 1e6, 6)


def spent():
    return sum(json.loads(l).get("cost") or 0 for f in RAW.glob("*.jsonl") for l in f.read_text().splitlines())


def log(name, rec):
    with open(RAW / f"{name}.jsonl", "a") as f:
        f.write(json.dumps(rec) + "\n")
    print(json.dumps({k: rec.get(k) for k in ("set", "i", "speed_req", "speed", "ttfb", "t_block", "t_text",
                                               "secs", "otps", "out", "cost", "ok", "error")}), flush=True)


def call(client, name, i, speed, kw, check=None):
    if spent() >= BUDGET:
        sys.exit(f"budget {BUDGET} reached")
    if speed == "fast":
        kw = dict(kw, speed="fast")
    rec = {"set": name, "i": i, "speed_req": speed}
    t0 = time.perf_counter()
    ttfb = t_block = t_text = None
    try:
        with client.messages.stream(model=MODEL, **kw) as s:
            hdr = {k: v for k, v in s.response.headers.items()
                   if k.startswith("anthropic-fast") or k.startswith("anthropic-ratelimit") or k == "request-id"}
            for ev in s:
                now = time.perf_counter() - t0
                if ev.type == "message_start" and ttfb is None:
                    ttfb = now
                elif ev.type == "content_block_start" and t_block is None:
                    t_block = now
                elif ev.type == "content_block_delta" and ev.delta.type == "text_delta" and t_text is None:
                    t_text = now
            msg = s.get_final_message()
    except anthropic.APIStatusError as e:
        rec.update(error=f"{e.status_code} {e.message}"[:400], secs=round(time.perf_counter() - t0, 3), cost=0)
        log(name, rec)
        return rec
    secs = time.perf_counter() - t0
    u = msg.usage.model_dump()
    text = "".join(b.text for b in msg.content if b.type == "text")
    gen = secs - (t_block or 0)
    rec.update(speed=u.get("speed"), ttfb=round(ttfb, 3), t_block=round(t_block or 0, 3),
               t_text=round(t_text or 0, 3), secs=round(secs, 3), out=u["output_tokens"],
               otps=round(u["output_tokens"] / gen, 1) if gen > 0 else None, stop=msg.stop_reason, usage=u,
               cost=cost(u, u.get("speed")), headers=hdr, text=text[:6000], id=msg.id)
    if check is not None:
        rec["ok"] = check(text)
    log(name, rec)
    return rec


def main():
    RAW.mkdir(exist_ok=True)
    client = anthropic.Anthropic(max_retries=0)  # a 429 must show up, not be retried silently
    cmd = sys.argv[1] if len(sys.argv) > 1 else "report"
    if cmd == "probe":
        call(client, "probe", 0, "fast", dict(max_tokens=200, output_config={"effort": "low"},
                                               messages=[{"role": "user", "content": "Reply with just: OK"}]))
    elif cmd == "tokens":
        system, _, _ = cache_prompt("x", 16)
        n = client.messages.count_tokens(model=MODEL, system=system,
                                         messages=[{"role": "user", "content": "q"}]).input_tokens
        print("cache prompt tokens:", n)
    elif cmd == "run":
        for name in sys.argv[2:]:
            run_set(client, name)
    else:
        report()


def run_set(client, name):
    if name == "long":
        kw = dict(max_tokens=16000, output_config={"effort": "low"}, messages=[{"role": "user", "content": LONG}])
        for i in range(REPS):
            for sp in (("fast", "standard") if i % 2 == 0 else ("standard", "fast")):
                call(client, name, i, sp, kw, check=lambda t: "class TokenBucket" in t and "def test_" in t)
    elif name == "short":
        kw = dict(max_tokens=2000, output_config={"effort": "low"}, messages=[{"role": "user", "content": SHORT}])
        for i in range(REPS):
            for sp in (("fast", "standard") if i % 2 == 0 else ("standard", "fast")):
                call(client, name, i, sp, kw, check=lambda t: len(t) > 20)
    elif name == "cache":
        # Per round, a new prefix: standard writes, standard reads, fast (does it read the standard entry?), fast
        # again (reads its own?), standard again (still there?). Two rounds, the second starting with fast.
        for rnd, order in enumerate((("standard", "standard", "fast", "fast", "standard"),
                                     ("fast", "fast", "standard", "standard", "fast"))):
            nonce = uuid.uuid4().hex[:8]
            system, ids, rng = cache_prompt(nonce, 16 + rnd)
            for step, sp in enumerate(order):
                who = rng.choice(sorted(ids))
                kw = dict(max_tokens=2000, output_config={"effort": "low"}, system=system,
                          messages=[{"role": "user", "content": f"What is the order id of customer {who}?"}])
                r = call(client, name, rnd * 10 + step, sp, kw, check=lambda t, o=ids[who]: o in t)
                print("   cache read/write:", (r.get("usage") or {}).get("cache_read_input_tokens"),
                      (r.get("usage") or {}).get("cache_creation_input_tokens"), flush=True)
    else:
        sys.exit(f"unknown set {name}")


def report():
    import statistics as st
    for f in sorted(RAW.glob("*.jsonl")):
        recs = [json.loads(l) for l in f.read_text().splitlines()]
        print(f"\n## {f.stem}")
        for sp in ("fast", "standard"):
            rs = [r for r in recs if r.get("speed_req") == sp and not r.get("error")]
            if not rs:
                continue
            med = lambda k: round(st.median(r[k] for r in rs if r.get(k) is not None), 3)
            print(f"{sp:9} n={len(rs)} ttfb={med('ttfb')} first_block={med('t_block')} first_text={med('t_text')} "
                  f"secs={med('secs')} out={med('out')} otps={med('otps')} cost_sum={sum(r['cost'] for r in rs):.4f} "
                  f"ok={sum(1 for r in rs if r.get('ok'))}/{len(rs)}")
    print(f"\nspent: ${spent():.4f}")


if __name__ == "__main__":
    main()
