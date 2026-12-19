"""Prices from the team's price sheet (data/price_sheet.json). All money maths uses Decimal, never floats.

Each variety has a unit (kg, litre) and a pack size: most items are priced per 1 kg or 1 litre, tea and coffee per
100 g. A quantity is always held in kg or litre, so 250 g of tea is 0.25 kg = 2.5 packs of 100 g, and costs 2.5 x the pack price.
Two prices per variety: the shop average (mean of the LOW and HIGH shop prices) and the best distributor price.
Distributor prices in the sheet are ESTIMATES until real quotes replace them.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from .catalog import load_json
from .messages import UNIT_NAMES, fmt_qty


def dec(x) -> Decimal:
    return Decimal(str(x))


def money(x: Decimal) -> str:
    """276 or 77.50: whole rupees stay whole, anything else shows paise."""
    x = x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{x:.0f}" if x == x.to_integral_value() else f"{x:.2f}"


@dataclass
class Cost:
    shop: Decimal
    group: Decimal  # best distributor price (estimate)

    @property
    def saved(self) -> Decimal:
        return self.shop - self.group


class PriceBook:
    def __init__(self, sheet: dict | None = None):
        sheet = sheet or load_json("price_sheet.json")
        self.varieties: dict = sheet["varieties"]
        self.categories: dict = sheet["categories"]

    def is_category(self, item_id: str) -> bool:
        return item_id in self.categories

    def varieties_of(self, category_id: str) -> list[str]:
        return list(self.categories[category_id]["varieties"])

    def cost(self, variety_id: str, qty) -> Cost:
        """Price for qty (in kg or litre) of one variety. Needs no rounding until it is shown."""
        v = self.varieties[variety_id]
        packs = dec(qty) / dec(v["pack_amount"])
        best = v["best"] if v["best"] is not None else v["shop_avg"]
        return Cost(packs * dec(v["shop_avg"]), packs * dec(best))

    def price_label(self, variety_id: str, lang: str) -> str:
        """'kg', 'litre' or '100 g': what one price in the sheet is for."""
        v = self.varieties[variety_id]
        if v["pack_amount"] < 1:
            return f"{dec(v['pack_amount']) * 1000:g} g"
        return UNIT_NAMES.get(v["unit"], {}).get(lang) or v["unit"]


def qty_text(qty, unit: str, lang: str = "en") -> str:
    """0.25 kg -> '250 g', 0.5 litre -> '500 ml', 2 kg -> '2 kg'."""
    q = dec(qty)
    if q < 1 and unit in ("kg", "litre"):
        q, unit = q * 1000, "g" if unit == "kg" else "ml"
    name = UNIT_NAMES.get(unit, {}).get(lang) or unit
    return f"{fmt_qty(float(q.normalize()))} {name}"
