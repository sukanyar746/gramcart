"""Web server: JSON API + static frontend, Python standard library only.

  python scripts/run_server.py          -> http://127.0.0.1:8000

Routes are listed in ROUTES at the bottom. Every route says which role may call it; the check happens here on the server,
so changing a URL in the browser never gives access. The villager chat calls the existing OrderDialog.
"""
from __future__ import annotations

import base64
from decimal import Decimal
import json
import mimetypes
import os
import re
import tempfile
import threading
import time
import traceback
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import catalogue
from .accounts import Accounts, Actor, PortalError
from .dialog import OrderDialog, save_confirmed
from .grocery import load_catalog, load_prices
from .marketplace import Market
from .orders import Gateway, Orders
from .pricing import money, qty_text
from .storage import DEFAULT_VILLAGE, Store
from .varieties import IMG_DIR

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
COOKIE = "pk_session"
MAX_BODY = 8 * 1024 * 1024
LANGS = ("en", "kn", "te", "hi", "ta")


class App:
    """All state of the running server. One lock guards the database (SQLite plus threads)."""

    def __init__(self, store: Store):
        self.store = store
        self.lock = threading.RLock()
        catalogue.bootstrap(store)
        self.acc = Accounts(store)
        self.market = Market(store, self.acc, lambda: (self.cat, self.prices))
        self.version = 0
        self.rebuild()
        self.gateway = Gateway()
        self.orders = Orders(store, self.acc, self.market, lambda: (self.cat, self.prices), self.gateway)
        self.orders.qr = (WEB_DIR / "img" / "upi_qr.png").is_file()
        self.dialog = OrderDialog(self.cat, self.prices, require_payment=True, upi_enabled=self.gateway.enabled or (WEB_DIR / "img" / "upi_qr.png").is_file())
        self.store.db.execute("INSERT OR IGNORE INTO villages (id, name) VALUES (?, ?)", (DEFAULT_VILLAGE, "Hosahalli"))
        self.store.db.commit()

    def rebuild(self) -> None:
        """Re-read the catalogue from the database. Called after every admin change so the bot uses it at once."""
        sheet = catalogue.build_sheet(self.store)
        self.cat, self.prices = load_catalog(sheet), load_prices(sheet)
        self.sheet = sheet
        self.version += 1
        if hasattr(self, "dialog"):
            self.dialog.cat, self.dialog.prices = self.cat, self.prices


# ------------------------------------------------------------------ chat (villager)
def reply_payload(app: App, reply, actor: Actor) -> dict:
    lang = app.store.get_user(actor.phone).get("lang") or "en"
    out = {"text": reply.text, "speech": reply.speech, "done": reply.done, "cancelled": reply.cancelled,
           "images": [{"id": vid, "url": f"/api/image/{vid}", "caption": cap, "has_image": bool(p)}
                      for vid, p, cap in reply.images]}
    session = app.dialog.sessions.get(actor.phone)
    out["stage"] = session["stage"] if session else None   # collect | variety | qty | confirm | change | add | remove
    from .messages import t as _t
    if session and session["stage"] == "confirm" and _t("list_title", lang) in reply.text:
        out["card"] = order_card(app, session["order"], lang)
        out["display_text"] = _without_list(reply.text)
    if reply.done and reply.order:
        out["card"] = order_card(app, reply.order, lang, confirmed=True)
        out["payment"] = reply.payment
        row = app.store.db.execute("SELECT id FROM customer_orders WHERE phone=? ORDER BY id DESC LIMIT 1", (actor.phone,)).fetchone()
        out["order_id"] = row["id"] if row else None
    return out


def _without_list(text: str) -> str:
    """The chat shows the order as a card, so its text bubble drops the numbered lines and the total line."""
    lines, out, skip_total = text.splitlines(), [], False
    for i, ln in enumerate(lines):
        if re.match(r"\d+\.\s", ln):
            skip_total = True
            continue
        if skip_total:
            skip_total = False
            continue
        out.append(ln)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()


def order_card(app: App, order: dict, lang: str, confirmed: bool = False) -> dict:
    lines, shop, group = [], Decimal(0), Decimal(0)
    for vid, v in order.items():
        c = app.prices.cost(vid, v["qty"])
        shop, group = shop + c.shop, group + c.group
        lines.append({"item_id": vid, "name": app.cat.name(vid, lang), "qty": qty_text(v["qty"], v["unit"], lang),
                      "group": money(c.group), "shop": money(c.shop), "image": f"/api/image/{vid}"})
    return {"lines": lines, "group_total": money(group), "shop_total": money(shop), "saving": money(shop - group),
            "confirmed": confirmed}


