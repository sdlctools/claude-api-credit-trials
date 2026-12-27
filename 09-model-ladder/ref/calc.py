import re
from fractions import Fraction

_TOK = re.compile(r"\s*(?:(\d+(?:\.\d+)?)|(.))")


def _tokens(text):
    out, pos = [], 0
    text = text.rstrip()
    while pos < len(text):
        m = _TOK.match(text, pos)
        num, op = m.groups()
        if num is not None:
            out.append(("num", Fraction(num)))
        elif op in "+-*/^()":
            out.append(("op", op))
        else:
            raise ValueError(f"bad char {op!r}")
        pos = m.end()
    return out


def evaluate(text):
    toks = _tokens(text)
    i = 0

    def peek():
        return toks[i] if i < len(toks) else (None, None)

    def take():
        nonlocal i
        i += 1
        return toks[i - 1]

    def expr():
        v = term()
        while peek() in (("op", "+"), ("op", "-")):
            op = take()[1]
            r = term()
            v = v + r if op == "+" else v - r
        return v

    def term():
        v = unary()
        while peek() in (("op", "*"), ("op", "/")):
            op = take()[1]
            r = unary()
            if op == "/":
                if r == 0:
                    raise ZeroDivisionError("division by zero")
                v = v / r
            else:
                v = v * r
        return v

    def unary():
        if peek() == ("op", "-"):
            take(); return -unary()
        if peek() == ("op", "+"):
            take(); return unary()
        return power()

    def power():
        b = primary()
        if peek() == ("op", "^"):
            take()
            e = unary()
            if e.denominator != 1:
                raise ValueError("non-integer exponent")
            if b == 0 and e < 0:
                raise ZeroDivisionError("zero to negative power")
            return b ** int(e)
        return b

    def primary():
        kind, val = peek()
        if kind == "num":
            take(); return val
        if (kind, val) == ("op", "("):
            take()
            v = expr()
            if peek() != ("op", ")"):
                raise ValueError("missing )")
            take(); return v
        raise ValueError(f"unexpected {val!r}")

    v = expr()
    if i != len(toks):
        raise ValueError("trailing input")
    return v
