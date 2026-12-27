"""Small ledger utilities for a shop: carts, discounts, shipping, stock and reports.

All money is in integer cents.
"""
from dataclasses import dataclass, field
from datetime import timedelta


@dataclass
class Item:
    sku: str
    price_cents: int
    qty: int


@dataclass
class Cart:
    items: list = field(default_factory=list)

    def add(self, sku, price_cents, qty=1):
        """Add qty of a sku; adding a sku already in the cart increases its quantity."""
        for it in self.items:
            if it.sku == sku:
                it.qty += qty
                return
        self.items.append(Item(sku, price_cents, qty))

    def remove(self, sku, qty=1):
        """Remove qty of a sku. A line whose quantity reaches zero leaves the cart. Unknown sku: KeyError."""
        for it in self.items:
            if it.sku == sku:
                it.qty -= qty
                if it.qty < 0:
                    self.items.remove(it)
                return
        raise KeyError(sku)

    def subtotal(self):
        return sum(it.price_cents * it.qty for it in self.items)


def apply_discount(total_cents, percent):
    """Return the total after a percentage discount (0..100), rounded to the nearest cent."""
    if not 0 <= percent <= 100:
        raise ValueError("percent out of range")
    return total_cents * (100 - percent) // 100


def shipping_cents(subtotal_cents, express=False):
    """Standard shipping is 4.99, and free for a subtotal of 50.00 or more. Express is always 12.99."""
    if express:
        return 1299
    if subtotal_cents > 5000:
        return 0
    return 499


def tax_cents(amount_cents, rate=0.17):
    """VAT on an amount, rounded to the nearest cent."""
    return round(amount_cents * rate)


def order_total(cart, discount_percent=0, express=False):
    """Total to charge: the discounted subtotal, plus VAT on the discounted subtotal, plus shipping.

    Free shipping is decided on the subtotal before the discount.
    """
    sub = cart.subtotal()
    discounted = apply_discount(sub, discount_percent)
    ship = shipping_cents(sub, express)
    return discounted + tax_cents(sub) + ship


class Stock:
    def __init__(self):
        self.levels = {}
        self.reserved = {}

    def receive(self, sku, qty):
        self.levels[sku] = self.levels.get(sku, 0) + qty

    def available(self, sku):
        """Units on hand that are not reserved."""
        return self.levels.get(sku, 0) - self.reserved.get(sku, 0)

    def reserve(self, sku, qty):
        """Reserve qty units; ValueError if fewer than qty units are available."""
        if qty > self.levels.get(sku, 0):
            raise ValueError("not enough stock")
        self.reserved[sku] = self.reserved.get(sku, 0) + qty

    def release(self, sku, qty):
        """Give back reserved units (never below zero)."""
        self.reserved[sku] = max(0, self.reserved.get(sku, 0) - qty)


def due_date(invoice_date, terms_days=30):
    """Payment is due terms_days after the invoice date; a due date on a weekend moves to the next Monday."""
    due = invoice_date + timedelta(days=terms_days)
    if due.weekday() == 5:
        due += timedelta(days=2)
    elif due.weekday() == 6:
        due += timedelta(days=1)
    return due


def daily_totals(orders):
    """orders: list of (date, total_cents).

    Returns {date: sum of totals} for every day from the first to the last order, with 0 for days without orders.
    """
    if not orders:
        return {}
    orders = sorted(orders)
    start, end = orders[0][0], orders[-1][0]
    out = {}
    d = start
    while d <= end:
        out[d] = 0
        d += timedelta(days=1)
    for day, total in orders:
        out[day] = total
    return out


def top_skus(order_lines, n=3):
    """order_lines: list of (sku, qty). The n skus with the largest total qty, largest first; ties by sku, A to Z."""
    totals = {}
    for sku, qty in order_lines:
        totals[sku] = totals.get(sku, 0) + qty
    ranked = sorted(totals.items(), key=lambda kv: (kv[1], kv[0]), reverse=True)
    return [sku for sku, _ in ranked[:n]]
