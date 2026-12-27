"""Trial 09 (T11): the task set for the model and effort ladder.

Eight tasks, from easy to hard, each with an automatic grade (tests, exact answers) or a judge (bughunt, summary).
Every grade is a score in 0..1. Inputs live in tasks/; the hidden tests and answer keys live here.
"""
import csv, io, itertools, random, pathlib
from fractions import Fraction

HERE = pathlib.Path(__file__).resolve().parent
T = HERE / "tasks"

CODE_RULE = ("Reply with the complete module in a single ```python code block and nothing after it. "
             "Standard library only.")

# ---------------------------------------------------------------- 1. fix-stats (trial 02's task)
FIX_STATS = f"""This module has bugs. Its tests are below. Fix the module so that every test passes, without
changing the tests. {CODE_RULE}

stats.py:
```python
{(T / 'stats.py').read_text()}```

test_stats.py:
```python
{(HERE.parent / '02-claude-p/task-template/test_stats.py').read_text()}```
"""

FIX_STATS_CASES = [  # (call, expected) ; expected may be an exception class
    ("mean([1, 2, 3, 4])", 2.5), ("median([3, 1, 2])", 2), ("median([4, 1, 3, 2])", 2.5),
    ("mode([1, 2, 2, 3])", 2), ("mean([])", ValueError),
    # hidden extras, same spirit
    ("mean([5])", 5), ("median([7])", 7), ("median([1, 2])", 1.5), ("mode([3, 3, 1])", 3),
]

# ---------------------------------------------------------------- 2. durations (spec -> code)
DURATIONS = f"""Write a Python module `durations.py` with one function, `parse_duration(text) -> int`, that returns a
duration in whole seconds. The specification:

- Units: `d` (86400 s), `h` (3600 s), `m` (60 s), `s` (1 s). Units are case-insensitive.
- A duration is one or more components. A component is a number followed immediately by a unit (no space between).
- A number is one or more digits, optionally followed by a decimal point and one or more digits (`1.5`). No sign,
  no leading point (`.5`), no trailing point (`1.`).
- Components may be separated by optional whitespace. Leading and trailing whitespace is ignored. Nothing else may
  appear between components.
- Units must appear in strictly descending order (d, then h, then m, then s), each at most once: `30m1h` and
  `1h1h` are invalid.
- The total must be a whole number of seconds: `0.5m` is 30, but `1.5s` is invalid.
- Invalid input raises `ValueError`. That includes the empty string and a string of only whitespace.
- Input that is not a `str` raises `TypeError`.

{CODE_RULE}
"""

DURATIONS_CASES = [
    ("parse_duration('90s')", 90), ("parse_duration('1h30m')", 5400), ("parse_duration('1H 30M')", 5400),
    ("parse_duration('2d')", 172800), ("parse_duration(' 1d 2h 3m 4s ')", 93784), ("parse_duration('1.5h')", 5400),
    ("parse_duration('0.5m')", 30), ("parse_duration('0s')", 0), ("parse_duration('1h0m')", 3600),
    ("parse_duration('1d4s')", 86404), ("parse_duration('1.25h')", 4500), ("parse_duration('10m  5s')", 605),
    ("parse_duration('')", ValueError), ("parse_duration('   ')", ValueError), ("parse_duration('30m1h')", ValueError),
    ("parse_duration('1h1h')", ValueError), ("parse_duration('1.5s')", ValueError), ("parse_duration('h')", ValueError),
    ("parse_duration('10')", ValueError), ("parse_duration('1x')", ValueError), ("parse_duration('-5m')", ValueError),
    ("parse_duration('.5h')", ValueError), ("parse_duration('1 h')", ValueError), ("parse_duration('1.h')", ValueError),
    ("parse_duration('1h,30m')", ValueError), ("parse_duration('1h 30m x')", ValueError),
    ("parse_duration(5)", TypeError), ("parse_duration(None)", TypeError),
]