def chat_send(app: App, actor: Actor, text: str, lang: str, transcript: bool = False) -> dict:
    phone = actor.phone
    app.store.upsert_user(phone, village=actor.village or DEFAULT_VILLAGE, name=actor.name)
    app.store.set_lang(phone, lang)
    app.acc.chat_add(phone, "me", text, {"voice": transcript})
    app.dialog.upi_enabled = app.gateway.enabled or app.orders.qr
    if not app.dialog.active(phone) and not app.dialog.wants(phone, text):
        from .intent import classify
        from .messages import t
        intent = classify(text, app.cat).intent
        key = {"greeting": "greeting", "chitchat": "chitchat", "help": "help"}.get(intent)
        from .dialog import DialogReply
        reply = DialogReply(t(key, lang) if key else (app.dialog.refusal(text, lang) or
                                                       (t("not_available", lang) if intent == "unsupported_item"
                                                        else t("no_items", lang))))
    else:
        reply = app.dialog.handle(phone, text, lang)
    if reply.cancelled:
        app.store.log_event(phone, "order_cancelled", "cancelled in chat")
    duplicate = False
    if reply.done:
        placed = app.orders.place(actor, reply.order, reply.payment or "cod")
        duplicate = placed["duplicate"]
        if not duplicate:
            save_confirmed(app.store, phone, actor.village or DEFAULT_VILLAGE, reply.order, app.cat)
    payload = reply_payload(app, reply, actor)
    app.acc.chat_add(phone, "bot", reply.text, {k: payload.get(k) for k in ("images", "card", "done")})
    return payload


def my_orders(app: App, actor: Actor) -> dict:
    """Own orders only: open items, the shared basket count, and the bill once a cycle is approved."""
    lang = app.store.get_user(actor.phone).get("lang") or "en"
    items = app.store.user_items(actor.phone)
    shop = group = 0.0
    lines = []
    for it in items:
        if it["item_id"] not in app.cat.items:
            continue
        c = app.prices.cost(it["item_id"], it["qty"])
        shop, group = shop + float(c.shop), group + float(c.group)
        lines.append({"name": app.cat.name(it["item_id"], lang), "qty": qty_text(it["qty"], it["unit"], lang), "group": money(c.group)})
    village = actor.village or DEFAULT_VILLAGE
    b = app.store.basket(village)
    basket = app.market.active_basket(village)
    bills = []
    for row in app.store.db.execute(
            "SELECT b.*, c.delivery_status, c.chosen FROM bills b JOIN cycles c ON c.id = b.cycle_id WHERE b.phone = ? "
            "ORDER BY b.id DESC LIMIT 5", (actor.phone,)):
        bills.append({k: row[k] for k in ("cycle_id", "pay", "local_cost", "saved", "paid", "payment_choice", "collected",
                                          "delivery_status", "chosen")})
    return {"items": lines, "estimated_group_total": round(group, 2), "estimated_saving": round(shop - group, 2),
            "village": village, "households_in_basket": b["households"],
            "basket_status": "waiting for seller quotes" if basket else ("collecting orders" if b["totals"] else "empty"),
            "bills": bills}


# ------------------------------------------------------------------ HTTP
class Handler(BaseHTTPRequestHandler):
    app: App
    server_version = "PunarKoota/1.0"

    def log_message(self, fmt, *args):
        if os.environ.get("PK_VERBOSE"):
            super().log_message(fmt, *args)

    # --- plumbing
    def _token(self) -> str | None:
        c = SimpleCookie(self.headers.get("Cookie", ""))
        return c[COOKIE].value if COOKIE in c else None

    def _send(self, status: int, body: bytes, ctype: str, headers: dict | None = None):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Cache-Control", "no-store" if ctype.startswith("application/json") else "no-cache")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, data, headers=None):
        self._send(status, json.dumps(data, ensure_ascii=False, default=str).encode("utf-8"), "application/json; charset=utf-8", headers)

    def _body(self) -> bytes:
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_BODY:
            raise PortalError(413, "Upload is too large")
        return self.rfile.read(n) if n else b""

    def _json_body(self) -> dict:
        raw = self._body()
        try:
            data = json.loads(raw.decode("utf-8")) if raw else {}
        except ValueError:
            raise PortalError(400, "Request body is not valid JSON")
        if not isinstance(data, dict):
            raise PortalError(400, "Request body must be a JSON object")
        return data

    def _same_origin(self) -> None:
        """Block cross-site writes: browsers always send Origin on POST/PUT/DELETE."""
        origin = self.headers.get("Origin")
        if origin and urlparse(origin).netloc != self.headers.get("Host"):
            raise PortalError(403, "Cross-site request blocked")

    def _dispatch(self, method: str):
        url = urlparse(self.path)
        path, query = url.path, {k: v[0] for k, v in parse_qs(url.query).items()}
        try:
            if not path.startswith("/api/"):
                return self._static(path)
            if method != "GET":
                self._same_origin()
            for m, pattern, roles, fn in ROUTES:
                if m != method:
                    continue
                match = pattern.fullmatch(path)
                if not match:
                    continue
                with self.app.lock:   # one shared SQLite connection: every database touch, including the session lookup, is serialised
                    actor = self.app.acc.actor_for(self._token())
                    if roles and (actor is None or actor.role not in roles):
                        raise PortalError(401 if actor is None else 403,
                                          "Please log in" if actor is None else "You do not have permission for this")
                    return fn(self, actor, query, *match.groups())
            raise PortalError(404, "Unknown API route")
        except PortalError as e:
            self._json(e.status, {"error": e.message})
        except Exception:  # never leak a traceback to the browser
            traceback.print_exc()
            self._json(500, {"error": "Something went wrong on the server"})

    def do_GET(self): self._dispatch("GET")
    def do_POST(self): self._dispatch("POST")
    def do_PUT(self): self._dispatch("PUT")
    def do_DELETE(self): self._dispatch("DELETE")

    def _static(self, path: str):
        rel = "index.html" if path in ("/", "") else path.lstrip("/")
        target = (WEB_DIR / rel).resolve()
        if WEB_DIR.resolve() not in target.parents or not target.is_file():
            return self._send(404, b"Not found", "text/plain")
        ctype = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
            ctype += "; charset=utf-8"
        self._send(200, target.read_bytes(), ctype)

    def set_session(self, token: str):
        return {"Set-Cookie": f"{COOKIE}={token}; Path=/; HttpOnly; SameSite=Strict; Max-Age=43200"}


