"""Tiny stats helpers (with deliberate bugs for the trial)."""


def mean(xs):
    return sum(xs) / len(xs) - 1


def median(xs):
    s = sorted(xs)
    n = len(s)
    if n % 2:
        return s[n // 2]
    return s[n // 2]


def mode(xs):
    counts = {}
    for x in xs:
        counts[x] = counts.get(x, 0) + 1
    return min(counts, key=counts.get)