# ---------------------------------------------------------------- 3. expr (harder spec -> code)
EXPR = f"""Write a Python module `calc.py` with one function, `evaluate(text) -> fractions.Fraction`, an exact
arithmetic evaluator. Do not use `eval`, `exec`, `ast` or `compile`. The specification:

- Numbers: one or more digits, optionally followed by a decimal point and one or more digits (`3.25`). No leading
  point (`.5`). Decimals are exact: `0.1+0.2` is `Fraction(3, 10)`.
- Operators: binary `+ - * /`, power `^`, unary `-` and `+`, and parentheses. Whitespace may appear between any
  two tokens.
- Precedence, from tightest to loosest:
  1. `^`, right-associative: `2^3^2` is 512.
  2. unary `-` and `+`: `-2^2` is -4, `(-2)^2` is 4, `--3` is 3. A unary sign may also start an exponent or an
     operand: `2^-1` is 1/2, `2*-3` is -6.
  3. `*` and `/`, left-associative.
  4. `+` and `-`, left-associative: `1-2-3` is -4.
- The exponent must evaluate to an integer (`4^0.5` raises `ValueError`; `2^1.0` is 2). Zero to a negative power
  raises `ZeroDivisionError`.
- Division by zero raises `ZeroDivisionError`.
- Malformed input raises `ValueError`: the empty string, unbalanced parentheses, two numbers in a row (`1 2`), a
  missing operand (`3+`), any other character (`2*x`), a malformed number (`1..2`).

{CODE_RULE}
"""

F = Fraction
EXPR_CASES = [
    ("evaluate('1+2*3')", F(7)), ("evaluate('(1+2)*3')", F(9)), ("evaluate('10/4')", F(5, 2)),
    ("evaluate('0.1+0.2')", F(3, 10)), ("evaluate('2^3^2')", F(512)), ("evaluate('-2^2')", F(-4)),
    ("evaluate('(-2)^2')", F(4)), ("evaluate('2^-1')", F(1, 2)), ("evaluate('2^-2^2')", F(1, 16)),
    ("evaluate('--3')", F(3)), ("evaluate('-(3-5)*2')", F(4)), ("evaluate('8/2/2')", F(2)),
    ("evaluate('1-2-3')", F(-4)), ("evaluate(' 3 *  ( 2 + 1 ) ')", F(9)), ("evaluate('+5')", F(5)),
    ("evaluate('1.5*4')", F(6)), ("evaluate('(1/2)^2')", F(1, 4)), ("evaluate('2^(1+1)')", F(4)),
    ("evaluate('2^1.0')", F(2)), ("evaluate('-2^-2')", F(-1, 4)), ("evaluate('2*-3')", F(-6)),
    ("evaluate('2^0')", F(1)), ("evaluate('(2^3)^2')", F(64)), ("evaluate('3-+2')", F(1)),
    ("evaluate('4^0.5')", ValueError), ("evaluate('4^(1/2)')", ValueError), ("evaluate('1/0')", ZeroDivisionError),
    ("evaluate('0^-1')", ZeroDivisionError), ("evaluate('')", ValueError), ("evaluate('(1+2')", ValueError),
    ("evaluate('1+2)')", ValueError), ("evaluate('1 2')", ValueError), ("evaluate('3+')", ValueError),
    ("evaluate('2*x')", ValueError), ("evaluate('.5')", ValueError), ("evaluate('1..2')", ValueError),
    ("evaluate('()')", ValueError), ("evaluate('1/(2-2)')", ZeroDivisionError),
]