# ------------------------------------------------------------------ route handlers
def r_me(h, actor, q):
    if actor is None:
        return h._json(200, {"user": None})
    h._json(200, {"user": actor.public(), "catalog_version": h.app.version})


def r_staff_login(h, actor, q):
    b = h._json_body()
    token, a = h.app.acc.login(b.get("username"), b.get("password"))
    h._json(200, {"user": a.public()}, h.set_session(token))


def r_villager_login(h, actor, q):
    b = h._json_body()
    village = b.get("village") or DEFAULT_VILLAGE
    if village not in h.app.market.village_ids():
        raise PortalError(400, "Choose one of the listed villages")
    token, a = h.app.acc.villager_login(b.get("name"), b.get("phone"), village)
    lang = b.get("lang") if b.get("lang") in LANGS else "en"
    h.app.store.upsert_user(a.phone, village=village, name=a.name)
    h.app.store.set_lang(a.phone, lang)
    h._json(200, {"user": a.public()}, h.set_session(token))


def r_logout(h, actor, q):
    h.app.acc.logout(h._token())
    h._json(200, {"ok": True}, {"Set-Cookie": f"{COOKIE}=; Path=/; Max-Age=0"})


def r_public_villages(h, actor, q):
    rows = h.app.store.db.execute("SELECT id, name FROM villages WHERE active = 1 ORDER BY name").fetchall()
    h._json(200, {"villages": [dict(r) for r in rows]})


# --- chat
def r_chat_start(h, actor, q):
    b = h._json_body()
    lang = b.get("lang") if b.get("lang") in LANGS else "en"
    h.app.store.set_lang(actor.phone, lang)
    reply = h.app.dialog.start(actor.phone, lang)
    h._json(200, {"reply": reply_payload(h.app, reply, actor)})


def r_chat_message(h, actor, q):
    b = h._json_body()
    text = str(b.get("text", "")).strip()[:1000]
    if not text:
        raise PortalError(400, "Message is empty")
    lang = b.get("lang") if b.get("lang") in LANGS else "en"
    h._json(200, {"reply": chat_send(h.app, actor, text, lang)})


def r_chat_voice(h, actor, q):
    """Body: WAV bytes recorded in the browser. Uses the existing stt.transcribe (Sarvam, Whisper fallback)."""
    from .stt import transcribe
    lang = q.get("lang") if q.get("lang") in LANGS else None
    wav = h._body()
    if len(wav) < 1000 or not wav.startswith(b"RIFF"):
        raise PortalError(400, "Audio must be a WAV file")
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
        f.write(wav)
        path = f.name
    try:
        text = transcribe(path, lang)
    except RuntimeError as e:
        raise PortalError(503, f"Speech to text is not available: {e}")
    finally:
        Path(path).unlink(missing_ok=True)
    if not text.strip():
        raise PortalError(422, "I could not hear anything. Please try again.")
    h._json(200, {"transcript": text, "reply": chat_send(h.app, actor, text, lang or "en", transcript=True)})


def r_chat_tts(h, actor, q):
    from . import tts
    b = h._json_body()
    lang = b.get("lang") if b.get("lang") in LANGS else "en"
    text = str(b.get("text", ""))[:1500]
    try:
        audio = tts.synthesize(text, lang, "mp3")
    except Exception:
        return h._send(204, b"", "audio/mpeg")   # no key or no network: the browser reads the text aloud instead
    h._send(200, audio, "audio/mpeg")


