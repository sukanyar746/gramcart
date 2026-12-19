"""Mock distributor quotes, landed-cost comparison and a price sanity check."""
from __future__ import annotations

from dataclasses import dataclass, field

from .catalog import Catalog, load_json

SANITY_LIMIT = 1.10  # flag a quote if any unit price is more than 10% above the reference


@dataclass
class Quote:
    distributor_id: str
    name: str
    unit_prices: dict[str, float]
    items_cost: float
    delivery_fee: float
    landed_total: float
    flags: list[str] = field(default_factory=list)


def get_quotes(totals: dict[str, float], cat: Catalog, distributors: list[dict] | None = None) -> list[Quote]:
    distributors = distributors or load_json("distributors.json")["distributors"]
    quotes = []
    for d in distributors:
        prices = {i: round(cat.items[i]["wholesale_ref"] * d["price_multiplier"], 2) for i in cat.items}
        items_cost = round(sum(qty * prices[i] for i, qty in totals.items()), 2)
        flags = [f"{i} priced above reference" for i in totals
                 if prices[i] > cat.items[i]["wholesale_ref"] * SANITY_LIMIT]
        quotes.append(Quote(d["id"], d["name"], prices, items_cost, d["delivery_fee"],
                            round(items_cost + d["delivery_fee"], 2), flags))
    return quotes


def pick_best(quotes: list[Quote]) -> Quote:
    """Lowest landed cost (items + delivery), ignoring flagged quotes when a clean one exists."""
    clean = [q for q in quotes if not q.flags]
    return min(clean or quotes, key=lambda q: q.landed_total)