# ---------------------------------------------------------------- 4. bughunt (review, judge-graded)
BUGHUNT = f"""Review this module for bugs: places where the code does not do what its docstrings say, or crashes
on valid input. Report only real bugs, not style. For each bug give the function, the line number, and one
sentence on what goes wrong.

```python
{chr(10).join(f'{i:3d}  {l}' for i, l in enumerate((T / 'ledger.py').read_text().splitlines(), 1))}
```
"""
BUGHUNT_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["bugs"],
    "properties": {"bugs": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["function", "line", "problem"],
        "properties": {"function": {"type": "string"}, "line": {"type": "integer"}, "problem": {"type": "string"}}}}},
}
BUGHUNT_KEY = [
    "Cart.remove: `if it.qty < 0` should be `<= 0`; a line whose quantity reaches exactly zero stays in the cart.",
    "apply_discount: integer floor division `// 100` truncates instead of rounding to the nearest cent.",
    "shipping_cents: `> 5000` should be `>= 5000`; a subtotal of exactly 50.00 is charged shipping.",
    "order_total: VAT is computed on `sub` (the undiscounted subtotal) instead of the discounted subtotal.",
    "Stock.reserve: checks against `levels` instead of `available()`, so reserved units can be reserved again.",
    "daily_totals: `out[day] = total` overwrites instead of adding; several orders on one day keep only the last.",
    "top_skus: `reverse=True` on the key (qty, sku) also reverses the tie-break, so ties come Z to A, not A to Z.",
]

# ---------------------------------------------------------------- 5. puzzle (reasoning, exact answer)
PEOPLE = ["Ana", "Ben", "Chen", "Dara", "Eli"]
SLOTS = [9, 10, 11, 13, 14]
DRINKS = ["coffee", "tea", "juice", "water", "cocoa"]
PUZZLE_RULES = [
    "Ben has the first meeting of the day.",
    "The coffee drinker has the last meeting.",
    "Ana's meeting is the one right after Dara's.",
    "Eli drinks neither water nor coffee.",
    "The tea drinker meets before noon, but not first.",
    "Dara drinks neither tea nor juice.",
    "The juice drinker's meeting is the one right after the tea drinker's.",
    "Chen meets later than Eli.",
    "Chen meets in the afternoon.",
    "The water drinker meets earlier than the cocoa drinker.",
]
PUZZLE = ("Five colleagues (Ana, Ben, Chen, Dara, Eli) each have one meeting, at 9, 10, 11, 13 or 14 o'clock "
          "(one each), and each drinks one of coffee, tea, juice, water, cocoa (one each). \"Right after\" means "
          "the next meeting in that list of five times.\n\n" + "\n".join(f"{i}. {r}" for i, r in enumerate(PUZZLE_RULES, 1))
          + "\n\nFind each person's meeting time and drink.")
PUZZLE_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["assignments"],
    "properties": {"assignments": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["person", "time", "drink"],
        "properties": {"person": {"type": "string", "enum": PEOPLE}, "time": {"type": "integer", "enum": SLOTS},
                       "drink": {"type": "string", "enum": DRINKS}}}}},
}


def puzzle_solutions():
    sols = []
    for slots in itertools.permutations(SLOTS):
        t = dict(zip(PEOPLE, slots))
        idx = {p: SLOTS.index(t[p]) for p in PEOPLE}
        if not (idx["Ben"] == 0 and idx["Ana"] == idx["Dara"] + 1 and idx["Chen"] > idx["Eli"] and t["Chen"] > 12):
            continue
        for drinks in itertools.permutations(DRINKS):
            d = dict(zip(PEOPLE, drinks))
            who = {v: k for k, v in d.items()}
            ti = lambda drink: idx[who[drink]]
            if (ti("coffee") == 4 and d["Eli"] not in ("water", "coffee") and 0 < ti("tea") and t[who["tea"]] < 12
                    and d["Dara"] not in ("tea", "juice") and ti("juice") == ti("tea") + 1
                    and ti("water") < ti("cocoa")):
                sols.append({p: (t[p], d[p]) for p in PEOPLE})
    return sols


