"""Distributor prices, village baskets, quotes, collector approval, bills, payments and delivery.

Reuses the existing business logic instead of copying it:
  - sourcing.Quote and sourcing.pick_best choose the recommended distributor (lowest landed cost, clean quotes first)
  - billing.split_bill makes the household bills
  - Store.save_cycle writes the settled cycle, its quotes and its bills
This module only collects the real inputs (distributor prices and quotes) and enforces who may do what.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import time
from dataclasses import asdict

from .accounts import Actor, PortalError
from .billing import split_bill
from .sourcing import SANITY_LIMIT, Quote, pick_best

SCHEMA = """
CREATE TABLE IF NOT EXISTS distributor_prices (
    distributor_id TEXT, item_id TEXT, price REAL NOT NULL, available INTEGER NOT NULL DEFAULT 1, stock REAL,
    min_qty REAL DEFAULT 0, valid_until TEXT, pack_note TEXT DEFAULT '', updated_at REAL,
    PRIMARY KEY (distributor_id, item_id));
CREATE TABLE IF NOT EXISTS distributor_price_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT, distributor_id TEXT, item_id TEXT, price REAL, available INTEGER,
    valid_until TEXT, actor TEXT, recorded_at REAL);
CREATE TABLE IF NOT EXISTS baskets (
    id INTEGER PRIMARY KEY AUTOINCREMENT, village TEXT, status TEXT NOT NULL, totals_json TEXT, by_user_json TEXT,
    households INTEGER, closed_at REAL, closed_by TEXT, chosen_distributor TEXT, approved_by TEXT, approved_at REAL,
    approval_note TEXT, cycle_id INTEGER);
CREATE TABLE IF NOT EXISTS distributor_quotes (
    id INTEGER PRIMARY KEY AUTOINCREMENT, basket_id INTEGER, distributor_id TEXT, version INTEGER, status TEXT,
    lines_json TEXT, items_cost REAL, delivery_fee REAL, landed_total REAL, unavailable_json TEXT, notes TEXT,
    valid_until TEXT, submitted_at REAL, submitted_by TEXT, decision_reason TEXT);
