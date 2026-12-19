"""The central grocery catalogue, kept in the existing `items` table (plus item_groups for 'which variety?' groups).

Everything the ordering bot knows comes from here: build_sheet() turns the active rows into the structure that
app.grocery.load_catalog() and app.pricing.PriceBook read, so an admin edit changes what the bot extracts and prices.
Prices are stored per unit (per kg or per litre). A variety sold per 100 g keeps pack_amount 0.1.
"""
from __future__ import annotations

import json
import re
import time
from decimal import Decimal

from .accounts import Actor, PortalError
from .catalog import Catalog, load_json

CATEGORIES = ["Rice and grains", "Pulses and dals", "Cooking oils", "Spices", "Sugar and salt", "Vegetables",
              "Household essentials", "Other groceries"]
UNITS = ["kg", "litre", "packet", "piece"]
PACKS = {"1": 1.0, "500 g": 0.5, "250 g": 0.25, "100 g": 0.1, "50 g": 0.05}
LANGS = ("en", "kn", "te", "hi", "ta")
SHEET_SOURCE = "price sheet v2 (distributor prices are estimates)"
CATEGORY_OF = {"rice": CATEGORIES[0], "wheat_flour": CATEGORIES[0], "toor_dal": CATEGORIES[1], "moong_dal": CATEGORIES[1],
               "chana_dal": CATEGORIES[1], "sunflower_oil": CATEGORIES[2], "red_chilli_powder": CATEGORIES[3],
               "sugar": CATEGORIES[4], "salt": CATEGORIES[4], "jaggery": CATEGORIES[4], "onion": CATEGORIES[5],
               "tomato": CATEGORIES[5], "brinjal": CATEGORIES[5], "potato": CATEGORIES[5], "carrot": CATEGORIES[5],
               "tea_powder": CATEGORIES[7], "coffee_powder": CATEGORIES[7]}

GROUPS_SCHEMA = "CREATE TABLE IF NOT EXISTS item_groups (group_id TEXT PRIMARY KEY, name_json TEXT NOT NULL, aliases_json TEXT NOT NULL)"


def _dec(x):
    return Decimal(str(x))


def bootstrap(store) -> None:
    """Load the price sheet into the database once. Safe to run again: it never overwrites admin edits."""
    store.db.execute(GROUPS_SCHEMA)
    sheet = load_json("price_sheet.json")
    now = time.time()
    first = not store.db.execute("SELECT 1 FROM items WHERE price_source = ?", (SHEET_SOURCE,)).fetchone()
    for gid, c in sheet["categories"].items():
        store.db.execute("INSERT OR IGNORE INTO item_groups VALUES (?,?,?)",
                         (gid, json.dumps(c["name"], ensure_ascii=False), json.dumps(c["aliases"], ensure_ascii=False)))
    for vid, v in sheet["varieties"].items():
        pack = v["pack_amount"]
        best = v["best"] if v["best"] is not None else v["shop_avg"]
        group = v["category"] if v["category"] in sheet["categories"] else None
        row = store.db.execute("SELECT price_source FROM items WHERE item_id = ?", (vid,)).fetchone()
        values = (json.dumps(v["name"], ensure_ascii=False), v["unit"], v["shop_avg"] / pack, best / pack,
                  json.dumps(v["aliases"], ensure_ascii=False), SHEET_SOURCE, now, CATEGORY_OF.get(v["category"], CATEGORIES[7]),
                  group, pack, vid)
        if row is None:
            store.db.execute("INSERT INTO items (name_json, unit, local_price, wholesale_ref, aliases_json, price_source, "
                             "updated_at, category, group_id, pack_amount, item_id, active, created_at) "
                             "VALUES (?,?,?,?,?,?,?,?,?,?,?,1,?)", values + (now,))
        elif row["price_source"] == "placeholder":   # an old starter item with the same id: take the sheet's definition
            store.db.execute("UPDATE items SET name_json=?, unit=?, local_price=?, wholesale_ref=?, aliases_json=?, "
                             "price_source=?, updated_at=?, category=?, group_id=?, pack_amount=?, active=1 WHERE item_id=?", values)
    if first:  # old starter items that are not in the sheet are switched off (kept in the database, not deleted)
        ids = list(sheet["varieties"])
        store.db.execute(f"UPDATE items SET active = 0 WHERE item_id NOT IN ({','.join('?' * len(ids))})", ids)
    _resync(store, sheet)
    store.db.commit()