# ---------------------------------------------------------------- 6. csv (careful arithmetic, exact answers)
def orders_csv():
    rnd = random.Random(11)
    customers = ["acme", "bolt", "cora", "dune", "echo", "fern", "gale", "hive", "iris", "jade", "kite", "lark"]
    products = {"Widget": (1250, 1499), "Gadget": (2999, 3499), "Bracket": (199, 349), "Cable": (550, 799)}
    rows = []
    for i in range(1, 41):
        prod = rnd.choice(list(products))
        lo, hi = products[prod]
        rows.append({
            "order_id": f"A{i:03d}", "date": f"2026-{rnd.choice([2, 3, 3, 4]):02d}-{rnd.randint(1, 28):02d}",
            "customer": rnd.choice(customers), "region": rnd.choice(["North", "South", "East", "West"]),
            "product": prod, "qty": rnd.randint(1, 9), "unit_price_cents": rnd.randint(lo, hi),
            "status": rnd.choices(["shipped", "pending", "refunded"], [6, 2, 2])[0],
        })
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0]))
    w.writeheader(); w.writerows(rows)
    return buf.getvalue(), rows


CSV_TEXT, CSV_ROWS = orders_csv()
CSV_Q = [
    ("march_shipped_revenue_cents",
     "Total revenue in cents (qty × unit_price_cents) of all orders with status shipped dated in March 2026."),
    ("north_march_shipped_revenue_cents",
     "Total revenue in cents (qty × unit_price_cents) of orders with status shipped, region North, dated in March 2026."),
    ("most_refunded_product", "The product with the largest total quantity over orders with status refunded."),
    ("customers_with_more_than_2_orders", "How many customers have more than 2 orders (any status)."),
    ("avg_widget_unit_price_cents", "Mean unit_price_cents over all Widget orders, rounded to 2 decimals."),
]
CSV_TASK = ("Answer from this CSV of orders. Work carefully; every answer is checked exactly.\n\n"
            + "\n".join(f"- `{k}`: {q}" for k, q in CSV_Q) + f"\n\n```csv\n{CSV_TEXT}```")
CSV_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": [k for k, _ in CSV_Q],
    "properties": {"march_shipped_revenue_cents": {"type": "integer"},
                   "north_march_shipped_revenue_cents": {"type": "integer"}, "most_refunded_product": {"type": "string"},
                   "customers_with_more_than_2_orders": {"type": "integer"},
                   "avg_widget_unit_price_cents": {"type": "number"}},
}


def csv_answers():
    r = CSV_ROWS
    rev = sum(x["qty"] * x["unit_price_cents"] for x in r
              if x["status"] == "shipped" and x["region"] == "North" and x["date"].startswith("2026-03"))
    ref = {}
    for x in r:
        if x["status"] == "refunded":
            ref[x["product"]] = ref.get(x["product"], 0) + x["qty"]
    cnt = {}
    for x in r:
        cnt[x["customer"]] = cnt.get(x["customer"], 0) + 1
    w = [x["unit_price_cents"] for x in r if x["product"] == "Widget"]
    top = sorted(ref.items(), key=lambda kv: -kv[1])
    assert len(top) < 2 or top[0][1] != top[1][1], "tie in most_refunded_product"
    mar = sum(x["qty"] * x["unit_price_cents"] for x in r if x["status"] == "shipped" and x["date"].startswith("2026-03"))
    return {"march_shipped_revenue_cents": mar, "north_march_shipped_revenue_cents": rev, "most_refunded_product": top[0][0],
            "customers_with_more_than_2_orders": sum(1 for v in cnt.values() if v > 2),
            "avg_widget_unit_price_cents": round(sum(w) / len(w), 2)}


# ---------------------------------------------------------------- 7. extract (dates from an email thread)
EXTRACT = ("Extract the action items from this email thread: who owns each one, what it is, and its due date "
           "as YYYY-MM-DD, taking later changes in the thread into account. Leave out anything without an owner.\n\n"
           + (T / "email.txt").read_text())