"""
HUB_FEE_PCT = 0.03
DELIVERY_STATES = ("pending", "dispatched", "delivered")


def _num(v, name, minimum=0.0, maximum=1e7, allow_none=False):
    if v in (None, "") and allow_none:
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        raise PortalError(400, f"{name} must be a number")
    if not (minimum <= x <= maximum):
        raise PortalError(400, f"{name} must be between {minimum:g} and {maximum:g}")
    return x


def _date(v, name, required=False):
    if not v:
        if required:
            raise PortalError(400, f"{name} is required")
        return None
    try:
        dt.date.fromisoformat(str(v))
    except ValueError:
        raise PortalError(400, f"{name} must be a date like 2026-12-31")
    return str(v)


def mask_phone(phone: str) -> str:
    return "xxxxxx" + phone[-4:] if phone and len(phone) >= 4 else "xxxx"


class Market:
    def __init__(self, store, acc, provider):
        """provider() -> (Catalog, PriceBook) built from the live catalogue."""
        self.store, self.acc, self.provider = store, acc, provider
        self.db = store.db
        self.db.executescript(SCHEMA)
        self.db.commit()

    # ------------------------------------------------------------ permission helpers
    @staticmethod
    def need(actor: Actor | None, *roles: str) -> Actor:
        if actor is None:
            raise PortalError(401, "Please log in")
        if actor.role not in roles:
            raise PortalError(403, "You do not have permission for this")
        return actor

    def village_ok(self, actor: Actor, village: str) -> None:
        if actor.role == "admin":
            return
        if actor.role == "collector" and village in actor.villages:
            return
        raise PortalError(403, "This village is not assigned to you")

    def _basket(self, basket_id: int) -> dict:
        row = self.db.execute("SELECT * FROM baskets WHERE id = ?", (basket_id,)).fetchone()
        if not row:
            raise PortalError(404, "basket not found")
        return dict(row)

    # ------------------------------------------------------------ distributors
    PROFILE = ("name", "contact_person", "phone", "address", "service_villages", "min_order_value", "delivery_fee", "status")

    def distributor(self, did: str) -> dict:
        row = self.db.execute("SELECT * FROM distributors WHERE id = ?", (did,)).fetchone()
        if not row:
            raise PortalError(404, "distributor not found")
        d = dict(row)
        d["service_villages"] = [v for v in (d.get("service_villages") or "").split(",") if v]
        return {k: d.get(k) for k in ("id", "name", "contact_person", "phone", "address", "service_villages",
                                       "min_order_value", "delivery_fee", "status", "demo")}

    def list_distributors(self) -> list[dict]:
        return [self.distributor(r["id"]) for r in self.db.execute("SELECT id FROM distributors ORDER BY id")]

    def update_profile(self, actor: Actor, did: str, data: dict) -> dict:
        self._own(actor, did)
        before = self.distributor(did)
        name = str(data.get("name", before["name"])).strip()
        if not name:
            raise PortalError(400, "business name is required")
        status = data.get("status", before["status"])
        if status not in ("active", "paused"):
            raise PortalError(400, "status must be active or paused")
        villages = data.get("service_villages", before["service_villages"])
        if isinstance(villages, str):
            villages = [v.strip() for v in villages.split(",") if v.strip()]
        phone = str(data.get("phone", before["phone"] or "")).strip()
        if phone and not re.fullmatch(r"[+\d][\d\s-]{6,15}", phone):
            raise PortalError(400, "phone number looks wrong")
        self.db.execute(
            "UPDATE distributors SET name=?, contact_person=?, phone=?, address=?, service_villages=?, min_order_value=?, "
            "delivery_fee=?, status=?, active=? WHERE id=?",
            (name, str(data.get("contact_person", before["contact_person"] or "")).strip(), phone,
             str(data.get("address", before["address"] or "")).strip(), ",".join(villages),
             _num(data.get("min_order_value", before["min_order_value"] or 0), "minimum order value"),
             _num(data.get("delivery_fee", before["delivery_fee"] or 0), "delivery charge"), status,
             1 if status == "active" else 0, did))
        self.db.commit()
        after = self.distributor(did)
        self.acc.audit(actor, "distributor.profile", "distributor", did, before, after)
        return after

    def create_distributor(self, actor: Actor, data: dict) -> str:
        self.need(actor, "admin")
        name = str(data.get("name", "")).strip()
        if not name:
            raise PortalError(400, "business name is required")
        did = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:24] or "dist"
        n = 1
        base = did
        while self.db.execute("SELECT 1 FROM distributors WHERE id = ?", (did,)).fetchone():
            n += 1
            did = f"{base}-{n}"
        self.db.execute("INSERT INTO distributors (id, name, price_multiplier, delivery_fee, active, status) "
                        "VALUES (?, ?, 1.0, ?, 1, 'active')", (did, name, _num(data.get("delivery_fee", 0), "delivery charge")))
        self.db.commit()
        self.acc.audit(actor, "distributor.create", "distributor", did, None, {"name": name})
        return did

    def _own(self, actor: Actor, did: str) -> None:
        if actor.role == "admin":
            return
        if actor.role == "distributor" and actor.distributor_id == did:
            return
        raise PortalError(403, "You can only manage your own seller account")

    # ------------------------------------------------------------ distributor prices
    def my_products(self, actor: Actor, did: str) -> list[dict]:
        self._own(actor, did)
        cat, prices = self.provider()
        rows = {r["item_id"]: dict(r) for r in self.db.execute("SELECT * FROM distributor_prices WHERE distributor_id = ?", (did,))}
        out = []
        for iid, it in self.store.get_items().items():
            r = rows.get(iid)
            out.append({"item_id": iid, "name": it["name"], "category": it["category"], "unit": it["unit"],
                        "reference_price": it["wholesale_ref"], "supplied": r is not None,
                        "price": r["price"] if r else None, "available": bool(r["available"]) if r else None,
                        "stock": r["stock"] if r else None, "min_qty": r["min_qty"] if r else None,
                        "valid_until": r["valid_until"] if r else None, "pack_note": r["pack_note"] if r else "",
                        "updated_at": r["updated_at"] if r else None})
        return out

    def set_product(self, actor: Actor, did: str, item_id: str, data: dict) -> dict:
        self._own(actor, did)
        if item_id not in self.store.get_items():
            raise PortalError(404, "item is not in the active catalogue")
        price = _num(data.get("price"), "price", 0.01, 100000)
        available = 0 if data.get("available") in (False, 0, "0", "false") else 1
        stock = _num(data.get("stock"), "stock", 0, 1e7, allow_none=True)
        min_qty = _num(data.get("min_qty") or 0, "minimum order quantity", 0, 1e6)
        valid = _date(data.get("valid_until"), "price valid until", required=True)
        if valid < dt.date.today().isoformat():
            raise PortalError(400, "price validity date is in the past")
        before = self.db.execute("SELECT * FROM distributor_prices WHERE distributor_id=? AND item_id=?", (did, item_id)).fetchone()
        now = time.time()
        self.db.execute(
            "INSERT OR REPLACE INTO distributor_prices VALUES (?,?,?,?,?,?,?,?,?)",
            (did, item_id, price, available, stock, min_qty, valid, str(data.get("pack_note", ""))[:120], now))
        self.db.execute("INSERT INTO distributor_price_history (distributor_id, item_id, price, available, valid_until, actor, recorded_at) "
                        "VALUES (?,?,?,?,?,?,?)", (did, item_id, price, available, valid, actor.label(), now))
        self.db.commit()
        self.acc.audit(actor, "distributor.price", "distributor_price", f"{did}/{item_id}",
                       dict(before) if before else None, {"price": price, "available": available, "valid_until": valid})
        return {"ok": True}

    def remove_product(self, actor: Actor, did: str, item_id: str) -> None:
        self._own(actor, did)
        before = self.db.execute("SELECT * FROM distributor_prices WHERE distributor_id=? AND item_id=?", (did, item_id)).fetchone()
        if before:
            self.db.execute("DELETE FROM distributor_prices WHERE distributor_id=? AND item_id=?", (did, item_id))
            self.db.commit()
            self.acc.audit(actor, "distributor.product.remove", "distributor_price", f"{did}/{item_id}", dict(before), None)

    def price_history(self, actor: Actor, did: str, item_id: str) -> list[dict]:
        self._own(actor, did)
        return [dict(r) for r in self.db.execute(
            "SELECT * FROM distributor_price_history WHERE distributor_id=? AND item_id=? ORDER BY id DESC LIMIT 50", (did, item_id))]

    # ------------------------------------------------------------ baskets
    def village_ids(self) -> list[str]:
        ids = {r[0] for r in self.db.execute("SELECT id FROM villages")}
        return sorted(ids)

    def open_basket(self, village: str) -> dict:
        b = self.store.basket(village)
        return {"totals": b["totals"], "households": b["households"]}

    def active_basket(self, village: str) -> dict | None:
        row = self.db.execute("SELECT * FROM baskets WHERE village = ? AND status = 'quoting' ORDER BY id DESC LIMIT 1",
                              (village,)).fetchone()
        return dict(row) if row else None

    def close_basket(self, actor: Actor, village: str) -> int:
        self.need(actor, "admin", "collector")
        self.village_ok(actor, village)
        if self.active_basket(village):
            raise PortalError(409, "A basket is already waiting for seller quotes in this village")
        basket = self.store.basket(village)
        if not basket["totals"]:
            raise PortalError(409, "There are no confirmed orders to close")
        self.db.execute("UPDATE orders SET status = 'locked' WHERE village = ? AND status = 'open'", (village,))
        cur = self.db.execute(
            "INSERT INTO baskets (village, status, totals_json, by_user_json, households, closed_at, closed_by) "
            "VALUES (?, 'quoting', ?, ?, ?, ?, ?)",
            (village, json.dumps(basket["totals"]), json.dumps(basket["by_user"]), basket["households"], time.time(),
             actor.label()))
        self.db.commit()
        self.acc.audit(actor, "basket.close", "basket", cur.lastrowid, None,
                       {"village": village, "households": basket["households"], "items": len(basket["totals"])})
        return cur.lastrowid

    def basket_view(self, actor: Actor, basket_id: int, private: bool = False) -> dict:
        b = self._basket(basket_id)
        if actor.role in ("admin", "collector"):
            self.village_ok(actor, b["village"])
        elif actor.role == "distributor":
            d = self.distributor(actor.distributor_id)
            if d["service_villages"] and b["village"] not in d["service_villages"]:
                raise PortalError(403, "This village is outside your service area")
        else:
            raise PortalError(403, "You do not have permission for this")
        cat, prices = self.provider()
        totals, by_user = json.loads(b["totals_json"]), json.loads(b["by_user_json"])
        items = []
        for iid, qty in totals.items():
            spec = cat.items.get(iid)
            items.append({"item_id": iid, "name": spec["name"] if spec else {"en": iid}, "unit": spec["unit"] if spec else "",
                          "qty": round(qty, 3), "households": sum(1 for u in by_user.values() if iid in u)})
        out = {k: b[k] for k in ("id", "village", "status", "households", "closed_at", "chosen_distributor", "approved_at",
                                  "approval_note", "cycle_id")}
        out["items"] = items
        return out

    def baskets(self, actor: Actor, status: str | None = None) -> list[dict]:
        rows = self.db.execute("SELECT id, village, status FROM baskets ORDER BY id DESC LIMIT 100").fetchall()
        out = []
        for r in rows:
            if status and r["status"] != status:
                continue
            try:
                out.append(self.basket_view(actor, r["id"]))
            except PortalError:
                continue
        return out

    # ------------------------------------------------------------ quotes
    def quote_requests(self, actor: Actor) -> list[dict]:
        self.need(actor, "distributor")
        out = []
        for b in self.baskets(actor, "quoting"):
            mine = self._latest_quote(b["id"], actor.distributor_id)
            b["my_quote"] = mine and {"id": mine["id"], "version": mine["version"], "landed_total": mine["landed_total"],
                                      "status": mine["status"]}
            out.append(b)
        return out

    def _latest_quote(self, basket_id: int, did: str) -> dict | None:
        row = self.db.execute("SELECT * FROM distributor_quotes WHERE basket_id=? AND distributor_id=? ORDER BY version DESC LIMIT 1",
                              (basket_id, did)).fetchone()
        return self._quote_dict(row) if row else None

    @staticmethod
    def _quote_dict(row) -> dict:
        d = dict(row)
        d["lines"] = json.loads(d.pop("lines_json") or "[]")
        d["unavailable"] = json.loads(d.pop("unavailable_json") or "[]")
        return d

    def request_form(self, actor: Actor, basket_id: int) -> dict:
        """What the distributor sees: items to quote, their own list price as the starting value, and any earlier quote."""
        self.need(actor, "distributor")
        view = self.basket_view(actor, basket_id)
        d = self.distributor(actor.distributor_id)
        own = {r["item_id"]: dict(r) for r in self.db.execute(
            "SELECT * FROM distributor_prices WHERE distributor_id = ?", (actor.distributor_id,))}
        for it in view["items"]:
            p = own.get(it["item_id"])
            it["list_price"] = p["price"] if p and p["available"] else None
            it["list_available"] = bool(p["available"]) if p else None
            it["min_qty"] = p["min_qty"] if p else None
            it["stock"] = p["stock"] if p else None
        return {"basket": view, "distributor": d, "my_quote": self._latest_quote(basket_id, actor.distributor_id)}

    def submit_quote(self, actor: Actor, basket_id: int, data: dict) -> dict:
        self.need(actor, "distributor")
        did = actor.distributor_id
        b = self._basket(basket_id)
        view = self.basket_view(actor, basket_id)       # also checks the service area
        if b["status"] != "quoting":
            raise PortalError(409, "This basket is no longer open for quotes. An accepted quote cannot be changed.")
        d = self.distributor(did)
        if d["status"] != "active":
            raise PortalError(409, "Your business status is paused")
        totals = json.loads(b["totals_json"])
        lines, unavailable, items_cost = [], [], 0.0
        given = {str(l.get("item_id")): l for l in data.get("lines", [])}
        for iid, qty in totals.items():
            line = given.get(iid)
            if line is None:
                raise PortalError(400, f"quote line missing for {iid}")
            if line.get("available") in (False, 0, "0", "false"):
                unavailable.append(iid)
                lines.append({"item_id": iid, "qty": qty, "price": None, "available": False, "amount": 0})
                continue
            price = _num(line.get("price"), f"price for {iid}", 0.01, 100000)
            amount = round(price * qty, 2)
            items_cost += amount
            lines.append({"item_id": iid, "qty": qty, "price": price, "available": True, "amount": amount})
        delivery = _num(data.get("delivery_fee", d["delivery_fee"] or 0), "delivery charge")
        valid = _date(data.get("valid_until"), "quote valid until", required=True)
        if valid < dt.date.today().isoformat():
            raise PortalError(400, "quote validity date is in the past")
        prev = self._latest_quote(basket_id, did)
        version = (prev["version"] if prev else 0) + 1
        if prev:
            self.db.execute("UPDATE distributor_quotes SET status = 'superseded' WHERE id = ?", (prev["id"],))
        cur = self.db.execute(
            "INSERT INTO distributor_quotes (basket_id, distributor_id, version, status, lines_json, items_cost, delivery_fee, "
            "landed_total, unavailable_json, notes, valid_until, submitted_at, submitted_by) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (basket_id, did, version, "submitted", json.dumps(lines), round(items_cost, 2), delivery,
             round(items_cost + delivery, 2), json.dumps(unavailable), str(data.get("notes", ""))[:300], valid, time.time(),
             actor.label()))
        self.db.commit()
        self.acc.audit(actor, "quote.submit", "quote", cur.lastrowid, None,
                       {"basket": basket_id, "version": version, "landed_total": round(items_cost + delivery, 2),
                        "unavailable": unavailable})
        return {"quote_id": cur.lastrowid, "version": version, "items_cost": round(items_cost, 2),
                "delivery_fee": delivery, "landed_total": round(items_cost + delivery, 2), "unavailable": unavailable}

    def my_quotes(self, actor: Actor) -> list[dict]:
        self.need(actor, "distributor")
        rows = self.db.execute("SELECT * FROM distributor_quotes WHERE distributor_id = ? ORDER BY id DESC LIMIT 100",
                               (actor.distributor_id,)).fetchall()
        out = []
        for r in rows:
            q = self._quote_dict(r)
            q["village"] = self._basket(q["basket_id"])["village"]
            out.append(q)
        return out

    # ------------------------------------------------------------ comparison and approval
    def comparison(self, actor: Actor, basket_id: int) -> dict:
        self.need(actor, "admin", "collector")
        b = self._basket(basket_id)
        self.village_ok(actor, b["village"])
        cat, prices = self.provider()
        totals, by_user = json.loads(b["totals_json"]), json.loads(b["by_user_json"])
        today = dt.date.today().isoformat()
        rows = self.db.execute("SELECT * FROM distributor_quotes WHERE basket_id = ? AND status IN ('submitted','accepted','rejected') "
                               "ORDER BY id", (basket_id,)).fetchall()
        quotes, details = [], []
        for r in rows:
            q = self._quote_dict(r)
            d = self.distributor(q["distributor_id"])
            unit_prices = {l["item_id"]: l["price"] for l in q["lines"] if l["available"]}
            flags = []
            if q["unavailable"]:
                flags.append("incomplete: " + ", ".join(cat.name(i) if i in cat.items else i for i in q["unavailable"]) + " not available")
            if q["valid_until"] < today:
                flags.append("quote has expired")
            if d["min_order_value"] and q["items_cost"] < d["min_order_value"]:
                flags.append(f"below minimum order Rs {d['min_order_value']:g}")
            if d["status"] != "active":
                flags.append("distributor is paused")
            for iid, price in unit_prices.items():
                ref = cat.items[iid]["wholesale_ref"] if iid in cat.items else None
                if ref and price > ref * SANITY_LIMIT:
                    flags.append(f"{cat.name(iid)} priced above reference")
            quote = Quote(q["distributor_id"], d["name"], unit_prices, q["items_cost"], q["delivery_fee"], q["landed_total"], flags)
            quotes.append(quote)
            details.append({"quote_id": q["id"], "status": q["status"], "version": q["version"], "valid_until": q["valid_until"],
                            "decision_reason": q["decision_reason"], "demo": bool(d["demo"])})
        recommended = pick_best(quotes) if quotes else None
        ref_total = sum(qty * cat.items[i]["local_price"] for i, qty in totals.items() if i in cat.items)
        out = []
        for quote, det in zip(quotes, details):
            out.append({**det, **asdict(quote), "eligible": not quote.flags,
                        "recommended": quote is recommended,
                        "estimated_saving": round(ref_total - quote.landed_total, 2)})
        names = {i: (cat.items[i]["name"] if i in cat.items else {"en": i}) for i in totals}
        return {"basket": {"id": b["id"], "village": b["village"], "status": b["status"], "households": b["households"],
                           "totals": totals, "names": names, "units": {i: cat.items[i]["unit"] for i in totals if i in cat.items},
                           "chosen_distributor": b["chosen_distributor"], "cycle_id": b["cycle_id"]},
                "reference_total": round(ref_total, 2), "quotes": out,
                "recommended_distributor": recommended.distributor_id if recommended else None,
                "note": "Reference total = local shop price of the same basket. Recommended = existing rule: lowest landed cost among clean quotes."}

    def approve(self, actor: Actor, basket_id: int, distributor_id: str, reason: str = "") -> dict:
        self.need(actor, "admin", "collector")
        b = self._basket(basket_id)
        self.village_ok(actor, b["village"])
        if b["status"] != "quoting":
            raise PortalError(409, "This basket is not waiting for approval")
        cmp = self.comparison(actor, basket_id)
        chosen = next((q for q in cmp["quotes"] if q["distributor_id"] == distributor_id and q["status"] == "submitted"), None)
        if not chosen:
            raise PortalError(404, "No submitted quote from that distributor")
        if (distributor_id != cmp["recommended_distributor"] or not chosen["eligible"]) and not reason.strip():
            raise PortalError(400, "A reason is required to approve a seller that is not the recommended, eligible one")
        cat, prices = self.provider()
        totals, by_user = json.loads(b["totals_json"]), json.loads(b["by_user_json"])
        missing = [i for i in totals if i not in chosen["unit_prices"]]
        if missing:
            raise PortalError(409, "That quote does not cover: " + ", ".join(missing) + ". Reject it or ask for a new version.")
        bills, summary = split_bill(by_user, chosen["unit_prices"], cat, HUB_FEE_PCT, int(round(chosen["delivery_fee"])))
        quotes_for_cycle = [{k: q[k] for k in ("name", "items_cost", "delivery_fee", "landed_total", "flags")} for q in cmp["quotes"]]
        placeholder = sorted(i for i in totals if i in cat.items and str(cat.items[i].get("price_source", "")).startswith("price sheet"))
        cycle_id = self.store.save_cycle(b["village"], chosen["name"], totals, summary, quotes_for_cycle,
                                         {p: asdict(x) for p, x in bills.items()}, placeholder)
        self.db.execute("UPDATE cycles SET basket_id = ?, distributor_id = ? WHERE id = ?", (basket_id, distributor_id, cycle_id))
        self.db.execute("UPDATE distributor_quotes SET status = CASE WHEN id = ? THEN 'accepted' ELSE status END WHERE basket_id = ?",
                        (chosen["quote_id"], basket_id))
        self.db.execute("UPDATE baskets SET status='approved', chosen_distributor=?, approved_by=?, approved_at=?, approval_note=?, "
                        "cycle_id=? WHERE id=?", (distributor_id, actor.label(), time.time(), reason, cycle_id, basket_id))
        self.db.execute("UPDATE orders SET status='closed' WHERE village = ? AND status = 'locked'", (b["village"],))
        self.db.commit()
        self.acc.audit(actor, "basket.approve", "basket", basket_id, {"status": "quoting"},
                       {"status": "approved", "distributor": distributor_id, "quote": chosen["quote_id"], "cycle": cycle_id},
                       reason=reason)
        return {"cycle_id": cycle_id, "summary": summary}

    def reject(self, actor: Actor, basket_id: int, distributor_id: str, reason: str) -> None:
        self.need(actor, "admin", "collector")
        b = self._basket(basket_id)
        self.village_ok(actor, b["village"])
        if not (reason or "").strip():
            raise PortalError(400, "A reason is required to reject")
        if b["status"] != "quoting":
            raise PortalError(409, "This basket is not waiting for approval")
        q = self._latest_quote(basket_id, distributor_id)
        if not q or q["status"] != "submitted":
            raise PortalError(404, "No submitted quote from that distributor")
        self.db.execute("UPDATE distributor_quotes SET status='rejected', decision_reason=? WHERE id=?", (reason.strip(), q["id"]))
        self.db.commit()
        self.acc.audit(actor, "quote.reject", "quote", q["id"], {"status": "submitted"}, {"status": "rejected"}, reason=reason)

    # ------------------------------------------------------------ bills, payment, delivery
    def _cycle_for(self, actor: Actor, cycle_id: int) -> dict:
        row = self.db.execute("SELECT * FROM cycles WHERE id = ?", (cycle_id,)).fetchone()
        if not row:
            raise PortalError(404, "cycle not found")
        self.village_ok(actor, row["village"])
        return dict(row)

    def village_bills(self, actor: Actor, village: str) -> list[dict]:
        self.need(actor, "admin", "collector")
        self.village_ok(actor, village)
        out = []
        for c in self.db.execute("SELECT * FROM cycles WHERE village = ? ORDER BY id DESC LIMIT 20", (village,)):
            bills = []
            for b in self.store.bills_for_cycle(c["id"]):
                u = self.store.get_user(b["phone"])
                bills.append({"bill_id": b["id"], "phone": mask_phone(b["phone"]), "name": u.get("name") or "Household",
                              **{k: b[k] for k in ("local_cost", "wholesale_cost", "hub_fee", "delivery_share", "pay", "saved",
                                                    "paid", "payment_mode", "payment_choice", "collected")}})
            out.append({"cycle_id": c["id"], "closed_at": c["closed_at"], "distributor": c["chosen"],
                        "delivery_status": c["delivery_status"] or "pending", "summary": json.loads(c["summary_json"]),
                        "bills": bills})
        return out

    def _bill(self, cycle_id: int, bill_id: int) -> dict:
        row = self.db.execute("SELECT * FROM bills WHERE cycle_id = ? AND id = ?", (cycle_id, bill_id)).fetchone()
        if not row:
            raise PortalError(404, "bill not found")
        return dict(row)

    def mark_payment(self, actor: Actor, cycle_id: int, bill_id: int, paid: bool, mode: str) -> None:
        """The collector records money received by hand. No payment gateway or UPI verification is connected."""
        self.need(actor, "admin", "collector")
        self._cycle_for(actor, cycle_id)
        if mode not in ("upi", "cod"):
            raise PortalError(400, "mode must be upi or cod")
        row = self._bill(cycle_id, bill_id)
        self.db.execute("UPDATE bills SET paid = ?, payment_mode = ? WHERE id = ?", (int(paid), mode if paid else None, bill_id))
        self.db.commit()
        self.acc.audit(actor, "payment.record", "bill", f"{cycle_id}/{mask_phone(row['phone'])}", {"paid": bool(row["paid"])},
                       {"paid": paid, "mode": mode, "note": "recorded by hand; no payment gateway or UPI check is connected"})

    def mark_collected(self, actor: Actor, cycle_id: int, bill_id: int, collected: bool) -> None:
        self.need(actor, "admin", "collector")
        self._cycle_for(actor, cycle_id)
        row = self._bill(cycle_id, bill_id)
        self.db.execute("UPDATE bills SET collected = ? WHERE id = ?", (int(collected), bill_id))
        self.db.commit()
        self.acc.audit(actor, "collection.record", "bill", f"{cycle_id}/{mask_phone(row['phone'])}", None, {"collected": collected})

    def set_delivery(self, actor: Actor, cycle_id: int, status: str) -> None:
        self.need(actor, "admin", "collector")
        c = self._cycle_for(actor, cycle_id)
        if status not in DELIVERY_STATES:
            raise PortalError(400, "status must be " + ", ".join(DELIVERY_STATES))
        self.db.execute("UPDATE cycles SET delivery_status = ? WHERE id = ?", (status, cycle_id))
        self.db.commit()
        self.acc.audit(actor, "delivery.status", "cycle", cycle_id, {"status": c["delivery_status"]}, {"status": status})

    def set_payment_choice(self, phone: str, cycle_id: int, choice: str) -> None:
        if choice not in ("upi", "cod"):
            raise PortalError(400, "choice must be upi or cod")
        cur = self.db.execute("UPDATE bills SET payment_choice = ? WHERE cycle_id = ? AND phone = ? AND paid = 0",
                              (choice, cycle_id, phone))
        self.db.commit()
        if not cur.rowcount:
            raise PortalError(404, "no unpaid bill found")

    # ------------------------------------------------------------ household orders (collector view)
    def household_orders(self, actor: Actor, village: str) -> dict:
        self.need(actor, "admin", "collector")
        self.village_ok(actor, village)
        cat, _ = self.provider()
        rows = self.db.execute(
            "SELECT phone, item_id, SUM(qty) AS qty, unit, status FROM orders WHERE village = ? AND status IN ('open','locked') "
            "GROUP BY phone, item_id, unit, status ORDER BY phone", (village,)).fetchall()
        by: dict[str, dict] = {}
        for r in rows:
            h = by.setdefault(r["phone"], {"phone": mask_phone(r["phone"]), "name": self.store.get_user(r["phone"]).get("name") or "Household",
                                           "status": r["status"], "items": []})
            h["items"].append({"item_id": r["item_id"], "name": cat.items[r["item_id"]]["name"] if r["item_id"] in cat.items else {"en": r["item_id"]},
                               "qty": round(r["qty"], 3), "unit": r["unit"]})
        cancelled = self.db.execute(
            "SELECT COUNT(*) FROM events e JOIN users u ON u.phone = e.phone WHERE e.kind = 'order_cancelled' AND u.village = ?",
            (village,)).fetchone()[0]
        return {"households": list(by.values()), "cancelled_count": cancelled, "basket": self.open_basket(village)}

    # ------------------------------------------------------------ dashboards (all numbers come from the database)
    def _recent(self, limit=10, where="", args=()) -> list[dict]:
        rows = self.db.execute(f"SELECT ts, actor, action, entity, entity_id, reason FROM audit_logs {where} ORDER BY id DESC LIMIT ?",
                               (*args, limit)).fetchall()
        return [dict(r) for r in rows]

    def admin_stats(self) -> dict:
        q = lambda sql, *a: self.db.execute(sql, a).fetchone()[0]
        active_dists = [r[0] for r in self.db.execute("SELECT id FROM distributors WHERE active = 1")]
        pending_quotes = 0
        for b in self.db.execute("SELECT id, village FROM baskets WHERE status = 'quoting'"):
            for d in active_dists:
                serves = (q("SELECT service_villages FROM distributors WHERE id = ?", d) or "").split(",")
                if serves != [""] and b["village"] not in serves:
                    continue
                if not q("SELECT COUNT(*) FROM distributor_quotes WHERE basket_id = ? AND distributor_id = ? AND status = 'submitted'", b["id"], d):
                    pending_quotes += 1
        return {"households": q("SELECT COUNT(*) FROM users"), "villages": q("SELECT COUNT(*) FROM villages"),
                "distributors": q("SELECT COUNT(*) FROM distributors"), "collectors": q("SELECT COUNT(*) FROM accounts WHERE role = 'collector'"),
                "grocery_items": q("SELECT COUNT(*) FROM items WHERE COALESCE(active,1) = 1"),
                "active_village_orders": q("SELECT COUNT(DISTINCT phone) FROM orders WHERE status IN ('open','locked')"),
                "current_cycles": q("SELECT COUNT(*) FROM baskets WHERE status = 'quoting'"),
                "completed_cycles": q("SELECT COUNT(*) FROM cycles"),
                "total_order_value": q("SELECT COALESCE(SUM(pay),0) FROM bills"),
                "estimated_savings": q("SELECT COALESCE(SUM(saved),0) FROM bills"),
                "pending_quotes": pending_quotes,
                "pending_approvals": q("SELECT COUNT(DISTINCT basket_id) FROM distributor_quotes dq JOIN baskets b ON b.id = dq.basket_id "
                                       "WHERE b.status = 'quoting' AND dq.status = 'submitted'"),
                "recent": self._recent(10),
                "savings_by_village": [dict(r) for r in self.db.execute(
                    "SELECT c.village AS village, COALESCE(SUM(b.saved),0) AS saved, COALESCE(SUM(b.pay),0) AS value "
                    "FROM cycles c LEFT JOIN bills b ON b.cycle_id = c.id GROUP BY c.village")]}

    def distributor_stats(self, actor: Actor) -> dict:
        self.need(actor, "distributor")
        did = actor.distributor_id
        q = lambda sql, *a: self.db.execute(sql, a).fetchone()[0]
        reqs = self.quote_requests(actor)
        return {"profile": self.distributor(did),
                "listed_products": q("SELECT COUNT(*) FROM distributor_prices WHERE distributor_id = ?", did),
                "active_products": q("SELECT COUNT(*) FROM distributor_prices WHERE distributor_id = ? AND available = 1", did),
                "pending_requests": sum(1 for r in reqs if not r["my_quote"]),
                "submitted_quotes": q("SELECT COUNT(*) FROM distributor_quotes WHERE distributor_id = ? AND status = 'submitted'", did),
                "approved_orders": q("SELECT COUNT(*) FROM distributor_quotes WHERE distributor_id = ? AND status = 'accepted'", did),
                "recent": self._recent(8, "WHERE actor LIKE ? OR entity_id LIKE ?", (f"%{actor.username}%", f"{did}/%"))}

    def collector_stats(self, actor: Actor, village: str) -> dict:
        self.need(actor, "admin", "collector")
        self.village_ok(actor, village)
        q = lambda sql, *a: self.db.execute(sql, a).fetchone()[0]
        open_b = self.store.basket(village)
        cat, prices = self.provider()
        value = sum(qty * cat.items[i]["local_price"] for i, qty in open_b["totals"].items() if i in cat.items)
        cyc = self.db.execute("SELECT * FROM cycles WHERE village = ? ORDER BY id DESC LIMIT 1", (village,)).fetchone()
        paid = unpaid = 0
        if cyc:
            paid = q("SELECT COUNT(*) FROM bills WHERE cycle_id = ? AND paid = 1", cyc["id"])
            unpaid = q("SELECT COUNT(*) FROM bills WHERE cycle_id = ? AND paid = 0", cyc["id"])
        active_basket = self.active_basket(village)
        pending = 0
        if active_basket:
            pending = 1 if q("SELECT COUNT(*) FROM distributor_quotes WHERE basket_id = ? AND status = 'submitted'", active_basket["id"]) else 0
        return {"village": village, "households": q("SELECT COUNT(*) FROM users WHERE village = ?", village),
                "active_households": q("SELECT COUNT(DISTINCT phone) FROM orders WHERE village = ? AND status IN ('open','locked')", village),
                "ordered_households": open_b["households"], "items_requested": len(open_b["totals"]),
                "basket_value_shop_price": round(value, 2),
                "basket_status": "waiting for quotes" if active_basket else ("collecting orders" if open_b["totals"] else "empty"),
                "active_basket_id": active_basket["id"] if active_basket else None,
                "pending_approvals": pending,
                "payment": {"paid": paid, "unpaid": unpaid},
                "delivery_status": (cyc["delivery_status"] if cyc else None),
                "completed_cycles": q("SELECT COUNT(*) FROM cycles WHERE village = ?", village),
                "recent": self._recent(8, "WHERE entity_id LIKE ? OR action LIKE 'basket.%'", (f"%{village}%",))}
