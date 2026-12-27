import re
from fractions import Fraction

_UNITS = {"d": 86400, "h": 3600, "m": 60, "s": 1}
_COMP = re.compile(r"(\d+(?:\.\d+)?)([dhms])\s*", re.I)


def parse_duration(text):
    if not isinstance(text, str):
        raise TypeError("text must be str")
    s = text.strip()
    if not s:
        raise ValueError("empty")
    pos, total, last = 0, Fraction(0), 99
    order = "dhms"
    while pos < len(s):
        m = _COMP.match(s, pos)
        if not m:
            raise ValueError(f"bad duration at {pos}")
        unit = m.group(2).lower()
        if order.index(unit) <= last if last != 99 else False:
            raise ValueError("units out of order")
        last = order.index(unit)
        total += Fraction(m.group(1)) * _UNITS[unit]
        pos = m.end()
    if total.denominator != 1:
        raise ValueError("not whole seconds")
    return int(total)