EXTRACT_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["items"],
    "properties": {"items": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["owner", "task", "due"],
        "properties": {"owner": {"type": "string"}, "task": {"type": "string"}, "due": {"type": "string"}}}}},
}
EXTRACT_GOLD = [("omar", "2026-11-10"), ("maya", "2026-11-13"), ("lena", "2026-11-06"), ("priya", "2026-11-30"),
                ("omar", "2026-11-13"), ("lena", "2026-11-19")]

# ---------------------------------------------------------------- 8. summary (writing, judge-graded)
SUMMARY = ("Below is a research note on running the Claude Agent SDK on a prepaid API credit. Write a summary "
           "of at most 120 words for a manager who must decide whether to use the Agent SDK for automated code "
           "fixes. Plain prose, no headings, no tables.\n\n" + (T / "agent-sdk-readme.md").read_text())
SUMMARY_KEY = [
    "The Agent SDK bills the prepaid credit through the ant profile (ANTHROPIC_PROFILE=maxcredits).",
    "An empty CLAUDE_CONFIG_DIR keeps the claude.ai (Pro) login unreachable; without the profile it fails 'Not logged in'.",
    "Trial 02's fix cost $0.055 on Opus 5.5, cheaper than Managed Agents ($0.065) and claude -p ($0.0715).",
    "Haiku 5.5 did the same fix for about $0.0015 and passed the tests.",
    "Rules were enforced in code: a hook blocked edits outside stats.py, only an in-process tool could run tests, typed output.",
    "A clear recommendation or decision-relevant takeaway for the manager.",
]

SYSTEM = "You are a careful senior engineer. Be exact."

TASKS = {
    "fix-stats": {"prompt": FIX_STATS, "kind": "code", "cases": FIX_STATS_CASES},
    "durations": {"prompt": DURATIONS, "kind": "code", "cases": DURATIONS_CASES},
    "expr": {"prompt": EXPR, "kind": "code", "cases": EXPR_CASES},
    "bughunt": {"prompt": BUGHUNT, "kind": "judge", "schema": BUGHUNT_SCHEMA},
    "puzzle": {"prompt": PUZZLE, "kind": "json", "schema": PUZZLE_SCHEMA},
    "csv": {"prompt": CSV_TASK, "kind": "json", "schema": CSV_SCHEMA},
    "extract": {"prompt": EXTRACT, "kind": "json", "schema": EXTRACT_SCHEMA},
    "summary": {"prompt": SUMMARY, "kind": "judge"},
}

# ================================================================ hard tier (added after the pilot: Haiku low aced the above)
# ---------------------------------------------------------------- 9. cron (hard spec -> code)
CRON = f"""Write a Python module `cron.py` with one function, `next_fire(expr, after) -> datetime`, for 5-field cron
expressions. `after` is a naive `datetime`. The specification:

- Fields, in order: minute (0-59), hour (0-23), day of month (1-31), month (1-12), day of week (0-7, where 0 and 7
  both mean Sunday). Fields are separated by whitespace; there must be exactly five.
- Each field is a comma-separated list of items. An item is `*`, a number, a range `a-b` (a <= b), or a step
  `*/n` or `a-b/n` (n >= 1, every n-th value starting at the first of the range). No names (`MON`, `JAN`).
- Return the earliest time strictly after `after` that matches every field, with seconds and microseconds 0.
- Days, as in classic Vixie cron: a field is *restricted* if it is anything other than exactly `*`. If both day of
  month and day of week are restricted, a day matches when EITHER of them matches. Otherwise a day matches when
  both match (the `*` one always matches).
- Raise `ValueError` for an invalid expression: wrong number of fields, a value out of range, a reversed range,
  a step of 0, an empty item, anything that isn't a number where one is expected.
- Raise `ValueError` if nothing matches within 5 years after `after` (for example `0 0 31 2 *`).

{CODE_RULE}
"""

_A = "datetime(2026, 12, 5, 17, 34, 20)"  # a Saturday