def r_chat_history(h, actor, q):
    h._json(200, {"messages": h.app.acc.chat_history(actor.phone)})


def r_my_orders(h, actor, q):
    h._json(200, my_orders(h.app, actor))


def r_pay_choice(h, actor, q):
    b = h._json_body()
    h.app.market.set_payment_choice(actor.phone, int(b.get("cycle_id", 0)), b.get("choice"))
    h._json(200, {"ok": True, "note": "UPI is simulated in this prototype. Pay the delivery partner."})


def r_image(h, actor, q, vid):
    from .varieties import image_path
    p = image_path(re.sub(r"[^a-z0-9_]", "", vid))
    if not p:
        return h._send(404, b"", "text/plain")
    h._send(200, p.read_bytes(), mimetypes.guess_type(str(p))[0] or "image/png")


# --- admin: catalogue
def r_cat_list(h, actor, q):
    items = catalogue.list_items(h.app.store, q.get("q", ""), q.get("category", ""), include_inactive=actor.role == "admin")
    if actor.role != "admin":
        items = [i for i in items if i["active"]]
    h._json(200, {"items": items, "categories": catalogue.CATEGORIES, "units": catalogue.UNITS, "packs": list(catalogue.PACKS),
                  "groups": {k: v["name"]["en"] for k, v in catalogue.groups(h.app.store).items()}})


def _after_catalogue_change(h):
    h.app.rebuild()


def r_cat_create(h, actor, q):
    iid = catalogue.create_item(h.app.store, h.app.acc, actor, h._json_body())
    _after_catalogue_change(h)
    h._json(201, {"item_id": iid})


def r_cat_update(h, actor, q, iid):
    catalogue.update_item(h.app.store, h.app.acc, actor, iid, h._json_body())
    _after_catalogue_change(h)
    h._json(200, {"ok": True})


def r_cat_toggle(h, actor, q, iid):
    catalogue.set_item_active(h.app.store, h.app.acc, actor, iid, bool(h._json_body().get("active")))
    _after_catalogue_change(h)
    h._json(200, {"ok": True})


def r_cat_delete(h, actor, q, iid):
    res = catalogue.delete_item(h.app.store, h.app.acc, actor, iid)
    _after_catalogue_change(h)
    h._json(200, res)


def r_cat_image(h, actor, q, iid):
    """Body: {"data": "<base64>", "type": "image/png|image/jpeg|image/webp"}. Saved as data/images/<item_id>.<ext>."""
    if iid not in h.app.store.get_items(True):
        raise PortalError(404, "item not found")
    b = h._json_body()
    ext = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}.get(b.get("type"))
    if not ext:
        raise PortalError(400, "Image must be PNG, JPEG or WEBP")
    try:
        raw = base64.b64decode(b.get("data", ""), validate=True)
    except Exception:
        raise PortalError(400, "Image data is not valid")
    magic = {".png": raw[:8] == b"\x89PNG\r\n\x1a\n", ".jpg": raw[:3] == b"\xff\xd8\xff", ".webp": raw[8:12] == b"WEBP"}
    if len(raw) > 2_000_000 or not magic[ext]:
        raise PortalError(400, "Image must be a real PNG, JPEG or WEBP under 2 MB")
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    for old in IMG_DIR.glob(f"{iid}.*"):
        old.unlink()
    (IMG_DIR / f"{iid}{ext}").write_bytes(raw)
    h.app.store.db.execute("UPDATE items SET image = ? WHERE item_id = ?", (f"{iid}{ext}", iid))
    h.app.store.db.commit()
    h.app.acc.audit(actor, "catalogue.image", "item", iid, None, {"image": f"{iid}{ext}"})
    h.app.rebuild()
    h._json(200, {"image": f"{iid}{ext}"})


def r_group_create(h, actor, q):
    gid = catalogue.create_group(h.app.store, h.app.acc, actor, h._json_body())
    h._json(201, {"group_id": gid})


def r_bot_test(h, actor, q):
    """Admin check: what would the live bot extract from this text? (uses the same catalogue as the chat)"""
    from .extract import extract
    ex = extract(str(h._json_body().get("text", "")), h.app.cat)
    h._json(200, {"items": [{"item_id": i.item_id, "name": h.app.cat.name(i.item_id), "qty": i.qty, "unit": i.unit} for i in ex.items],
                  "needs_variety_or_qty": [h.app.cat.name(i) for i in ex.missing_qty]})


# --- admin: platform
def r_admin_stats(h, actor, q):
    h._json(200, h.app.market.admin_stats())


