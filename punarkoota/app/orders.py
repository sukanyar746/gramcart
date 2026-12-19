"""Customer orders, payments (COD + Razorpay UPI), delivery tracking and finance numbers.

Everything is stored in SQLite and every amount is calculated on the server. The browser never sends a price.

Order status (one line per change is kept in order_events):
  placed -> confirmed (basket closed) -> processing (distributor approved) -> ready (distributor) ->
  assigned (collector) -> out_for_delivery -> delivered      (or cancelled)

Payments: a payment is only 'success' when (a) the collector records cash after delivery (COD), or (b) the backend
verifies a Razorpay payment (HMAC signature + the gateway says 'captured' + amount matches). A screenshot or the
customer's word never marks anything paid.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import re
import math
import os
import time
import urllib.error
import urllib.request
from base64 import b64encode
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from .accounts import Actor, PortalError
from .marketplace import mask_phone
from .pricing import money

SCHEMA = """
CREATE TABLE IF NOT EXISTS customer_orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT, phone TEXT NOT NULL, village TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'placed',
    payment_method TEXT, payment_status TEXT NOT NULL DEFAULT 'unpaid', items_json TEXT NOT NULL,
    est_total REAL, final_total REAL, basket_id INTEGER, cycle_id INTEGER, bill_id INTEGER, collector_id INTEGER,
    address TEXT, lat REAL, lng REAL, last_key TEXT, last_key_ts REAL,
    created_at REAL, updated_at REAL, delivered_at REAL, cancelled_reason TEXT);
CREATE TABLE IF NOT EXISTS order_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER, status TEXT, actor TEXT, note TEXT, ts REAL);
CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER NOT NULL, method TEXT NOT NULL, amount REAL NOT NULL,
    status TEXT NOT NULL, provider TEXT, provider_order_id TEXT, provider_payment_id TEXT, collected_by INTEGER,
    created_at REAL, updated_at REAL, paid_at REAL, detail TEXT);
CREATE UNIQUE INDEX IF NOT EXISTS ux_payment_provider_id ON payments(provider_payment_id) WHERE provider_payment_id IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS ux_payment_provider_order ON payments(provider_order_id) WHERE provider_order_id IS NOT NULL;
CREATE TABLE IF NOT EXISTS customer_profiles (phone TEXT PRIMARY KEY, address TEXT, lat REAL, lng REAL, updated_at REAL);
CREATE TABLE IF NOT EXISTS collector_location (
    account_id INTEGER PRIMARY KEY, lat REAL, lng REAL, accuracy REAL, ts REAL);