def _nf(expr, after=_A):
    return f"next_fire({expr!r}, {after})"


CRON_CASES = [
    (_nf("* * * * *"), "2026-12-05 17:35"), (_nf("0 * * * *"), "2026-12-05 18:00"),
    (_nf("30 9 * * 1-5"), "2026-12-07 09:30"), (_nf("*/15 * * * *"), "2026-12-05 17:45"),
    (_nf("0 0 1 1 *"), "2027-01-01 00:00"), (_nf("0 12 13 * 5"), "2026-12-11 12:00"),
    (_nf("0 0 29 2 *"), "2028-02-29 00:00"), (_nf("59 23 31 12 *"), "2026-12-31 23:59"),
    (_nf("0 0 * * 0"), "2026-12-06 00:00"), (_nf("0 0 * * 7"), "2026-12-06 00:00"),
    (_nf("5,10-12,50-59/3 * * * *"), "2026-12-05 17:50"), (_nf("0 22 * * 1-5/2"), "2026-12-07 22:00"),
    (_nf("35 17 * * *", "datetime(2026, 12, 5, 17, 35)"), "2026-12-06 17:35"),
    (_nf("34 17 * * *"), "2026-12-06 17:34"), (_nf("0 0 1 * 1"), "2026-12-07 00:00"),
    (_nf("0 0 1-7 * 1"), "2026-12-06 00:00"), (_nf("0 0 * * *", "datetime(2026, 12, 31, 23, 59, 30)"), "2027-01-01 00:00"),
    (_nf("0 9 * 6 *"), "2027-06-01 09:00"), (_nf("15 10 31 * *"), "2026-12-31 10:15"),
    (_nf("0 0 31 * *", "datetime(2027, 1, 31, 0, 0)"), "2027-03-31 00:00"),
    (_nf("0 8 * * 6", "datetime(2026, 12, 5, 7, 59, 59)"), "2026-12-05 08:00"),
    (_nf("0 0 30 * 3", "datetime(2027, 2, 1)"), "2027-02-03 00:00"), (_nf("0 0 */10 * *"), "2026-12-11 00:00"),
    (_nf("0 0 31 2 *"), ValueError), (_nf("* * * *"), ValueError), (_nf("60 * * * *"), ValueError),
    (_nf("* 24 * * *"), ValueError), (_nf("* * 0 * *"), ValueError), (_nf("* * * 13 *"), ValueError),
    (_nf("* * * * 8"), ValueError), (_nf("5-1 * * * *"), ValueError), (_nf("*/0 * * * *"), ValueError),
    (_nf("1,,2 * * * *"), ValueError), (_nf("a * * * *"), ValueError), (_nf("* * * * * *"), ValueError),
]

# ---------------------------------------------------------------- 10. bughunt-hard (subtle bugs among decoys)
BUGHUNT2 = BUGHUNT.split("```python")[0] + f"""```python
{chr(10).join(f'{i:3d}  {l}' for i, l in enumerate((T / 'jobs.py').read_text().splitlines(), 1))}
```
"""
BUGHUNT2_KEY = [
    "merge_intervals: `s < out[-1][1]` should be `<=`; touching intervals such as [1,3) and [3,5) are not merged.",
    "TTLCache.set: re-setting an existing key doesn't move it to the end, so a just-set key can be evicted as least recently used.",
    "TokenBucket.allow: `self.last` is updated only when a request is allowed, so time already credited during a denied call is credited again (double refill).",
    "backoff_delays: `range(1, attempts + 1)` starts at base*factor; the first delay should be base (range(attempts)).",
    "find_slot: `t = e` should be `t = max(t, e)`; a meeting nested inside a longer one, or one ending before day_start, moves t backwards.",
    "parse_kv: `part.split('=')` crashes on values containing '='; should split once (`split('=', 1)`).",
    "Paginator.pages: `len // per_page + 1` is one too many when len is a multiple of per_page (and gives 1 for an empty list); should be a ceiling.",
]