def r_accounts(h, actor, q):
    h._json(200, {"accounts": h.app.acc.list_accounts(q.get("role")), "distributors": h.app.market.list_distributors(),
                  "villages": h.app.market.village_ids()})


def r_account_create(h, actor, q):
    b = h._json_body()
    did = b.get("distributor_id")
    if b.get("role") == "distributor" and not did:
        did = h.app.market.create_distributor(actor, {"name": b.get("business_name") or b.get("name")})
    aid = h.app.acc.create(b.get("username"), b.get("password"), b.get("role"), b.get("name", ""), did,
                           b.get("villages") or [], actor=actor)
    h._json(201, {"id": aid, "distributor_id": did})


def r_account_toggle(h, actor, q, aid):
    h.app.acc.set_active(actor, int(aid), bool(h._json_body().get("active")))
    h._json(200, {"ok": True})


def r_account_villages(h, actor, q, aid):
    h.app.acc.assign_villages(actor, int(aid), list(h._json_body().get("villages") or []))
    h._json(200, {"ok": True})


def r_village_create(h, actor, q):
    b = h._json_body()
    vid = re.sub(r"[^A-Z0-9-]+", "-", str(b.get("id") or b.get("name", "")).upper()).strip("-")[:24]
    if not vid or not str(b.get("name", "")).strip():
        raise PortalError(400, "village name is required")
    h.app.store.db.execute("INSERT OR IGNORE INTO villages (id, name, district) VALUES (?,?,?)",
                           (vid, str(b["name"]).strip(), str(b.get("district", ""))))
    h.app.store.db.commit()
    h.app.acc.audit(actor, "village.create", "village", vid, None, {"name": b["name"]})
    h._json(201, {"id": vid})


def r_villages_admin(h, actor, q):
    rows = h.app.store.db.execute(
        "SELECT v.id, v.name, v.district, (SELECT COUNT(*) FROM users u WHERE u.village = v.id) AS households, "
        "(SELECT GROUP_CONCAT(a.username) FROM account_villages av JOIN accounts a ON a.id = av.account_id "
        " WHERE av.village = v.id) AS collectors FROM villages v ORDER BY v.id").fetchall()
    h._json(200, {"villages": [dict(r) for r in rows]})


def r_audit(h, actor, q):
    h._json(200, {"logs": h.app.acc.audit_log(int(q.get("limit", 100)))})


def r_all_baskets(h, actor, q):
    h._json(200, {"baskets": h.app.market.baskets(actor)})


def r_all_payments(h, actor, q):
    out = []
    for v in h.app.market.village_ids():
        for c in h.app.market.village_bills(actor, v):
            out.append({"village": v, **c})
    h._json(200, {"cycles": out})


def r_all_quotes(h, actor, q):
    rows = h.app.store.db.execute("SELECT q.*, b.village FROM distributor_quotes q JOIN baskets b ON b.id = q.basket_id "
                                  "ORDER BY q.id DESC LIMIT 100").fetchall()
    h._json(200, {"quotes": [{**h.app.market._quote_dict(r), "village": r["village"]} for r in rows]})


# --- distributor
def _did(actor, requested=None):
    return actor.distributor_id


def r_d_stats(h, actor, q):
    h._json(200, h.app.market.distributor_stats(actor))


def r_d_profile_get(h, actor, q):
    h._json(200, {"profile": h.app.market.distributor(actor.distributor_id), "villages": h.app.market.village_ids()})


def r_d_profile_put(h, actor, q):
    h._json(200, {"profile": h.app.market.update_profile(actor, actor.distributor_id, h._json_body())})


def r_d_products(h, actor, q):
    h._json(200, {"products": h.app.market.my_products(actor, actor.distributor_id)})


def r_d_product_put(h, actor, q, iid):
    h._json(200, h.app.market.set_product(actor, actor.distributor_id, iid, h._json_body()))


def r_d_product_del(h, actor, q, iid):
    h.app.market.remove_product(actor, actor.distributor_id, iid)
    h._json(200, {"ok": True})


def r_d_price_history(h, actor, q, iid):
    h._json(200, {"history": h.app.market.price_history(actor, actor.distributor_id, iid)})


def r_d_requests(h, actor, q):
    h._json(200, {"requests": h.app.market.quote_requests(actor)})


def r_d_request(h, actor, q, bid):
    h._json(200, h.app.market.request_form(actor, int(bid)))


def r_d_submit(h, actor, q, bid):
    h._json(201, h.app.market.submit_quote(actor, int(bid), h._json_body()))


def r_d_quotes(h, actor, q):
    h._json(200, {"quotes": h.app.market.my_quotes(actor)})


# --- collector (admin may also call these with ?village=)
def _village(h, actor, q) -> str:
    village = q.get("village") or (actor.villages[0] if actor.villages else "")
    if not village:
        raise PortalError(400, "No village assigned to you yet")
    h.app.market.village_ok(actor, village)
    return village