def _resync(store, sheet) -> None:
    """When data/price_sheet.json changes (a newer Excel), bring the rows that still come from the sheet up to date:
    prices and names are refreshed, new aliases are added, and items dropped from the sheet are switched off.
    Rows an admin changed the price of (price_source is no longer the sheet's) are left alone."""
    import hashlib
    store.db.execute("CREATE TABLE IF NOT EXISTS catalogue_meta (key TEXT PRIMARY KEY, value TEXT)")
    sig = hashlib.sha1(json.dumps(sheet, sort_keys=True).encode()).hexdigest()
    cur = store.db.execute("SELECT value FROM catalogue_meta WHERE key='sheet_sig'").fetchone()
    if cur and cur["value"] == sig:
        return
    now = time.time()
    for vid, v in sheet["varieties"].items():
        row = store.db.execute("SELECT * FROM items WHERE item_id = ?", (vid,)).fetchone()
        if row is None or row["price_source"] != SHEET_SOURCE:
            continue
        pack = v["pack_amount"]
        best = v["best"] if v["best"] is not None else v["shop_avg"]
        names = {**json.loads(row["name_json"] or "{}"), **v["name"]}
        aliases = list(json.loads(row["aliases_json"] or "[]"))
        aliases += [a for a in v["aliases"] if a not in aliases]
        store.db.execute("UPDATE items SET name_json=?, unit=?, local_price=?, wholesale_ref=?, aliases_json=?, updated_at=?, "
                         "category=?, group_id=?, pack_amount=?, active=1 WHERE item_id=?",
                         (json.dumps(names, ensure_ascii=False), v["unit"], v["shop_avg"] / pack, best / pack,
                          json.dumps(aliases, ensure_ascii=False), now, CATEGORY_OF.get(v["category"], CATEGORIES[7]),
                          v["category"] if v["category"] in sheet["categories"] else None, pack, vid))
    ids = list(sheet["varieties"])
    store.db.execute(f"UPDATE items SET active = 0 WHERE price_source = ? AND item_id NOT IN ({','.join('?' * len(ids))})",
                     [SHEET_SOURCE, *ids])
    for gid, c in sheet["categories"].items():
        store.db.execute("INSERT OR REPLACE INTO item_groups VALUES (?,?,?)",
                         (gid, json.dumps(c["name"], ensure_ascii=False), json.dumps(c["aliases"], ensure_ascii=False)))
    store.db.execute("INSERT OR REPLACE INTO catalogue_meta VALUES ('sheet_sig', ?)", (sig,))


def _photo_urls() -> dict:
    try:
        return load_json("image_urls.json")
    except Exception:
        return {}


def groups(store) -> dict:
    store.db.execute(GROUPS_SCHEMA)
    return {r["group_id"]: {"name": json.loads(r["name_json"]), "aliases": json.loads(r["aliases_json"])}
            for r in store.db.execute("SELECT * FROM item_groups ORDER BY group_id")}


def build_sheet(store) -> dict:
    """Active catalogue rows -> {'varieties': ..., 'categories': ...} for load_catalog() and PriceBook."""
    grp = groups(store)
    items = store.get_items()
    order = [r[0] for r in store.db.execute("SELECT item_id FROM items ORDER BY rowid")]   # sheet order, not A-Z
    members: dict[str, list] = {}
    for iid in [i for i in order if i in items]:
        it = items[iid]
        if it["group_id"] in grp:
            members.setdefault(it["group_id"], []).append(iid)
    varieties, categories = {}, {}
    for iid, it in items.items():
        pack = _dec(it["pack_amount"])
        gid = it["group_id"] if it["group_id"] in grp else None
        aliases = list(it["aliases"])
        if gid and len(members[gid]) == 1:       # a group with one active item is just that item
            aliases += grp[gid]["aliases"]
        varieties[iid] = {"category": gid or iid, "name": it["name"], "unit": it["unit"], "pack_amount": float(pack),
                          "shop_avg": float(_dec(it["local_price"]) * pack), "best": float(_dec(it["wholesale_ref"]) * pack),
                          "aliases": aliases, "price_source": it["price_source"], "image": it["image"],
                          "photo": _photo_urls().get(iid, "")}
    for gid, ids in members.items():
        if len(ids) >= 2:
            first = items[ids[0]]
            categories[gid] = {"name": grp[gid]["name"], "unit": first["unit"], "varieties": ids,
                               "aliases": grp[gid]["aliases"]}
    return {"varieties": varieties, "categories": categories}


# ---------------------------------------------------------------- validation and CRUD
def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:40]


def _clean_name(raw) -> dict:
    name = {k: str(raw.get(k, "")).strip() for k in LANGS if isinstance(raw, dict)}
    if not name.get("en"):
        raise PortalError(400, "English name is required")
    for k in LANGS:                    # the bot falls back to English for a missing translation
        name[k] = name.get(k) or name["en"]
    return name