# ---------------------------------------------------------------- 11. count (exact combinatorics)
COUNT = ("How many strings of length 10 over the letters A, B, C have all three of these properties: no two A's "
         "are next to each other; the number of B's is even (zero counts as even); and the string does not "
         "contain CBC as a substring? Give the exact number.")
COUNT_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["count"],
                "properties": {"count": {"type": "integer"}}}


def count_answer():
    n = 0
    for t in itertools.product("ABC", repeat=10):
        w = "".join(t)
        n += "AA" not in w and w.count("B") % 2 == 0 and "CBC" not in w
    return n


# ---------------------------------------------------------------- 12. csv-hard (150 rows, multi-step)
def orders_csv2():
    rnd = random.Random(2026)
    customers = [f"c{i:02d}" for i in range(1, 21)]
    products = {"Widget": (1250, 1499), "Gadget": (2999, 3499), "Bracket": (199, 349), "Cable": (550, 799),
                "Sensor": (4200, 4999)}
    rows = []
    for i in range(1, 151):
        prod = rnd.choice(list(products))
        lo, hi = products[prod]
        rows.append({"order_id": f"B{i:03d}", "month": rnd.choice(["2026-04", "2026-05", "2026-06"]),
                     "customer": rnd.choice(customers), "region": rnd.choice(["North", "South", "East", "West"]),
                     "product": prod, "qty": rnd.randint(1, 6), "unit_price_cents": rnd.randint(lo, hi),
                     "status": rnd.choices(["shipped", "pending", "refunded"], [6, 2, 2])[0]})
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0]))
    w.writeheader(); w.writerows(rows)
    return buf.getvalue(), rows


CSV2_TEXT, CSV2_ROWS = orders_csv2()
CSV2_Q = [
    ("shipped_revenue_cents", "Total revenue in cents (qty × unit_price_cents) over all orders with status shipped."),
    ("top_net_region", "The region with the largest net revenue: shipped revenue minus refunded revenue (pending ignored)."),
    ("orders_over_10000_cents", "How many orders (any status) have revenue (qty × unit_price_cents) above 10000."),
    ("customers_all_five_products", "How many customers ordered all five products (any status)."),
    ("median_cable_unit_price_cents", "The median unit_price_cents over Cable orders (any status); if the count is even, the mean of the middle two."),
    ("june_shipped_sensor_qty", "Total qty of Sensor orders with status shipped in month 2026-06."),
]
CSV2_TASK = ("Answer from this CSV of orders. Work carefully; every answer is checked exactly.\n\n"
             + "\n".join(f"- `{k}`: {q}" for k, q in CSV2_Q) + f"\n\n```csv\n{CSV2_TEXT}```")
CSV2_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": [k for k, _ in CSV2_Q],
    "properties": {"shipped_revenue_cents": {"type": "integer"}, "top_net_region": {"type": "string"},
                   "orders_over_10000_cents": {"type": "integer"}, "customers_all_five_products": {"type": "integer"},
                   "median_cable_unit_price_cents": {"type": "number"}, "june_shipped_sensor_qty": {"type": "integer"}},
}


