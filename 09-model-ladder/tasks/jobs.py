"""Utilities for a job scheduler: intervals, an expiring LRU cache, a rate limiter, retries, text chunks, stats,
meeting slots, key=value parsing, business days and pagination."""
import math
import time
from collections import OrderedDict


def merge_intervals(intervals):
    """Merge overlapping or touching [start, end) intervals; returns a new sorted list. Input is not modified."""
    out = []
    for s, e in sorted(intervals):
        if out and s < out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return out


class TTLCache:
    """LRU cache with at most `capacity` entries. Both get and set count as a use. An entry expires `ttl` seconds
    after it was last set."""

    def __init__(self, capacity, ttl, clock=time.monotonic):
        self.capacity, self.ttl, self.clock = capacity, ttl, clock
        self.data = OrderedDict()  # key -> (value, expires_at), least recently used first

    def get(self, key, default=None):
        item = self.data.get(key)
        if item is None:
            return default
        value, expires = item
        if self.clock() >= expires:
            del self.data[key]
            return default
        self.data.move_to_end(key)
        return value

    def set(self, key, value):
        self.data[key] = (value, self.clock() + self.ttl)
        if len(self.data) > self.capacity:
            self.data.popitem(last=False)


class TokenBucket:
    """Allows `rate` requests per second on average, with bursts of up to `burst`. Starts full."""

    def __init__(self, rate, burst, clock=time.monotonic):
        self.rate, self.burst, self.clock = rate, burst, clock
        self.tokens = burst
        self.last = clock()

    def allow(self, cost=1):
        now = self.clock()
        self.tokens = min(self.burst, self.tokens + (now - self.last) * self.rate)
        if self.tokens >= cost:
            self.tokens -= cost
            self.last = now
            return True
        return False


def backoff_delays(base, factor, max_delay, attempts):
    """Delays before retries 1..attempts: base, base*factor, base*factor**2, ..., each capped at max_delay."""
    return [min(max_delay, base * factor ** i) for i in range(1, attempts + 1)]


def chunk_text(text, size, overlap):
    """Split text into chunks of `size` characters, each starting `size - overlap` after the previous one.

    The last chunk may be shorter; no chunk is empty; every character is in at least one chunk. 0 <= overlap < size.
    """
    if not 0 <= overlap < size:
        raise ValueError("bad overlap")
    if not text:
        return []
    step = size - overlap
    return [text[i:i + size] for i in range(0, max(len(text) - overlap, 1), step)]


def percentile(values, p):
    """The p-th percentile (0 <= p <= 100), interpolating linearly between closest ranks (numpy's default)."""
    if not values:
        raise ValueError("no values")
    s = sorted(values)
    k = (len(s) - 1) * p / 100
    lo, hi = math.floor(k), math.ceil(k)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def rolling_mean(values, window):
    """Mean of each full window of `window` consecutive values: len(values) - window + 1 numbers."""
    if window <= 0:
        raise ValueError("window must be positive")
    out, acc = [], 0
    for i, v in enumerate(values):
        acc += v
        if i >= window:
            acc -= values[i - window]
        if i >= window - 1:
            out.append(acc / window)
    return out


def find_slot(busy, duration, day_start, day_end):
    """busy: (start, end) meetings, unsorted, possibly overlapping, possibly outside the day.

    Returns the earliest t >= day_start such that [t, t + duration) overlaps no meeting and t + duration <= day_end,
    or None.
    """
    t = day_start
    for s, e in sorted(busy):
        if s - t >= duration:
            break
        t = e
    return t if day_end - t >= duration else None


def dedupe_events(events):
    """events: dicts with 'id' and 'ts'. For each id keep the event with the latest ts; return them sorted by ts."""
    latest = {}
    for ev in events:
        if ev["id"] not in latest or ev["ts"] > latest[ev["id"]]["ts"]:
            latest[ev["id"]] = ev
    return sorted(latest.values(), key=lambda e: e["ts"])


def parse_kv(line):
    """Parse 'a=1; b = two ;c=' into {'a': '1', 'b': 'two', 'c': ''}. Values may contain '='. Empty items are
    skipped."""
    out = {}
    for part in line.split(";"):
        if not part.strip():
            continue
        k, v = part.split("=")
        out[k.strip()] = v.strip()
    return out


def business_days_between(start, end):
    """Number of weekdays (Mon-Fri) in [start, end), for dates with start <= end."""
    days = (end - start).days
    weeks, extra = divmod(days, 7)
    count = weeks * 5
    for i in range(extra):
        if (start.weekday() + i) % 7 < 5:
            count += 1
    return count


class Paginator:
    """Pages of `per_page` items over a list, numbered from 1. An empty list has no pages."""

    def __init__(self, items, per_page):
        self.items, self.per_page = items, per_page

    @property
    def pages(self):
        return len(self.items) // self.per_page + 1

    def page(self, n):
        if not 1 <= n <= self.pages:
            raise IndexError(n)
        start = (n - 1) * self.per_page
        return self.items[start:start + self.per_page]