def _clean_aliases(raw, name: dict) -> list[str]:
    if isinstance(raw, str):
        raw = re.split(r"[,\n;]", raw)
    out = []
    for a in list(raw or []) + [name["en"]]:
        a = " ".join(str(a).split())
        if a and a.lower() not in [x.lower() for x in out]:
            out.append(a)
    return out


def _alias_conflicts(store, aliases, ignore_id=None) -> list[str]:
    taken: dict[tuple, str] = {}
    for iid, it in store.get_items().items():
        if iid != ignore_id:
            for a in it["aliases"]:
                taken[tuple(Catalog.tokenize(a))] = it["name"]["en"]
    for g in groups(store).values():
        for a in g["aliases"]:
            taken.setdefault(tuple(Catalog.tokenize(a)), g["name"]["en"])
    return [f'"{a}" already belongs to {taken[tuple(Catalog.tokenize(a))]}' for a in aliases
            if tuple(Catalog.tokenize(a)) in taken]


def _prices(data: dict) -> tuple[float, float, float]:
    pack_key = str(data.get("pack", "1"))
    if pack_key not in PACKS:
        raise PortalError(400, f"pack must be one of {', '.join(PACKS)}")
    pack = PACKS[pack_key]
    try:
        shop = _dec(data.get("shop_price"))
        ref = _dec(data["ref_price"]) if str(data.get("ref_price", "")).strip() else shop
    except Exception:
        raise PortalError(400, "shop_price must be a number")
    if shop <= 0 or ref <= 0 or shop > 100000 or ref > 100000:
        raise PortalError(400, "prices must be above 0")
    return float(shop / _dec(pack)), float(ref / _dec(pack)), pack


def _validate(store, data: dict, item_id=None) -> dict:
    name = _clean_name(data.get("name"))
    if data.get("category") not in CATEGORIES:
        raise PortalError(400, "category must be one of: " + ", ".join(CATEGORIES))
    unit = data.get("unit")
    if unit not in UNITS:
        raise PortalError(400, "unit must be one of: " + ", ".join(UNITS))
    if unit in ("packet", "piece"):
        data = {**data, "pack": "1"}
    local, ref, pack = _prices(data)
    aliases = _clean_aliases(data.get("aliases"), name)
    bad = _alias_conflicts(store, aliases, item_id)
    if bad:
        raise PortalError(409, "Alias conflict: " + "; ".join(bad))
    gid = data.get("group_id") or None
    if gid and gid not in groups(store):
        raise PortalError(400, "unknown variety group")
    return {"name": name, "category": data["category"], "unit": unit, "local": local, "ref": ref, "pack": pack,
            "aliases": aliases, "group": gid, "description": str(data.get("description", ""))[:500],
            "active": 0 if data.get("active") in (False, 0, "0", "false") else 1}


def public_item(store, iid: str, it: dict) -> dict:
    pack = _dec(it["pack_amount"])
    return {"item_id": iid, "name": it["name"], "category": it["category"], "unit": it["unit"], "group_id": it["group_id"],
            "pack": next((k for k, v in PACKS.items() if v == float(pack)), "1"),
            "shop_price": float(_dec(it["local_price"]) * pack), "ref_price": float(_dec(it["wholesale_ref"]) * pack),
            "price_source": it["price_source"], "aliases": it["aliases"], "description": it["description"],
            "image": it["image"], "active": bool(it["active"]), "created_at": it["created_at"],
            "updated_at": it["updated_at"]}


def list_items(store, q: str = "", category: str = "", include_inactive=True) -> list[dict]:
    out = []
    for iid, it in store.get_items(include_inactive).items():
        hay = " ".join(it["name"].values()) + " " + " ".join(it["aliases"]) + " " + iid
        if q and q.lower() not in hay.lower():
            continue
        if category and it["category"] != category:
            continue
        out.append(public_item(store, iid, it))
    return out


def create_item(store, acc, actor: Actor, data: dict) -> str:
    v = _validate(store, data)
    iid = _slug(data.get("item_id") or v["name"]["en"])
    if not iid:
        raise PortalError(400, "could not make an item id from the name")
    if store.db.execute("SELECT 1 FROM items WHERE item_id = ?", (iid,)).fetchone():
        raise PortalError(409, f"item id '{iid}' already exists")
    now = time.time()
    store.db.execute(
        "INSERT INTO items (item_id, name_json, unit, local_price, wholesale_ref, aliases_json, price_source, updated_at, "
        "category, group_id, pack_amount, description, active, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (iid, json.dumps(v["name"], ensure_ascii=False), v["unit"], v["local"], v["ref"],
         json.dumps(v["aliases"], ensure_ascii=False), f"admin entry by {actor.username}", now, v["category"], v["group"],
         v["pack"], v["description"], v["active"], now))
    store.db.execute("INSERT INTO price_history (item_id, local_price, wholesale_ref, source, recorded_at) VALUES (?,?,?,?,?)",
                     (iid, v["local"], v["ref"], f"admin entry by {actor.username}", now))
    store.db.commit()
    acc.audit(actor, "catalogue.create", "item", iid, None, public_item(store, iid, store.get_items(True)[iid]))
    return iid


