"""The groceries the bot knows: exactly the items in the team's price sheet (data/price_sheet.json).

Rebuild that file with scripts/import_price_sheet.py after the sheet changes. Units and number words
(in Kannada, Telugu, Hindi and English) still come from data/catalog.json.
"""
from __future__ import annotations

from .catalog import Catalog, load_json
from .pricing import PriceBook

EXTRA_UNITS = {"ml": ["ml", "mls", "millilitre", "milliliter", "millilitres", "ಎಂಎಲ್", "ఎంఎల్", "एमएल"],
               "packet": ["pack", "packs", "ಪ್ಯಾಕ್", "ప్యాక్", "पैक"]}


def load_catalog(sheet: dict | None = None) -> Catalog:
    """sheet=None reads data/price_sheet.json. The web server passes a sheet built from the database instead."""
    base = load_json("catalog.json")
    sheet = sheet or load_json("price_sheet.json")
    items = {}
    for vid, v in sheet["varieties"].items():
        items[vid] = {"name": v["name"], "unit": v["unit"], "pack_amount": v["pack_amount"], "aliases": v["aliases"],
                      "category": v["category"], "local_price": v["shop_avg"] / v["pack_amount"],
                      "wholesale_ref": (v["best"] if v["best"] is not None else v["shop_avg"]) / v["pack_amount"],
                      "price_source": v.get("price_source", "placeholder")}
    for cid, c in sheet["categories"].items():
        first = sheet["varieties"][c["varieties"][0]]
        items[cid] = {"name": c["name"], "unit": c["unit"], "pack_amount": first["pack_amount"],
                      "local_price": first["shop_avg"] / first["pack_amount"],
                      "wholesale_ref": (first["best"] or first["shop_avg"]) / first["pack_amount"],
                      "aliases": c["aliases"], "varieties": c["varieties"]}
    reg = load_json("regional.json")
    for iid, ta in reg["names_ta"].items():          # Tamil names and regional aliases, kept apart from the DB sheet
        if iid in items:
            items[iid]["name"] = {**items[iid]["name"], "ta": items[iid]["name"].get("ta") or ta}
    for iid, extra in reg["aliases"].items():
        if iid in items:
            have = {a.lower() for a in items[iid]["aliases"]}
            items[iid]["aliases"] = list(items[iid]["aliases"]) + [a for a in extra if a.lower() not in have]
    units = {k: list(v) for k, v in base["units"].items()}
    for canon, words in EXTRA_UNITS.items():
        units.setdefault(canon, []).extend(words)
    return Catalog({"items": items, "units": units, "number_words": base["number_words"]})


def load_prices(sheet: dict | None = None) -> PriceBook:
    return PriceBook(sheet)