def r_c_stats(h, actor, q):
    v = _village(h, actor, q)
    h._json(200, {**h.app.market.collector_stats(actor, v), "my_villages": actor.villages})


def r_c_households(h, actor, q):
    h._json(200, h.app.market.household_orders(actor, _village(h, actor, q)))


def r_c_close(h, actor, q):
    village = _village(h, actor, q)
    bid = h.app.market.close_basket(actor, village)
    h.app.orders.on_basket_closed(village, bid)
    h._json(201, {"basket_id": bid})


def r_c_baskets(h, actor, q):
    h._json(200, {"baskets": [b for b in h.app.market.baskets(actor) if not q.get("village") or b["village"] == q["village"]]})


def r_c_compare(h, actor, q, bid):
    h._json(200, h.app.market.comparison(actor, int(bid)))


def r_c_approve(h, actor, q, bid):
    b = h._json_body()
    res = h.app.market.approve(actor, int(bid), str(b.get("distributor_id", "")), str(b.get("reason", "")))
    h.app.orders.on_approved(int(bid))
    h._json(200, res)


def r_c_reject(h, actor, q, bid):
    b = h._json_body()
    h.app.market.reject(actor, int(bid), str(b.get("distributor_id", "")), str(b.get("reason", "")))
    h._json(200, {"ok": True})


def r_c_bills(h, actor, q):
    h._json(200, {"cycles": h.app.market.village_bills(actor, _village(h, actor, q))})


def r_c_pay(h, actor, q, cid, bill):
    b = h._json_body()
    mode = str(b.get("mode", "cod"))
    if mode == "upi":
        raise PortalError(400, "UPI payments are verified automatically by the payment gateway; they cannot be marked by hand")
    row = h.app.store.db.execute("SELECT id FROM customer_orders WHERE cycle_id=? AND bill_id=?", (int(cid), int(bill))).fetchone()
    if row and b.get("paid"):
        h.app.orders.cod_collected(actor, row["id"])      # also updates the bill
    else:
        h.app.market.mark_payment(actor, int(cid), int(bill), bool(b.get("paid")), mode)
    h._json(200, {"ok": True})


def r_c_collect(h, actor, q, cid, bill):
    h.app.market.mark_collected(actor, int(cid), int(bill), bool(h._json_body().get("collected")))
    h._json(200, {"ok": True})


def r_c_delivery(h, actor, q, cid):
    status = str(h._json_body().get("status", ""))
    h.app.market.set_delivery(actor, int(cid), status)
    h.app.orders.on_cycle_delivery(actor, int(cid), status)
    h._json(200, {"ok": True})


# ---- orders, payments, tracking, finance
def r_pay_config(h, actor, q):
    g = h.app.gateway
    qr = (WEB_DIR / "img" / "upi_qr.png").is_file()
    h._json(200, {"upi_enabled": g.enabled, "qr": qr and not g.enabled, "qr_url": "/img/upi_qr.png" if qr else "",
                  "key_id": g.key_id if g.enabled else ""})


def r_orders(h, actor, q):
    lang = h.app.store.get_user(actor.phone).get("lang") or "en" if actor.role == "villager" else "en"
    if actor.role == "villager":
        return h._json(200, {"orders": h.app.orders.mine(actor, lang)})
    h._json(200, {"orders": h.app.orders.list_for(actor, q.get("status"))})


def r_order(h, actor, q, oid):
    lang = h.app.store.get_user(actor.phone).get("lang") or "en" if actor.role == "villager" else "en"
    h._json(200, h.app.orders.view(actor, int(oid), lang))


def r_order_cancel(h, actor, q, oid):
    h._json(200, h.app.orders.cancel(actor, int(oid), str(h._json_body().get("reason", ""))))


def r_order_status(h, actor, q, oid):
    b = h._json_body()
    h._json(200, h.app.orders.set_status(actor, int(oid), str(b.get("status", "")), str(b.get("note", ""))))


def r_order_cod(h, actor, q, oid):
    h._json(200, h.app.orders.cod_collected(actor, int(oid)))


def r_upi_create(h, actor, q, oid):
    h._json(200, h.app.orders.upi_create(actor, int(oid)))


def r_upi_reference(h, actor, q, oid):
    b = h._json_body()
    r = h.app.orders.upi_reference(actor, int(oid), str(b.get("reference", "")))
    h.app.acc.audit(actor, "payment.upi_reference", "order", oid, None, {"reference": str(b.get("reference", ""))[:30]})
    h._json(200, r)


def r_upi_verify(h, actor, q, oid):
    b = h._json_body()
    h._json(200, h.app.orders.upi_verify(actor, int(oid), str(b.get("razorpay_order_id", "")),
                                         str(b.get("razorpay_payment_id", "")), str(b.get("razorpay_signature", ""))))