def update_item(store, acc, actor: Actor, iid: str, data: dict) -> None:
    items = store.get_items(True)
    if iid not in items:
        raise PortalError(404, "item not found")
    before = public_item(store, iid, items[iid])
    merged = {**before, **data}
    merged["pack"] = data.get("pack", before["pack"])
    v = _validate(store, merged, iid)
    now = time.time()
    price_changed = (abs(v["local"] - items[iid]["local_price"]) > 1e-9 or abs(v["ref"] - items[iid]["wholesale_ref"]) > 1e-9)
    store.db.execute(
        "UPDATE items SET name_json=?, unit=?, local_price=?, wholesale_ref=?, aliases_json=?, updated_at=?, category=?, "
        "group_id=?, pack_amount=?, description=?, active=?, price_source=? WHERE item_id=?",
        (json.dumps(v["name"], ensure_ascii=False), v["unit"], v["local"], v["ref"],
         json.dumps(v["aliases"], ensure_ascii=False), now, v["category"], v["group"], v["pack"], v["description"],
         v["active"], f"admin entry by {actor.username}" if price_changed else items[iid]["price_source"], iid))
    if price_changed:   # price history is kept: old bills and cycles never read the live price again
        store.db.execute("INSERT INTO price_history (item_id, local_price, wholesale_ref, source, recorded_at) VALUES (?,?,?,?,?)",
                         (iid, v["local"], v["ref"], f"admin entry by {actor.username}", now))
    store.db.commit()
    acc.audit(actor, "catalogue.update", "item", iid, before, public_item(store, iid, store.get_items(True)[iid]),
              reason=str(data.get("reason", "")))


def set_item_active(store, acc, actor: Actor, iid: str, active: bool) -> None:
    items = store.get_items(True)
    if iid not in items:
        raise PortalError(404, "item not found")
    store.db.execute("UPDATE items SET active = ?, updated_at = ? WHERE item_id = ?", (int(active), time.time(), iid))
    store.db.commit()
    acc.audit(actor, "catalogue.enable" if active else "catalogue.disable", "item", iid,
              {"active": bool(items[iid]["active"])}, {"active": active})


def delete_item(store, acc, actor: Actor, iid: str) -> dict:
    """Hard-delete only if nothing refers to the item; otherwise switch it off so history stays readable."""
    items = store.get_items(True)
    if iid not in items:
        raise PortalError(404, "item not found")
    used = store.db.execute("SELECT 1 FROM orders WHERE item_id = ?", (iid,)).fetchone()
    if not used and _has(store, "distributor_prices"):
        used = store.db.execute("SELECT 1 FROM distributor_prices WHERE item_id = ?", (iid,)).fetchone()
    before = public_item(store, iid, items[iid])
    if used:
        store.db.execute("UPDATE items SET active = 0, updated_at = ? WHERE item_id = ?", (time.time(), iid))
        store.db.commit()
        acc.audit(actor, "catalogue.deactivate", "item", iid, before, {"active": False}, reason="in use, kept for history")
        return {"deleted": False, "deactivated": True}
    store.db.execute("DELETE FROM items WHERE item_id = ?", (iid,))
    store.db.commit()
    acc.audit(actor, "catalogue.delete", "item", iid, before, None)
    return {"deleted": True, "deactivated": False}


def _has(store, table: str) -> bool:
    return bool(store.db.execute("SELECT 1 FROM sqlite_master WHERE name = ?", (table,)).fetchone())


def create_group(store, acc, actor: Actor, data: dict) -> str:
    name = _clean_name(data.get("name"))
    gid = _slug(data.get("group_id") or name["en"])
    store.db.execute(GROUPS_SCHEMA)
    if store.db.execute("SELECT 1 FROM item_groups WHERE group_id = ?", (gid,)).fetchone():
        raise PortalError(409, "group already exists")
    aliases = _clean_aliases(data.get("aliases"), name)
    bad = _alias_conflicts(store, aliases)
    if bad:
        raise PortalError(409, "Alias conflict: " + "; ".join(bad))
    store.db.execute("INSERT INTO item_groups VALUES (?,?,?)", (gid, json.dumps(name, ensure_ascii=False),
                                                                 json.dumps(aliases, ensure_ascii=False)))
    store.db.commit()
    acc.audit(actor, "catalogue.group.create", "group", gid, None, {"name": name, "aliases": aliases})
    return gid
