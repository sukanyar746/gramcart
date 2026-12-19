"""Bill split. All money maths lives here, in plain code, with tests (never in an LLM)."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

from .catalog import Catalog


def _round(x) -> int:
    return int(Decimal(str(x)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def allocate(total: int, weights: list[float]) -> list[int]:
    """Split a whole-rupee total in proportion to weights so the parts add up exactly."""
    n = len(weights)
    if n == 0:
        return []
    wsum = sum(weights)
    if wsum <= 0:
        base, rem = divmod(total, n)
        return [base + (1 if i < rem else 0) for i in range(n)]
    exact = [total * w / wsum for w in weights]
    parts = [int(e) for e in exact]
    leftover = total - sum(parts)
    order = sorted(range(n), key=lambda i: exact[i] - parts[i], reverse=True)
    for i in order[:leftover]:
        parts[i] += 1
    return parts


@dataclass
class Bill:
    local_cost: int
    wholesale_cost: int
    hub_fee: int
    delivery_share: int
    pay: int
    saved: int


def split_bill(by_user: dict[str, dict[str, float]], unit_prices: dict[str, float], cat: Catalog,
               hub_fee_pct: float = 0.03, delivery_fee: int = 0) -> tuple[dict[str, Bill], dict]:
    phones = list(by_user)
    wholesale = [sum(q * unit_prices[i] for i, q in by_user[p].items()) for p in phones]
    local = [sum(q * cat.items[i]["local_price"] for i, q in by_user[p].items()) for p in phones]
    hub_total = _round(sum(wholesale) * hub_fee_pct)
    hub = allocate(hub_total, wholesale)
    delivery = allocate(int(delivery_fee), wholesale)
    bills = {}
    for k, p in enumerate(phones):
        w, lo = _round(wholesale[k]), _round(local[k])
        pay = w + hub[k] + delivery[k]
        bills[p] = Bill(lo, w, hub[k], delivery[k], pay, lo - pay)
    summary = {
        "households": len(phones),
        "local_total": sum(b.local_cost for b in bills.values()),
        "wholesale_total": sum(b.wholesale_cost for b in bills.values()),
        "hub_fee_total": sum(b.hub_fee for b in bills.values()),
        "delivery_total": sum(b.delivery_share for b in bills.values()),
        "pay_total": sum(b.pay for b in bills.values()),
        "saved_total": sum(b.saved for b in bills.values()),
    }
    summary["saved_per_household"] = round(summary["saved_total"] / len(phones), 1) if phones else 0
    return bills, summary