"""
STATUSES = ("placed", "confirmed", "processing", "ready", "assigned", "out_for_delivery", "delivered", "cancelled")
LIVE = ("assigned", "out_for_delivery")
STALE_SECONDS = 300


# --------------------------------------------------------------------------- Razorpay (read keys from the environment)
class Gateway:
    """Thin Razorpay client. Keys come from environment variables and are never written to code, logs or the database:
    RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET, RAZORPAY_WEBHOOK_SECRET. `http` can be replaced in tests (no real money)."""

    API = "https://api.razorpay.com/v1"

    def __init__(self, http=None):
        self.http = http or self._http

    @property
    def key_id(self) -> str:
        return os.environ.get("RAZORPAY_KEY_ID", "")

    @property
    def secret(self) -> str:
        return os.environ.get("RAZORPAY_KEY_SECRET", "")

    @property
    def webhook_secret(self) -> str:
        return os.environ.get("RAZORPAY_WEBHOOK_SECRET", "")

    @property
    def enabled(self) -> bool:
        return bool(self.key_id and self.secret)

    def _http(self, method: str, path: str, body: dict | None = None) -> dict:
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.API + path, data=data, method=method, headers={
            "Content-Type": "application/json",
            "Authorization": "Basic " + b64encode(f"{self.key_id}:{self.secret}".encode()).decode()})
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            raise PortalError(502, f"Payment gateway refused the request ({e.code})")
        except (urllib.error.URLError, TimeoutError, OSError):
            raise PortalError(502, "Could not reach the payment gateway. Nothing was charged; try again.")

    def create_order(self, amount_paise: int, receipt: str, notes: dict) -> dict:
        return self.http("POST", "/orders", {"amount": amount_paise, "currency": "INR", "receipt": receipt, "notes": notes})

    def fetch_payment(self, payment_id: str) -> dict:
        return self.http("GET", f"/payments/{payment_id}", None)

    def verify_checkout_signature(self, order_id: str, payment_id: str, signature: str) -> bool:
        expected = hmac.new(self.secret.encode(), f"{order_id}|{payment_id}".encode(), hashlib.sha256).hexdigest()
        return bool(signature) and hmac.compare_digest(expected, str(signature))

    def verify_webhook(self, raw: bytes, signature: str) -> bool:
        if not self.webhook_secret:
            return False
        expected = hmac.new(self.webhook_secret.encode(), raw, hashlib.sha256).hexdigest()
        return bool(signature) and hmac.compare_digest(expected, str(signature))


def _tz() -> timezone:
    return timezone(timedelta(minutes=int(os.environ.get("PK_TZ_OFFSET_MIN", "330"))))


def day_bounds(day: str) -> tuple[float, float]:
    try:
        d = datetime.strptime(day, "%Y-%m-%d").replace(tzinfo=_tz())
    except (ValueError, TypeError):
        raise PortalError(400, "Dates must look like 2026-12-31")
    return d.timestamp(), (d + timedelta(days=1)).timestamp()


def haversine_km(a, b, c, d) -> float:
    p = math.pi / 180
    x = math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2
    return 12742 * math.asin(math.sqrt(x))


class Orders:
    def __init__(self, store, acc, market, provider, gateway: Gateway | None = None):
        self.store, self.acc, self.market, self.provider = store, acc, market, provider
        self.db = store.db
        self.gateway = gateway or Gateway()
        self.qr = False          # the server sets this when the team's UPI QR image is present
        self.db.executescript(SCHEMA)
        self.db.commit()

    # ------------------------------------------------------------------ helpers
    def _row(self, order_id: int) -> dict:
        r = self.db.execute("SELECT * FROM customer_orders WHERE id = ?", (order_id,)).fetchone()
        if not r:
            raise PortalError(404, "order not found")
        return dict(r)

    def _event(self, order_id: int, status: str, actor, note: str = "") -> None:
        who = actor.label() if isinstance(actor, Actor) else (actor or "system")
        self.db.execute("INSERT INTO order_events (order_id, status, actor, note, ts) VALUES (?,?,?,?,?)",
                        (order_id, status, who, note, time.time()))

    def _set_status(self, o: dict, status: str, actor, note: str = "", **extra) -> None:
        sets = ["status = ?", "updated_at = ?"] + [f"{k} = ?" for k in extra]
        self.db.execute(f"UPDATE customer_orders SET {', '.join(sets)} WHERE id = ?",
                        [status, time.time(), *extra.values(), o["id"]])
        self._event(o["id"], status, actor, note)
        self.db.commit()
        self.acc.audit(actor if isinstance(actor, Actor) else None, "order.status", "order", o["id"],
                       {"status": o["status"]}, {"status": status}, reason=note)

    def _estimate(self, order: dict) -> float:
        cat, prices = self.provider()
        total = Decimal(0)
        for vid, v in order.items():
            if vid in prices.varieties:
                total += prices.cost(vid, v["qty"]).group
        return float(total)

    def _lines(self, o: dict, lang: str = "en") -> list[dict]:
        cat, prices = self.provider()
        out = []
        for vid, v in json.loads(o["items_json"]).items():
            known = vid in prices.varieties
            c = prices.cost(vid, v["qty"]) if known else None
            out.append({"item_id": vid, "name": cat.name(vid, lang) if vid in cat.items else vid, "qty": v["qty"],
                        "unit": v["unit"], "image": f"/api/image/{vid}",
                        "line_total": float(c.group) if c else None,
                        "unit_price": float(prices.varieties[vid]["shop_avg"]) if known else None})
        return out

    # ------------------------------------------------------------------ placing
    def profile(self, phone: str) -> dict:
        r = self.db.execute("SELECT * FROM customer_profiles WHERE phone = ?", (phone,)).fetchone()
        return dict(r) if r else {"phone": phone, "address": "", "lat": None, "lng": None}

    def set_profile(self, actor: Actor, address: str, lat, lng) -> dict:
        if actor.role != "villager":
            raise PortalError(403, "Only customers set a delivery location")
        address = str(address or "").strip()[:300]
        lat, lng = self._coords(lat, lng)
        self.db.execute("INSERT INTO customer_profiles (phone, address, lat, lng, updated_at) VALUES (?,?,?,?,?) "
                        "ON CONFLICT(phone) DO UPDATE SET address=excluded.address, lat=excluded.lat, lng=excluded.lng, "
                        "updated_at=excluded.updated_at", (actor.phone, address, lat, lng, time.time()))
        self.db.execute("UPDATE customer_orders SET address=?, lat=?, lng=? WHERE phone=? AND status NOT IN ('delivered','cancelled')",
                        (address, lat, lng, actor.phone))
        self.db.commit()
        return self.profile(actor.phone)

    @staticmethod
    def _coords(lat, lng):
        if lat in (None, "") and lng in (None, ""):
            return None, None
        try:
            lat, lng = float(lat), float(lng)
        except (TypeError, ValueError):
            raise PortalError(400, "Location must be numbers")
        if not (-90 <= lat <= 90 and -180 <= lng <= 180):
            raise PortalError(400, "Location is outside the valid range")
        return lat, lng

    def place(self, actor: Actor, order: dict, method: str) -> dict:
        """Create (or extend) the villager's open order. Returns {'order': ..., 'duplicate': bool}.
        A second identical submission within 60 seconds is ignored, so a double tap never orders twice."""
        if method not in ("cod", "upi"):
            raise PortalError(400, "payment method must be cod or upi")
        if method == "upi" and not (self.gateway.enabled or self.qr):
            raise PortalError(503, "UPI payment is not configured on this server")
        village = actor.village
        key = hashlib.sha256(json.dumps([order, method], sort_keys=True).encode()).hexdigest()
        cur = self.db.execute("SELECT * FROM customer_orders WHERE phone=? AND village=? AND status='placed'",
                              (actor.phone, village)).fetchone()
        now = time.time()
        if cur and cur["last_key"] == key and now - (cur["last_key_ts"] or 0) < 60:
            return {"order": self.view(actor, cur["id"]), "duplicate": True}
        prof = self.profile(actor.phone)
        if cur:
            merged = json.loads(cur["items_json"])
            for vid, v in order.items():
                old = merged.get(vid)
                merged[vid] = {"qty": round(v["qty"] + (old["qty"] if old else 0), 3), "unit": v["unit"]}
            self.db.execute("UPDATE customer_orders SET items_json=?, est_total=?, payment_method=?, last_key=?, last_key_ts=?, "
                            "updated_at=? WHERE id=?", (json.dumps(merged), self._estimate(merged), method, key, now, now, cur["id"]))
            self._event(cur["id"], "placed", actor, "items added to the open order; payment " + method)
            oid = cur["id"]
        else:
            c = self.db.execute(
                "INSERT INTO customer_orders (phone, village, status, payment_method, items_json, est_total, address, lat, lng, "
                "last_key, last_key_ts, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (actor.phone, village, "placed", method, json.dumps(order), self._estimate(order), prof["address"], prof["lat"],
                 prof["lng"], key, now, now, now))
            oid = c.lastrowid
            self._event(oid, "placed", actor, "payment " + method)
        self.db.commit()
        self.acc.audit(actor, "order.place", "order", oid, None, {"method": method, "items": len(order)})
        return {"order": self.view(actor, oid), "duplicate": False}

    def cancel(self, actor: Actor, order_id: int, reason: str = "") -> dict:
        o = self._row(order_id)
        if actor.role == "villager":
            if o["phone"] != actor.phone:
                raise PortalError(404, "order not found")
            if o["status"] != "placed":
                raise PortalError(409, "This order is already with the village basket and can no longer be cancelled here. "
                                       "Ask the delivery partner.")
            self.store.cancel_orders(actor.phone)
        elif actor.role in ("admin", "collector"):
            self._scope(actor, o)
            if not reason.strip():
                raise PortalError(400, "A reason is required")
        else:
            raise PortalError(403, "You do not have permission for this")
        if o["status"] in ("delivered", "cancelled"):
            raise PortalError(409, f"The order is already {o['status']}")
        self._set_status(o, "cancelled", actor, reason or "cancelled by customer", cancelled_reason=reason or "cancelled by customer")
        return self.view(actor, order_id)

    # ------------------------------------------------------------------ system hooks (basket flow)
    def on_basket_closed(self, village: str, basket_id: int) -> None:
        for o in self.db.execute("SELECT * FROM customer_orders WHERE village=? AND status='placed'", (village,)).fetchall():
            self._set_status(dict(o), "confirmed", "system", "village basket closed", basket_id=basket_id)

    def on_approved(self, basket_id: int) -> None:
        b = self.db.execute("SELECT cycle_id FROM baskets WHERE id=?", (basket_id,)).fetchone()
        if not b or not b["cycle_id"]:
            return
        cid = b["cycle_id"]
        for o in self.db.execute("SELECT * FROM customer_orders WHERE basket_id=? AND status='confirmed'", (basket_id,)).fetchall():
            bill = self.db.execute("SELECT * FROM bills WHERE cycle_id=? AND phone=?", (cid, o["phone"])).fetchone()
            self._set_status(dict(o), "processing", "system", "seller approved", cycle_id=cid,
                             bill_id=bill["id"] if bill else None, final_total=float(bill["pay"]) if bill else None)

    def on_cycle_delivery(self, actor: Actor, cycle_id: int, status: str) -> None:
        """The older 'delivery' buttons (pending/dispatched/delivered) move every order of the cycle together."""
        target = {"dispatched": "out_for_delivery", "delivered": "delivered"}.get(status)
        if not target:
            return
        for o in self.db.execute("SELECT * FROM customer_orders WHERE cycle_id=? AND status NOT IN ('delivered','cancelled')",
                                 (cycle_id,)).fetchall():
            o = dict(o)
            extra = {}
            if actor.role == "collector" and not o["collector_id"]:
                extra["collector_id"] = actor.id
            if target == "delivered":
                extra["delivered_at"] = time.time()
            self._set_status(o, target, actor, "set from the delivery panel", **extra)

    # ------------------------------------------------------------------ roles and status changes
    def _scope(self, actor: Actor, o: dict) -> None:
        if actor.role == "admin":
            return
        if actor.role == "collector" and o["village"] in actor.villages:
            return
        if actor.role == "distributor" and o["cycle_id"]:
            c = self.db.execute("SELECT distributor_id FROM cycles WHERE id=?", (o["cycle_id"],)).fetchone()
            if c and c["distributor_id"] == actor.distributor_id:
                return
        if actor.role == "villager" and o["phone"] == actor.phone:
            return
        raise PortalError(404, "order not found")

    def set_status(self, actor: Actor, order_id: int, status: str, note: str = "") -> dict:
        o = self._row(order_id)
        self._scope(actor, o)
        if actor.role == "villager":
            raise PortalError(403, "You do not have permission for this")
        if status not in STATUSES or status in ("placed", "confirmed", "processing", "cancelled"):
            raise PortalError(400, "status must be ready, assigned, out_for_delivery or delivered")
        if status == "ready" and actor.role not in ("distributor", "admin"):
            raise PortalError(403, "Only the seller marks an order ready")
        if status != "ready" and actor.role not in ("collector", "admin"):
            raise PortalError(403, "Only the delivery partner moves an order through delivery")
        order_of = {"ready": 3, "assigned": 4, "out_for_delivery": 5, "delivered": 6}
        cur = STATUSES.index(o["status"])
        if o["status"] == "cancelled" or cur < 2:
            raise PortalError(409, f"An order that is {o['status']} cannot move to {status} yet")
        if order_of[status] != cur + 1 and not (status == "out_for_delivery" and o["status"] == "ready"):
            raise PortalError(409, f"An order that is {o['status']} cannot move to {status}")
        extra = {}
        if status in ("assigned", "out_for_delivery") and actor.role == "collector":
            if o["collector_id"] not in (None, actor.id):
                raise PortalError(409, "Another delivery partner already took this order")
            extra["collector_id"] = actor.id
        if status == "delivered":
            if o["collector_id"] is None and actor.role == "collector":
                extra["collector_id"] = actor.id
            extra["delivered_at"] = time.time()
        self._set_status(o, status, actor, note, **extra)
        return self.view(actor, order_id)

    # ------------------------------------------------------------------ payments
    def _payment_sync(self, o: dict, method: str, collected: bool = False) -> None:
        if o["bill_id"]:
            self.db.execute("UPDATE bills SET paid=1, payment_mode=?, collected=? WHERE id=?",
                            (method, 1 if (collected or method == "cod") else 0, o["bill_id"]))

    def cod_collected(self, actor: Actor, order_id: int) -> dict:
        """The collector records cash received after delivery."""
        o = self._row(order_id)
        if actor.role not in ("collector", "admin"):
            raise PortalError(403, "Only the delivery partner records cash")
        self._scope(actor, o)
        if o["payment_method"] != "cod":
            raise PortalError(409, "This order is paid by UPI, not cash")
        if o["status"] != "delivered":
            raise PortalError(409, "Record the cash only after the order is delivered")
        if o["payment_status"] == "paid":
            raise PortalError(409, "Cash for this order is already recorded")
        amount = o["final_total"] if o["final_total"] is not None else o["est_total"]
        now = time.time()
        self.db.execute("INSERT INTO payments (order_id, method, amount, status, provider, collected_by, created_at, updated_at, "
                        "paid_at, detail) VALUES (?,?,?,?,?,?,?,?,?,?)",
                        (order_id, "cod", amount, "success", "collector", actor.id, now, now, now, "cash collected on delivery"))
        self.db.execute("UPDATE customer_orders SET payment_status='paid', updated_at=? WHERE id=?", (now, order_id))
        self._payment_sync(o, "cod", True)
        self._event(order_id, "payment", actor, f"cash Rs {amount:g} collected")
        self.db.commit()
        self.acc.audit(actor, "payment.cod_collected", "order", order_id, {"payment_status": o["payment_status"]},
                       {"payment_status": "paid", "amount": amount})
        return self.view(actor, order_id)

    def upi_reference(self, actor: Actor, order_id: int, ref: str) -> dict:
        """The customer scanned the QR and types the UPI reference (UTR) from their app. It is stored on the order timeline so
        staff can match it with the bank statement. It does NOT mark anything paid: only the gateway verification can do that."""
        o = self._row(order_id)
        if actor.role != "villager" or o["phone"] != actor.phone:
            raise PortalError(404, "order not found")
        if o["payment_method"] != "upi" or o["status"] == "cancelled" or o["payment_status"] == "paid":
            raise PortalError(409, "This order does not need a UPI payment")
        ref = re.sub(r"\s+", "", ref or "")
        if not re.fullmatch(r"[A-Za-z0-9]{8,30}", ref):
            raise PortalError(400, "Type the UPI reference number shown in your payment app (8 to 30 letters or digits)")
        self._event(order_id, "payment", actor, f"Customer says UPI paid, reference {ref}. Not verified yet.")
        return {"ok": True, "verified": False}

    def upi_create(self, actor: Actor, order_id: int) -> dict:
        o = self._row(order_id)
        if actor.role != "villager" or o["phone"] != actor.phone:
            raise PortalError(404, "order not found")
        if not self.gateway.enabled:
            raise PortalError(503, "UPI payment is not configured on this server")
        if o["status"] == "cancelled":
            raise PortalError(409, "This order was cancelled")
        if o["payment_status"] == "paid":
            raise PortalError(409, "This order is already paid")
        if o["final_total"] is None:
            raise PortalError(409, "The final bill is not ready yet. UPI opens after the seller is approved.")
        pend = self.db.execute("SELECT * FROM payments WHERE order_id=? AND method='upi' AND status='pending' "
                               "ORDER BY id DESC LIMIT 1", (order_id,)).fetchone()
        if pend and abs(pend["amount"] - o["final_total"]) < 0.005:
            pid, rzp_order = pend["id"], pend["provider_order_id"]
        else:
            paise = int(round(Decimal(str(o["final_total"])) * 100))
            res = self.gateway.create_order(paise, f"pk{order_id}", {"order_id": str(order_id)})
            rzp_order = res.get("id")
            if not rzp_order:
                raise PortalError(502, "The payment gateway did not return an order")
            now = time.time()
            c = self.db.execute("INSERT INTO payments (order_id, method, amount, status, provider, provider_order_id, created_at, "
                                "updated_at) VALUES (?,?,?,?,?,?,?,?)",
                                (order_id, "upi", o["final_total"], "pending", "razorpay", rzp_order, now, now))
            pid = c.lastrowid
            self.db.execute("UPDATE customer_orders SET payment_status='pending', payment_method='upi' WHERE id=?", (order_id,))
            self._event(order_id, "payment", actor, "UPI payment started")
            self.db.commit()
        return {"key_id": self.gateway.key_id, "razorpay_order_id": rzp_order, "amount_paise": int(round(o["final_total"] * 100)),
                "currency": "INR", "payment_id": pid, "name": "PunarKoota"}

    def _settle(self, pay: dict, ok: bool, provider_payment_id: str | None, detail: str, actor=None) -> None:
        now = time.time()
        o = self._row(pay["order_id"])
        if pay["status"] == "success":
            return
        if ok:
            try:
                self.db.execute("UPDATE payments SET status='success', provider_payment_id=?, paid_at=?, updated_at=?, detail=? WHERE id=?",
                                (provider_payment_id, now, now, detail, pay["id"]))
            except Exception:                                   # same gateway payment id already used elsewhere
                raise PortalError(409, "This payment id was already used")
            self.db.execute("UPDATE customer_orders SET payment_status='paid', payment_method='upi', updated_at=? WHERE id=?",
                            (now, o["id"]))
            self._payment_sync(o, "upi")
            self._event(o["id"], "payment", actor or "gateway", "UPI payment verified")
        else:
            self.db.execute("UPDATE payments SET status='failed', provider_payment_id=COALESCE(provider_payment_id, ?), "
                            "updated_at=?, detail=? WHERE id=?", (provider_payment_id, now, detail, pay["id"]))
            if o["payment_status"] != "paid":
                self.db.execute("UPDATE customer_orders SET payment_status='failed', updated_at=? WHERE id=?", (now, o["id"]))
            self._event(o["id"], "payment", actor or "gateway", "UPI payment failed: " + detail)
        self.db.commit()
        self.acc.audit(actor if isinstance(actor, Actor) else None, "payment.upi", "order", o["id"], {"status": pay["status"]},
                       {"status": "success" if ok else "failed", "detail": detail})

    def upi_verify(self, actor: Actor, order_id: int, rzp_order_id: str, rzp_payment_id: str, signature: str) -> dict:
        """Called by the browser after checkout. The browser's word is not enough: the signature must match AND the
        gateway itself must report the payment as captured for the right amount."""
        o = self._row(order_id)
        if actor.role != "villager" or o["phone"] != actor.phone:
            raise PortalError(404, "order not found")
        pay = self.db.execute("SELECT * FROM payments WHERE order_id=? AND provider_order_id=?", (order_id, rzp_order_id)).fetchone()
        if not pay:
            raise PortalError(404, "No UPI payment was started for this order")
        pay = dict(pay)
        if pay["status"] == "success":
            return {"status": "success", "order": self.view(actor, order_id)}
        if not self.gateway.verify_checkout_signature(rzp_order_id, rzp_payment_id, signature):
            self._settle(pay, False, None, "signature mismatch", actor)
            return {"status": "failed", "order": self.view(actor, order_id)}
        info = self.gateway.fetch_payment(rzp_payment_id)
        want = int(round(Decimal(str(pay["amount"])) * 100))
        if info.get("order_id") != rzp_order_id or int(info.get("amount", -1)) != want:
            self._settle(pay, False, None, "gateway amount or order mismatch", actor)
            return {"status": "failed", "order": self.view(actor, order_id)}
        st = info.get("status")
        if st == "captured":
            self._settle(pay, True, rzp_payment_id, "captured", actor)
            return {"status": "success", "order": self.view(actor, order_id)}
        if st == "failed":
            self._settle(pay, False, rzp_payment_id, "gateway reported failed", actor)
            return {"status": "failed", "order": self.view(actor, order_id)}
        return {"status": "pending", "order": self.view(actor, order_id)}   # authorized/created: wait for the webhook

    def webhook(self, raw: bytes, signature: str) -> dict:
        if not self.gateway.verify_webhook(raw, signature):
            raise PortalError(400, "bad signature")
        evt = json.loads(raw.decode() or "{}")
        ent = ((evt.get("payload") or {}).get("payment") or {}).get("entity") or {}
        rzp_order, rzp_pay = ent.get("order_id"), ent.get("id")
        pay = self.db.execute("SELECT * FROM payments WHERE provider_order_id=?", (rzp_order,)).fetchone()
        if not pay:
            return {"ok": True, "ignored": "unknown order"}
        pay = dict(pay)
        want = int(round(Decimal(str(pay["amount"])) * 100))
        if evt.get("event") == "payment.captured" and int(ent.get("amount", -1)) == want:
            self._settle(pay, True, rzp_pay, "webhook: captured")
        elif evt.get("event") == "payment.failed":
            self._settle(pay, False, rzp_pay, "webhook: failed")
        return {"ok": True}

    # ------------------------------------------------------------------ views
    def view(self, actor: Actor, order_id: int, lang: str = "en") -> dict:
        o = self._row(order_id)
        if not (actor.role == "distributor" and o["cycle_id"] is None and o["status"] in ("placed", "confirmed")):
            self._scope(actor, o)          # (a distributor may look at new demand, without the household's identity)
        user = self.store.get_user(o["phone"])
        ev = [dict(r) for r in self.db.execute("SELECT status, actor, note, ts FROM order_events WHERE order_id=? ORDER BY id", (order_id,))]
        pays = [dict(r) for r in self.db.execute(
            "SELECT id, method, amount, status, provider_payment_id, paid_at, created_at FROM payments WHERE order_id=? ORDER BY id",
            (order_id,))]
        collector = None
        if o["collector_id"]:
            a = self.db.execute("SELECT display_name AS name, username FROM accounts WHERE id=?", (o["collector_id"],)).fetchone()
            collector = (a["name"] or a["username"]) if a else None
        out = {"id": o["id"], "status": o["status"], "village": o["village"], "created_at": o["created_at"],
               "payment_method": o["payment_method"], "payment_status": o["payment_status"],
               "est_total": o["est_total"], "final_total": o["final_total"], "address": o["address"],
               "lat": o["lat"], "lng": o["lng"], "collector": collector, "cycle_id": o["cycle_id"],
               "delivered_at": o["delivered_at"], "cancelled_reason": o["cancelled_reason"],
               "lines": self._lines(o, lang), "events": ev, "payments": pays}
        if actor.role == "villager":
            out["can_cancel"] = o["status"] == "placed"
            out["can_pay_upi"] = (o["payment_method"] == "upi" and o["payment_status"] != "paid" and o["final_total"] is not None
                                  and o["status"] != "cancelled" and self.gateway.enabled)
            # no payment gateway: the team's own UPI QR is shown instead. It can never mark an order paid by itself.
            out["can_show_qr"] = (o["payment_method"] == "upi" and o["payment_status"] != "paid" and o["status"] != "cancelled"
                                  and not self.gateway.enabled and self.qr)
        else:
            out["customer"] = user.get("name") or ""
            out["phone"] = mask_phone(o["phone"]) if actor.role != "admin" else o["phone"]
            out["basket_id"] = o["basket_id"]
            if actor.role == "distributor":          # a distributor needs the goods, not the household's identity
                out.update(customer="Household", phone="", address="", lat=None, lng=None, collector="")
        return out

    def mine(self, actor: Actor, lang: str = "en") -> list[dict]:
        ids = [r[0] for r in self.db.execute("SELECT id FROM customer_orders WHERE phone=? ORDER BY id DESC", (actor.phone,))]
        return [self.view(actor, i, lang) for i in ids]

    def reorder(self, actor: Actor, order_id: int) -> dict:
        """Put an earlier order's items into a fresh chat basket. Returns the items so the chat can show them."""
        o = self._row(order_id)
        if o["phone"] != actor.phone:
            raise PortalError(404, "order not found")
        cat, prices = self.provider()
        items = {v: i for v, i in json.loads(o["items_json"]).items() if v in prices.varieties}
        if not items:
            raise PortalError(409, "None of those items are on the menu any more")
        return {"items": items}

    def list_for(self, actor: Actor, status: str | None = None, limit: int = 200) -> list[dict]:
        if actor.role == "villager":
            return self.mine(actor)
        where, args = [], []
        if status:
            where.append("status = ?")
            args.append(status)
        if actor.role == "collector":
            if not actor.villages:
                return []
            where.append(f"village IN ({','.join('?' * len(actor.villages))})")
            args += list(actor.villages)
        elif actor.role == "distributor":
            # own won orders, plus new orders still waiting for a quote (so a distributor sees demand as soon as it exists)
            where.append("(cycle_id IN (SELECT id FROM cycles WHERE distributor_id = ?) OR (cycle_id IS NULL AND status IN ('placed','confirmed')))")
            args.append(actor.distributor_id)
        sql = "SELECT id FROM customer_orders" + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY id DESC LIMIT ?"
        return [self.view(actor, r[0]) for r in self.db.execute(sql, args + [limit])]

    # ------------------------------------------------------------------ live tracking
    def post_location(self, actor: Actor, lat, lng, accuracy=None) -> dict:
        if actor.role != "collector":
            raise PortalError(403, "Only delivery partners share a live location")
        lat, lng = self._coords(lat, lng)
        if lat is None:
            raise PortalError(400, "lat and lng are required")
        active = self.db.execute("SELECT COUNT(*) FROM customer_orders WHERE collector_id=? AND status='out_for_delivery'",
                                 (actor.id,)).fetchone()[0]
        if not active:
            raise PortalError(409, "Location is shared only while a delivery is out for delivery")
        self.db.execute("INSERT INTO collector_location (account_id, lat, lng, accuracy, ts) VALUES (?,?,?,?,?) "
                        "ON CONFLICT(account_id) DO UPDATE SET lat=excluded.lat, lng=excluded.lng, accuracy=excluded.accuracy, ts=excluded.ts",
                        (actor.id, lat, lng, accuracy, time.time()))
        self.db.commit()
        return {"ok": True}

    def _collector_point(self, o: dict) -> dict | None:
        if o["status"] != "out_for_delivery" or not o["collector_id"]:
            return None
        r = self.db.execute("SELECT lat, lng, ts FROM collector_location WHERE account_id=?", (o["collector_id"],)).fetchone()
        if not r or time.time() - r["ts"] > STALE_SECONDS:
            return None
        return {"lat": r["lat"], "lng": r["lng"], "ts": r["ts"]}

    def track(self, actor: Actor, order_id: int) -> dict:
        o = self._row(order_id)
        self._scope(actor, o)
        pt = self._collector_point(o)
        eta = None
        if pt and o["lat"] is not None:
            eta = round(haversine_km(pt["lat"], pt["lng"], o["lat"], o["lng"]) / 20 * 60)   # 20 km/h straight-line guess
        v = self.view(actor, order_id)
        return {"id": o["id"], "status": o["status"], "collector": v["collector"], "destination":
                {"lat": o["lat"], "lng": o["lng"], "address": o["address"]}, "collector_location": pt,
                "eta_minutes_estimate": eta, "tracking_active": pt is not None, "events": v["events"]}

    def deliveries(self, actor: Actor) -> list[dict]:
        """Collector work list: orders in the collector's villages that are ready, assigned or out for delivery."""
        if actor.role not in ("collector", "admin"):
            raise PortalError(403, "You do not have permission for this")
        out = []
        for o in self.list_for(actor):
            if o["status"] in ("ready", "assigned", "out_for_delivery") and (
                    actor.role == "admin" or o["status"] == "ready" or o.get("collector") in (None, actor.name or actor.username)):
                out.append(o)
        return out

    def monitor(self, actor: Actor) -> dict:
        """Admin and distributor: every order that is out for delivery with the collector's last known point."""
        if actor.role not in ("admin", "distributor"):
            raise PortalError(403, "You do not have permission for this")
        rows = []
        for o in self.list_for(actor, status="out_for_delivery"):
            raw = self._row(o["id"])
            rows.append({"id": o["id"], "village": o["village"], "collector": o["collector"], "destination":
                         {"lat": o["lat"], "lng": o["lng"], "address": o["address"]},
                         "collector_location": self._collector_point(raw), "customer": o.get("customer")})
        return {"deliveries": rows}

    # ------------------------------------------------------------------ finance
    def finance(self, actor: Actor, day_from: str | None = None, day_to: str | None = None, method: str | None = None,
                status: str | None = None, village: str | None = None) -> dict:
        """All numbers come from customer_orders and payments. Definitions (also shown in the UI):
        gross sales = final bill of DELIVERED orders; collections = SUCCESSFUL payments (cash recorded by collector, or UPI
        verified by the backend); pending = bills not yet paid on non-cancelled orders; platform revenue = hub fee on the bills of
        delivered orders; distributor earnings = accepted quote (items + delivery) of cycles whose orders were all delivered.
        One order is never counted twice: each order has one bill, each payment row belongs to one order."""
        if actor.role not in ("admin", "distributor", "collector"):
            raise PortalError(403, "You do not have permission for this")
        today = datetime.now(_tz()).strftime("%Y-%m-%d")
        day_to = day_to or today
        day_from = day_from or day_to[:8] + "01"
        lo, hi = day_bounds(day_from)[0], day_bounds(day_to)[1]
        if hi <= lo or (hi - lo) > 400 * 86400:
            raise PortalError(400, "Choose a valid date range of at most 400 days")
        scope_sql, scope_args = "", []
        if actor.role == "collector":
            if not actor.villages:
                scope_sql = " AND 1=0"
            else:
                scope_sql = f" AND o.village IN ({','.join('?' * len(actor.villages))})"
                scope_args = list(actor.villages)
        elif actor.role == "distributor":
            scope_sql, scope_args = " AND o.cycle_id IN (SELECT id FROM cycles WHERE distributor_id = ?)", [actor.distributor_id]
        if village and actor.role == "admin":
            scope_sql += " AND o.village = ?"
            scope_args.append(village)

        def amt(o):
            return o["final_total"] if o["final_total"] is not None else (o["est_total"] or 0)

        orders = [dict(r) for r in self.db.execute(
            "SELECT o.*, b.hub_fee AS hub_fee FROM customer_orders o LEFT JOIN bills b ON b.id = o.bill_id WHERE 1=1" + scope_sql,
            scope_args)]
        in_range = lambda ts: ts is not None and lo <= ts < hi
        placed = [o for o in orders if in_range(o["created_at"])]
        delivered = [o for o in orders if o["status"] == "delivered" and in_range(o["delivered_at"])]
        cancelled = [o for o in placed if o["status"] == "cancelled"]
        by_id = {o["id"]: o for o in orders}
        pays = [dict(r) for r in self.db.execute("SELECT * FROM payments WHERE status = 'success'")]
        pays = [p for p in pays if p["order_id"] in by_id and in_range(p["paid_at"])]
        if method:
            pays = [p for p in pays if p["method"] == method]
        cash = sum(p["amount"] for p in pays if p["method"] == "cod")
        upi = sum(p["amount"] for p in pays if p["method"] == "upi")
        pending = [o for o in orders if o["status"] != "cancelled" and o["payment_status"] != "paid" and in_range(o["created_at"])]
        if status:
            delivered = [o for o in delivered if o["status"] == status]
            placed = [o for o in placed if o["status"] == status]
        gross = sum(amt(o) for o in delivered)
        # daily series
        days, d = [], datetime.strptime(day_from, "%Y-%m-%d")
        end = datetime.strptime(day_to, "%Y-%m-%d")
        while d <= end:
            days.append(d.strftime("%Y-%m-%d"))
            d += timedelta(days=1)
        daily = {k: {"date": k, "gross": 0.0, "cash": 0.0, "upi": 0.0, "orders": 0, "cancelled": 0} for k in days}

        def dkey(ts):
            return datetime.fromtimestamp(ts, _tz()).strftime("%Y-%m-%d")
        for o in delivered:
            daily[dkey(o["delivered_at"])]["gross"] += amt(o)
            daily[dkey(o["delivered_at"])]["orders"] += 1
        for o in cancelled:
            daily[dkey(o["created_at"])]["cancelled"] += 1
        for p in pays:
            daily[dkey(p["paid_at"])]["cash" if p["method"] == "cod" else "upi"] += p["amount"]
        status_counts = {s: 0 for s in STATUSES}
        for o in placed:
            status_counts[o["status"]] += 1
        # earnings splits
        dist_earn, coll = {}, {}
        cycles_done = {}
        for o in orders:
            if o["cycle_id"]:
                cycles_done.setdefault(o["cycle_id"], []).append(o)
        for cid, os_ in cycles_done.items():
            live = [o for o in os_ if o["status"] != "cancelled"]
            if live and all(o["status"] == "delivered" for o in live) and any(in_range(o["delivered_at"]) for o in live):
                cy = self.db.execute("SELECT c.distributor_id, c.chosen, c.id FROM cycles c WHERE c.id=?", (cid,)).fetchone()
                q = self.db.execute("SELECT items_cost, delivery_fee FROM quotes WHERE cycle_id=? AND distributor=?",
                                    (cid, cy["chosen"])).fetchone() if cy else None
                if cy and q:
                    dist_earn[cy["distributor_id"] or cy["chosen"]] = dist_earn.get(cy["distributor_id"] or cy["chosen"], 0) + \
                        float(q["items_cost"]) + float(q["delivery_fee"])
        for p in pays:
            if p["method"] == "cod" and p["collected_by"]:
                coll[p["collected_by"]] = coll.get(p["collected_by"], 0) + p["amount"]
        platform = sum(float(o["hub_fee"] or 0) for o in delivered)
        names = {r["id"]: (r["name"] or r["username"]) for r in self.db.execute("SELECT id, display_name AS name, username FROM accounts")}
        dnames = {r["distributor_id"]: r["name"] for r in self.db.execute("SELECT id AS distributor_id, name FROM distributors")} \
            if self._has("distributors", "name") else {}
        res = {
            "range": {"from": day_from, "to": day_to}, "timezone_offset_min": int(os.environ.get("PK_TZ_OFFSET_MIN", "330")),
            "kpis": {"gross_sales": round(gross, 2), "collections_total": round(cash + upi, 2), "cash_collected": round(cash, 2),
                     "upi_received": round(upi, 2), "pending_payments": round(sum(amt(o) for o in pending), 2),
                     "pending_count": len(pending), "orders_placed": len(placed), "orders_completed": len(delivered),
                     "orders_cancelled": len(cancelled), "cancelled_value": round(sum(amt(o) for o in cancelled), 2),
                     "completion_rate": round(len(delivered) / len(placed) * 100, 1) if placed else 0.0,
                     "platform_revenue": round(platform, 2) if actor.role == "admin" else None,
                     "distributor_earnings": round(sum(dist_earn.values()), 2) if actor.role != "collector" else None},
            "daily": list(daily.values()), "status_counts": status_counts,
            "definitions": {"gross_sales": "Final bill of delivered orders (by delivery date)",
                            "collections": "Successful payments only: cash recorded by the delivery partner or UPI verified by the server",
                            "pending_payments": "Bills not yet paid on orders that are not cancelled",
                            "platform_revenue": "Hub fee (3%) on the bills of delivered orders",
                            "distributor_earnings": "Accepted quote (items + delivery) of cycles whose orders were all delivered",
                            "collector_collections": "Cash a delivery partner recorded; this is money held, not earnings"}}
        if actor.role == "admin":
            res["by_distributor"] = [{"distributor": dnames.get(k, k), "earnings": round(v, 2)} for k, v in dist_earn.items()]
            res["by_collector"] = [{"collector": names.get(k, str(k)), "cash_collected": round(v, 2)} for k, v in coll.items()]
        if actor.role == "collector":
            res["by_collector"] = [{"collector": names.get(k, str(k)), "cash_collected": round(v, 2)} for k, v in coll.items()
                                   if k == actor.id]
        res["transactions"] = [
            {"payment_id": p["id"], "order_id": p["order_id"], "method": p["method"], "amount": p["amount"], "status": p["status"],
             "provider_payment_id": p["provider_payment_id"], "paid_at": p["paid_at"], "village": by_id[p["order_id"]]["village"]}
            for p in sorted(pays, key=lambda x: -(x["paid_at"] or 0))[:500]]
        return res

    def _has(self, table: str, col: str) -> bool:
        return any(r[1] == col for r in self.db.execute(f"PRAGMA table_info({table})"))

    def finance_csv(self, actor: Actor, **kw) -> str:
        if actor.role != "admin":
            raise PortalError(403, "Only the admin exports audit reports")
        import csv
        import io
        f = self.finance(actor, **kw)
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["PunarKoota financial report", f["range"]["from"], f["range"]["to"]])
        for k, v in f["kpis"].items():
            w.writerow([k, v])
        w.writerow([])
        w.writerow(["date", "gross_sales", "cash", "upi", "completed_orders", "cancelled_orders"])
        for d in f["daily"]:
            w.writerow([d["date"], d["gross"], d["cash"], d["upi"], d["orders"], d["cancelled"]])
        w.writerow([])
        w.writerow(["payment_id", "order_id", "method", "amount", "status", "gateway_payment_id", "paid_at_epoch", "village"])
        for t in f["transactions"]:
            w.writerow([t["payment_id"], t["order_id"], t["method"], t["amount"], t["status"], t["provider_payment_id"] or "",
                        t["paid_at"], t["village"]])
        return buf.getvalue()
