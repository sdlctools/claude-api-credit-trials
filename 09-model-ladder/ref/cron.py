from datetime import datetime, timedelta

_RANGES = [(0, 59), (0, 23), (1, 31), (1, 12), (0, 7)]


def _field(text, lo, hi):
    vals = set()
    for item in text.split(","):
        if not item:
            raise ValueError("empty item")
        rng, _, step = item.partition("/")
        if _:
            if not step.isdigit() or int(step) == 0:
                raise ValueError("bad step")
            step = int(step)
        else:
            step = 1
        if rng == "*":
            a, b = lo, hi
        elif "-" in rng:
            a, _, b = rng.partition("-")
            if not (a.isdigit() and b.isdigit()):
                raise ValueError("bad range")
            a, b = int(a), int(b)
            if a > b:
                raise ValueError("reversed range")
        elif rng.isdigit():
            a = b = int(rng)
            if _:
                b = hi
        else:
            raise ValueError("bad value")
        if not (lo <= a <= hi and lo <= b <= hi):
            raise ValueError("out of range")
        vals.update(range(a, b + 1, step))
    return vals


def next_fire(expr, after):
    parts = expr.split()
    if len(parts) != 5:
        raise ValueError("need 5 fields")
    mins, hours, doms, months, dows = (_field(p, *r) for p, r in zip(parts, _RANGES))
    if 7 in dows:
        dows = dows | {0}
    dom_star, dow_star = parts[2] == "*", parts[4] == "*"
    t = after.replace(second=0, microsecond=0) + timedelta(minutes=1)
    end = after + timedelta(days=366 * 5)
    while t <= end:
        if t.month not in months:
            t = (t.replace(day=1, hour=0, minute=0) + timedelta(days=32)).replace(day=1)
            continue
        dom_ok, dow_ok = t.day in doms, (t.weekday() + 1) % 7 in dows
        day_ok = dom_ok and dow_ok if (dom_star or dow_star) else (dom_ok or dow_ok)
        if not day_ok:
            t = t.replace(hour=0, minute=0) + timedelta(days=1)
            continue
        if t.hour not in hours:
            t = t.replace(minute=0) + timedelta(hours=1)
            continue
        if t.minute not in mins:
            t += timedelta(minutes=1)
            continue
        return t
    raise ValueError("no match within 5 years")