def r_webhook(h, actor, q):
    raw = h._body()
    h._json(200, h.app.orders.webhook(raw, h.headers.get("X-Razorpay-Signature", "")))


def r_order_track(h, actor, q, oid):
    h._json(200, h.app.orders.track(actor, int(oid)))


def r_my_loc_get(h, actor, q):
    h._json(200, h.app.orders.profile(actor.phone))


def r_my_loc_put(h, actor, q):
    b = h._json_body()
    h._json(200, h.app.orders.set_profile(actor, b.get("address"), b.get("lat"), b.get("lng")))


def r_reorder(h, actor, q, oid):
    items = h.app.orders.reorder(actor, int(oid))["items"]
    lang = h.app.store.get_user(actor.phone).get("lang") or "en"
    reply = h.app.dialog.load_order(actor.phone, items, lang)
    h.app.acc.chat_add(actor.phone, "bot", reply.text, {})
    h._json(200, {"reply": reply_payload(h.app, reply, actor)})


def r_basket_edit(h, actor, q):
    b = h._json_body()
    op = b.get("op")
    if op not in ("inc", "dec", "remove", "clear"):
        raise PortalError(400, "op must be inc, dec, remove or clear")
    reply = h.app.dialog.edit(actor.phone, op, str(b.get("item_id", "")))
    h.app.acc.chat_add(actor.phone, "bot", reply.text, {})
    h._json(200, {"reply": reply_payload(h.app, reply, actor)})


def r_coll_loc(h, actor, q):
    b = h._json_body()
    h._json(200, h.app.orders.post_location(actor, b.get("lat"), b.get("lng"), b.get("accuracy")))


def r_coll_deliveries(h, actor, q):
    h._json(200, {"deliveries": h.app.orders.deliveries(actor)})


def r_monitor(h, actor, q):
    h._json(200, h.app.orders.monitor(actor))


def r_finance(h, actor, q):
    h._json(200, h.app.orders.finance(actor, q.get("from"), q.get("to"), q.get("method"), q.get("status"), q.get("village")))


def r_finance_csv(h, actor, q):
    body = h.app.orders.finance_csv(actor, day_from=q.get("from"), day_to=q.get("to"), method=q.get("method"),
                                    status=q.get("status"), village=q.get("village")).encode("utf-8")
    h._send(200, body, "text/csv; charset=utf-8", {"Content-Disposition": 'attachment; filename="punarkoota-report.csv"'})


def _r(method, pattern, roles, fn):
    return (method, re.compile(pattern), roles, fn)