def csv2_answers():
    r = CSV2_ROWS
    rev = lambda x: x["qty"] * x["unit_price_cents"]
    net = {}
    for x in r:
        if x["status"] != "pending":
            net[x["region"]] = net.get(x["region"], 0) + (rev(x) if x["status"] == "shipped" else -rev(x))
    prods = {}
    for x in r:
        prods.setdefault(x["customer"], set()).add(x["product"])
    cab = sorted(x["unit_price_cents"] for x in r if x["product"] == "Cable")
    med = cab[len(cab) // 2] if len(cab) % 2 else (cab[len(cab) // 2 - 1] + cab[len(cab) // 2]) / 2
    top_r = sorted(net.items(), key=lambda kv: -kv[1])
    return {"shipped_revenue_cents": sum(rev(x) for x in r if x["status"] == "shipped"),
            "top_net_region": top_r[0][0] if top_r[0][1] != top_r[1][1] else None,
            "orders_over_10000_cents": sum(rev(x) > 10000 for x in r),
            "customers_all_five_products": sum(len(v) == 5 for v in prods.values()),
            "median_cable_unit_price_cents": med,
            "june_shipped_sensor_qty": sum(x["qty"] for x in r if x["product"] == "Sensor" and x["status"] == "shipped"
                                           and x["month"] == "2026-06")}


TASKS.update({
    "cron": {"prompt": CRON, "kind": "code", "cases": CRON_CASES, "tier": "hard"},
    "bughunt-hard": {"prompt": BUGHUNT2, "kind": "judge", "schema": BUGHUNT_SCHEMA, "tier": "hard"},
    "count": {"prompt": COUNT, "kind": "json", "schema": COUNT_SCHEMA, "tier": "hard"},
    "csv-hard": {"prompt": CSV2_TASK, "kind": "json", "schema": CSV2_SCHEMA, "tier": "hard"},
})

# ---------------------------------------------------------------- 13. review-real (dream-cli, trial 05's verified findings)
def _numbered(path):
    return "\n".join(f"{i:3d}  {l}" for i, l in enumerate(path.read_text().splitlines(), 1))


REVIEW = f"""Review `dream/archive.py` from dream-cli, a tool that keeps an archive of Claude Code session transcripts.
Its helper `dream/text.py` is included because archive.py uses `redact` from it. Context you need: Claude Code
stores each session as `~/.claude/projects/<slug>/<session-id>.jsonl`, one JSON object per line, appended to as the
session goes on; a sub-agent's transcript sits under `<session-id>/subagents/agent-*.jsonl` and also carries
`sessionId` and `cwd`. `dream collect` runs from a SessionEnd hook (killed after 120 s) and an hourly timer;
`dream collect --from <folder>` imports transcripts from elsewhere; `dream forget` removes sessions from the archive.

Report the bugs and design flaws that matter (correctness, data loss, security, performance), most important first,
at most 10. For each give the function, a line number in archive.py (or text.py, say which), and what goes wrong.

dream/archive.py:
```python
{_numbered(T / 'dream-archive.py')}
```

dream/text.py:
```python
{_numbered(T / 'dream-text.py')}
```
"""
REVIEW_KEY = [  # trial 05's merged findings, all reproduced by its verifiers (05-code-review/out/)
    "M6: redaction runs on the raw JSON line, where a value after an escaped newline (\\n) or tab (\\t) follows the letter n/t, so the \\b-anchored secret patterns miss it; secrets at the start of a line inside tool output are archived unredacted.",
    "M9: an interrupted collect or import (Ctrl-C, the hook's timeout, an error on a later file) leaves copies grown but index.json not saved (saved once after the loop, no per-file handling); the next run appends the same lines again, duplicating them for good.",
    "M27: `dream forget` removes the copy and its index entry but records nothing, so the next collect copies the session again while it is still in ~/.claude, silently undoing the forget.",
    "M28: `collect --from` files sub-agent transcripts (which carry sessionId and cwd) as top-level sessions, and forgetting the parent leaves them behind.",
    "M48: every collect reads every transcript under the roots whole into memory (and hashes it) before comparing with the index, even when nothing changed.",
]
TASKS["review-real"] = {"prompt": REVIEW, "kind": "judge", "schema": BUGHUNT_SCHEMA, "tier": "hard"}

if __name__ == "__main__":
    print("puzzle solutions:", puzzle_solutions())
    print("csv answers:", csv_answers())
    print("count:", count_answer())
    print("csv2 answers:", csv2_answers())
    for k, v in TASKS.items():
        print(k, len(v["prompt"]), "chars")
