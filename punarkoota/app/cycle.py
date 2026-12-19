"""One buying cycle: close the basket, get quotes, pick the best, split the bill, save everything."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

from .billing import Bill, split_bill
from .catalog import Catalog
from .messages import t
from .sourcing import Quote, get_quotes, pick_best
from .storage import Store


@dataclass
class CycleResult:
    totals: dict
    quotes: list[Quote]
    chosen: Quote
    bills: dict[str, Bill]
    summary: dict
    messages: dict[str, str]
    placeholder_prices: list[str] = field(default_factory=list)
    cycle_id: int | None = None


def settle(store: Store, cat: Catalog | None = None, village: str = "", hub_fee_pct: float = 0.03,
           distributors: list[dict] | None = None, close: bool = True) -> CycleResult | None:
    cat = cat or Catalog.from_store(store)          # fresh prices from the database
    basket = store.basket(village)
    if not basket["totals"]:
        return None
    quotes = get_quotes(basket["totals"], cat, distributors or store.get_distributors())
    chosen = pick_best(quotes)
    bills, summary = split_bill(basket["by_user"], chosen.unit_prices, cat, hub_fee_pct, int(chosen.delivery_fee))
    placeholder = sorted(i for i in basket["totals"] if cat.items[i].get("price_source", "placeholder") == "placeholder")
    messages = {}
    for phone, bill in bills.items():
        lang = store.get_user(phone).get("lang") or "en"
        key = "bill" if bill.saved > 0 else "bill_nosave"
        messages[phone] = t(key, lang, pay=bill.pay, local=bill.local_cost, saved=bill.saved)
    cycle_id = None
    if close:
        store.close_cycle(village)
        cycle_id = store.save_cycle(village, chosen.name, basket["totals"], summary,
                                    [asdict(q) for q in quotes], {p: asdict(b) for p, b in bills.items()}, placeholder)
    return CycleResult(basket["totals"], quotes, chosen, bills, summary, messages, placeholder, cycle_id)