A, D, C, V = ("admin",), ("distributor",), ("collector",), ("villager",)
ROUTES = [
    _r("GET", r"/api/me", None, r_me),
    _r("GET", r"/api/villages", None, r_public_villages),
    _r("POST", r"/api/login", None, r_staff_login),
    _r("POST", r"/api/villager/login", None, r_villager_login),
    _r("POST", r"/api/logout", None, r_logout),
    _r("GET", r"/api/image/([a-z0-9_]+)", None, r_image),
    # villager chat
    _r("POST", r"/api/chat/start", V, r_chat_start),
    _r("POST", r"/api/chat/message", V, r_chat_message),
    _r("POST", r"/api/chat/voice", V, r_chat_voice),
    _r("POST", r"/api/chat/tts", V, r_chat_tts),
    _r("GET", r"/api/chat/history", V, r_chat_history),
    _r("GET", r"/api/my/orders", V, r_my_orders),
    _r("POST", r"/api/my/payment-choice", V, r_pay_choice),
    _r("GET", r"/api/payments/config", None, r_pay_config),
    _r("POST", r"/api/payments/razorpay/webhook", None, r_webhook),
    _r("GET", r"/api/orders", ("villager", "admin", "distributor", "collector"), r_orders),
    _r("GET", r"/api/orders/(\d+)", ("villager", "admin", "distributor", "collector"), r_order),
    _r("POST", r"/api/orders/(\d+)/cancel", ("villager", "admin", "collector"), r_order_cancel),
    _r("POST", r"/api/orders/(\d+)/status", ("distributor", "collector", "admin"), r_order_status),
    _r("POST", r"/api/orders/(\d+)/cod-collected", ("collector", "admin"), r_order_cod),
    _r("POST", r"/api/orders/(\d+)/upi/create", V, r_upi_create),
    _r("POST", r"/api/orders/(\d+)/upi/reference", V, r_upi_reference),
    _r("POST", r"/api/orders/(\d+)/upi/verify", V, r_upi_verify),
    _r("GET", r"/api/orders/(\d+)/track", ("villager", "admin", "distributor", "collector"), r_order_track),
    _r("POST", r"/api/orders/(\d+)/reorder", V, r_reorder),
    _r("POST", r"/api/chat/basket", V, r_basket_edit),
    _r("GET", r"/api/my/location", V, r_my_loc_get),
    _r("PUT", r"/api/my/location", V, r_my_loc_put),
    _r("POST", r"/api/collector/location", C, r_coll_loc),
    _r("GET", r"/api/collector/deliveries", ("collector", "admin"), r_coll_deliveries),
    _r("GET", r"/api/monitor", ("admin", "distributor"), r_monitor),
    _r("GET", r"/api/finance", ("admin", "distributor", "collector"), r_finance),
    _r("GET", r"/api/finance/export", A, r_finance_csv),
    # catalogue (read: every staff role, write: admin)
    _r("GET", r"/api/catalogue", ("admin", "distributor", "collector"), r_cat_list),
    _r("POST", r"/api/catalogue", A, r_cat_create),
    _r("PUT", r"/api/catalogue/([a-z0-9_]+)", A, r_cat_update),
    _r("POST", r"/api/catalogue/([a-z0-9_]+)/active", A, r_cat_toggle),
    _r("DELETE", r"/api/catalogue/([a-z0-9_]+)", A, r_cat_delete),
    _r("POST", r"/api/catalogue/([a-z0-9_]+)/image", A, r_cat_image),
    _r("POST", r"/api/catalogue-groups", A, r_group_create),
    _r("POST", r"/api/bot-test", A, r_bot_test),
    # admin
    _r("GET", r"/api/admin/stats", A, r_admin_stats),
    _r("GET", r"/api/admin/accounts", A, r_accounts),
    _r("POST", r"/api/admin/accounts", A, r_account_create),
    _r("POST", r"/api/admin/accounts/(\d+)/active", A, r_account_toggle),
    _r("POST", r"/api/admin/accounts/(\d+)/villages", A, r_account_villages),
    _r("GET", r"/api/admin/villages", A, r_villages_admin),
    _r("POST", r"/api/admin/villages", A, r_village_create),
    _r("GET", r"/api/admin/audit", A, r_audit),
    _r("GET", r"/api/admin/baskets", A, r_all_baskets),
    _r("GET", r"/api/admin/payments", A, r_all_payments),
    _r("GET", r"/api/admin/quotes", A, r_all_quotes),
    # distributor
    _r("GET", r"/api/distributor/stats", D, r_d_stats),
    _r("GET", r"/api/distributor/profile", D, r_d_profile_get),
    _r("PUT", r"/api/distributor/profile", D, r_d_profile_put),
    _r("GET", r"/api/distributor/products", D, r_d_products),
    _r("PUT", r"/api/distributor/products/([a-z0-9_]+)", D, r_d_product_put),
    _r("DELETE", r"/api/distributor/products/([a-z0-9_]+)", D, r_d_product_del),
    _r("GET", r"/api/distributor/products/([a-z0-9_]+)/history", D, r_d_price_history),
    _r("GET", r"/api/distributor/requests", D, r_d_requests),
    _r("GET", r"/api/distributor/requests/(\d+)", D, r_d_request),
    _r("POST", r"/api/distributor/requests/(\d+)/quote", D, r_d_submit),
    _r("GET", r"/api/distributor/quotes", D, r_d_quotes),
    # collector (admin allowed too, with ?village=)
    _r("GET", r"/api/collector/stats", ("collector", "admin"), r_c_stats),
    _r("GET", r"/api/collector/households", ("collector", "admin"), r_c_households),
    _r("POST", r"/api/collector/close-basket", ("collector", "admin"), r_c_close),
    _r("GET", r"/api/collector/baskets", ("collector", "admin"), r_c_baskets),
    _r("GET", r"/api/collector/baskets/(\d+)/comparison", ("collector", "admin"), r_c_compare),
    _r("POST", r"/api/collector/baskets/(\d+)/approve", ("collector", "admin"), r_c_approve),
    _r("POST", r"/api/collector/baskets/(\d+)/reject", ("collector", "admin"), r_c_reject),
    _r("GET", r"/api/collector/bills", ("collector", "admin"), r_c_bills),
    _r("POST", r"/api/collector/cycles/(\d+)/bills/(\d+)/payment", ("collector", "admin"), r_c_pay),
    _r("POST", r"/api/collector/cycles/(\d+)/bills/(\d+)/collected", ("collector", "admin"), r_c_collect),
    _r("POST", r"/api/collector/cycles/(\d+)/delivery", ("collector", "admin"), r_c_delivery),
]


def make_server(store: Store, host: str = "127.0.0.1", port: int = 8000) -> ThreadingHTTPServer:
    app = App(store)
    handler = type("BoundHandler", (Handler,), {"app": app})
    server = ThreadingHTTPServer((host, port), handler)
    server.app = app
    return server
