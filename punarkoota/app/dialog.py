"""Ordering dialog: list the groceries, then confirm, change or repeat until the user confirms.

Works for any channel (console, WhatsApp, Telegram): call handle(phone, text, lang) with the
user's text (typed or transcribed) and send back reply.text (and reply.speech as a voice note).
State is kept in memory per phone number, so a server restart forgets unfinished orders.
"""
from __future__ import annotations

import re

from dataclasses import dataclass, field
from decimal import Decimal

from .extract import extract
from .grocery import load_catalog, load_prices
from .intent import classify, detect_language
from .messages import t
from .pricing import money, qty_text
from .varieties import image_path
from .vocab import classify_tokens

OK_WORDS = {"ok", "okay", "yes", "y", "haan", "ha", "haa", "howdu", "avunu", "sari", "ಹೌದು", "అవును", "సరే",
            "हाँ", "हां", "ठीक"}
CHANGE_WORDS = {"no", "n", "nahi", "illa", "kaadu", "ಇಲ್ಲ", "కాదు", "नहीं"}
REPEAT_WORDS = {"repeat", "again", "dobara", "punah", "mattomme", "malli", "ಮತ್ತೊಮ್ಮೆ", "మళ్లీ", "दोबारा"}
BILL_WORDS = {"bill", "price", "cost", "total", "rate", "ಬಿಲ್", "ಬೆಲೆ", "బిల్లు", "ధర", "बिल", "कीमत", "दाम"}
STOP_WORDS = {"q", "quit", "exit", "stop", "cancel"}
COD_WORDS = {"cod", "cash", "nagadu", "naguru", "nakad", "nakad", "ನಗದು", "నగదు", "नकद", "பணம்", "ரொக்கம்"}
UPI_WORDS = {"upi", "gpay", "phonepe", "paytm", "online", "யுபிஐ", "ಯುಪಿಐ", "యుపిఐ", "यूपीआई"}
CHECKOUT = ["place order", "place the order", "place my order", "checkout", "check out", "confirm order",
            "confirm my order", "order now", "complete order", "pay now", "ಆರ್ಡರ್ ಮಾಡಿ", "ಆರ್ಡರ್ ಮಾಡು", "ఆర్డర్ చేయండి",
            "ఆర్డర్ చేయి", "ऑर्डर करो", "ऑर्डर कर दो", "ऑर्डर दो", "ஆர்டர் செய்", "ஆர்டர் பண்ணு", "ஆர்டர் போடு"]
TOTAL_WORDS = ["total", "how much", "kitna", "ಒಟ್ಟು", "ఎంత", "మొత్తం", "कुल", "कितना", "மொத்தம்", "எவ்வளவு"]
CLEAR_WORDS = ["clear", "empty basket", "ಖಾಲಿ", "ఖాళీ", "खाली", "காலி"]
INC_WORDS = {"increase", "more", "plus", "extra", "badhao", "ಹೆಚ್ಚು", "పెంచు", "பெருக்கு", "அதிகம்", "अधिक", "बढ़ाओ"}
DEC_WORDS = {"decrease", "reduce", "less", "minus", "kam", "ಕಡಿಮೆ", "తగ్గించు", "குறை", "குறைக்க", "घटाओ", "कम"}
SET_WORDS = {"change", "make", "set", "badlao"}
REMOVE_ITEM_WORDS = {"remove", "delete", "drop", "hatao", "ತೆಗೆ", "ತೆಗೆಯಿರಿ", "తీసివేయి", "తీసేయి", "நீக்கு", "நீக்கவும்", "हटाओ", "निकालो"}


@dataclass
class DialogReply:
    text: str
    speech: str = ""
    done: bool = False
    cancelled: bool = False
    order: dict = field(default_factory=dict)  # only set when done: {variety_id: {"qty", "unit"}}
    images: list = field(default_factory=list)  # [(variety_id, image path or None, caption)] for the variety question
    payment: str = ""   # "cod" or "upi" once the villager chose how to pay (only when OrderDialog.require_payment)

    def __post_init__(self):
        if not self.speech:
            # anything in (brackets), such as the shop price, is shown on screen but never read aloud
            spoken = re.sub(r"\s*\([^)]*\)", "", self.text)
            lines = [ln.replace("*", "").strip() for ln in spoken.splitlines() if ln.strip()]
            self.speech = " ".join(ln if ln[-1] in ".?!।:" else ln + "." for ln in lines).replace(":.", ":")


class OrderDialog:
    def __init__(self, cat=None, prices=None, require_payment=False, upi_enabled=False):
        self.require_payment = require_payment    # web chat: ask Cash on Delivery / UPI before the order is final
        self.upi_enabled = upi_enabled
        self.cat = cat or load_catalog()
        self.prices = prices or load_prices()
        self.sessions: dict[str, dict] = {}

    # --- public ---
    def active(self, phone: str) -> bool:
        return phone in self.sessions

    def wants(self, phone: str, text: str) -> bool:
        """True if this dialog should handle the message: a session is open, or the text lists groceries."""
        return self.active(phone) or classify(text, self.cat).intent == "order"

    def start(self, phone: str, lang: str = "en") -> DialogReply:
        self.sessions[phone] = {"stage": "collect", "order": {}, "queue": [], "todo": [], "lang": lang}
        return DialogReply(t("ask_order", lang))

    def load_order(self, phone: str, order: dict, lang: str = "en") -> DialogReply:
        """Reorder: start a fresh basket from an earlier order and show it for confirmation."""
        s = {"stage": "confirm", "order": {k: dict(v) for k, v in order.items()}, "queue": [], "todo": [], "lang": lang}
        self.sessions[phone] = s
        return self._list(s)

    def edit(self, phone: str, op: str, item_id: str | None = None) -> DialogReply:
        """Basket buttons: inc, dec, remove one item, or clear all. Same session as voice and text, so they stay consistent."""
        s = self.sessions.get(phone)
        if not s or s["stage"] not in ("confirm", "collect") or not s["order"]:
            return DialogReply(t("basket_empty", s["lang"] if s else "en"))
        lang = s["lang"]
        if op == "clear":
            s.update(stage="collect", order={}, queue=[], todo=[])
            return DialogReply(t("basket_cleared", lang) + "\n" + t("ask_order", lang))
        if item_id not in s["order"]:
            return DialogReply(t("not_in_basket", lang))
        cur = s["order"][item_id]
        step = float(self.prices.varieties[item_id].get("pack_amount") or 1)
        new = cur["qty"] + step if op == "inc" else cur["qty"] - step if op == "dec" else 0
        if new <= 0.0005:
            s["order"].pop(item_id)
            if not s["order"]:
                s.update(stage="collect", queue=[], todo=[])
                return DialogReply(t("removed_items", lang, items=self._name(s, item_id)) + "\n" + t("list_empty", lang))
            return DialogReply(t("removed_items", lang, items=self._name(s, item_id)) + "\n\n" + self._list(s).text)
        s["order"][item_id] = {"qty": round(new, 3), "unit": cur["unit"]}
        return self._list(s)

    def handle(self, phone: str, text: str, lang: str | None = None) -> DialogReply:
        if phone not in self.sessions:
            self.start(phone, lang or detect_language(text) or "en")
        s = self.sessions[phone]
        s["lang"] = lang or detect_language(text, s["lang"]) or s["lang"]
        tokens = self.cat.tokenize(text)
        if tokens and tokens[0] in STOP_WORDS and len(tokens) <= 2:
            del self.sessions[phone]
            return DialogReply(t("stopped", s["lang"]), cancelled=True)
        if s["stage"] in ("collect", "confirm"):
            reply = self._command(phone, s, text, tokens)
            if reply is not None:
                return reply
        return getattr(self, "_" + s["stage"])(phone, s, text, tokens)

    # --- helpers ---
    def _name(self, s, item_id):
        return self.cat.name(item_id, s["lang"])

    def _add_order(self, s, item_id, qty, unit):
        old = s["order"].get(item_id)
        s["order"][item_id] = {"qty": round(qty + (old["qty"] if old else 0), 3), "unit": unit}

    def _per(self, s, vid):
        return self.prices.price_label(vid, s["lang"])

    def _list(self, s, menu_key="confirm_menu") -> DialogReply:
        lang, lines = s["lang"], []
        shop = group = Decimal(0)
        for n, (vid, v) in enumerate(s["order"].items(), 1):
            c = self.prices.cost(vid, v["qty"])
            shop, group = shop + c.shop, group + c.group
            lines.append(f"{n}. {self._name(s, vid)} - {qty_text(v['qty'], v['unit'], lang)} - ₹{money(c.group)}")
        parts = [t("list_title", lang)] + lines
        parts += [t("list_total", lang, shop=money(shop), group=money(group)), "", t(menu_key, lang)]
        s["stage"] = "confirm"
        return DialogReply("\n".join(parts))

    def _ask_variety(self, s) -> DialogReply:
        lang, cid = s["lang"], s["todo"][0]["id"]
        cname = self.cat.name(cid, lang)
        lines, images = [], []
        for n, vid in enumerate(self.prices.varieties_of(cid), 1):
            v = self.prices.varieties[vid]
            best = v["best"] if v["best"] is not None else v["shop_avg"]
            lines.append(t("variety_line", lang, n=n, name=self._name(s, vid), per=self._per(s, vid),
                           shop=money(Decimal(str(v["shop_avg"]))), group=money(Decimal(str(best)))))
            images.append((vid, image_path(vid), lines[-1]))
        s["stage"] = "variety"
        return DialogReply(t("ask_variety", lang, category=cname) + "\n" + "\n".join(lines), images=images)

    def _next_missing(self, s) -> DialogReply:
        if s["todo"]:
            return self._ask_variety(s)
        if s["queue"]:
            s["stage"] = "qty"
            return DialogReply(t("ask_qty", s["lang"], item=self._name(s, s["queue"][0])))
        return self._list(s)

    def _take(self, s, items, missing):
        """Sort what was heard: varieties go on the order, categories (rice, tea ...) wait for a variety choice."""
        for iid, v in items.items():
            if self.prices.is_category(iid):
                s["todo"].append({"id": iid, "qty": v["qty"], "unit": v["unit"]})
            else:
                self._add_order(s, iid, v["qty"], v["unit"])
        for iid in missing:
            if self.prices.is_category(iid):
                s["todo"].append({"id": iid, "qty": None, "unit": None})
            elif iid not in items and iid not in s["queue"]:
                s["queue"].append(iid)

    def _variety(self, phone, s, text, tokens):
        job = s["todo"][0]
        options = self.prices.varieties_of(job["id"])
        vid = None
        pick = self._pick(tokens, tuple(range(1, len(options) + 1)))
        if pick:
            vid = options[pick - 1]
        else:
            found = [i.item_id for i in extract(text, self.cat).items] + extract(text, self.cat).missing_qty
            found += [i for _, _, i in self.cat.find_items(tokens)]
            vid = next((i for i in found if i in options), None)
        if vid is None:
            return DialogReply(t("variety_again", s["lang"]) + "\n" + self._ask_variety(s).text, images=self._ask_variety(s).images)
        s["todo"].pop(0)
        if job["qty"] is None:
            if vid not in s["queue"]:
                s["queue"].append(vid)
        else:
            unit = self.prices.varieties[vid]["unit"]
            self._add_order(s, vid, job["qty"], unit)
        return self._next_missing(s)

    def _pick(self, tokens, valid):
        if len(tokens) != 1:
            return None
        word = tokens[0]
        value = self.cat.parse_number(word)
        if value is not None and float(value).is_integer() and int(value) in valid:
            return int(value)
        return None

    def _again(self, s, valid):
        return DialogReply(t("pick_again", s["lang"], options=", ".join(map(str, valid))))

    def _read(self, text):
        text = text.replace("\u200c", "").replace("\u200d", "")
        ex = classify(text, self.cat)
        if ex.intent != "order":
            return {}, []
        return ({i.item_id: {"qty": i.qty, "unit": i.unit} for i in ex.extraction.items},
                list(ex.extraction.missing_qty))

    def rejects(self, text: str) -> list[tuple[str, str]]:
        """Words in the text that are not on the menu: [('unavailable'|'non_grocery', word)]. Items that match the
        catalogue are never listed here, so nothing is ever substituted."""
        tokens = self.cat.correct(self.cat.tokenize(text))
        skip = set()
        for a, b, _ in self.cat.find_items(tokens):
            skip.update(range(a, b))
        return classify_tokens(tokens, skip)

    def refusal(self, text: str, lang: str) -> str | None:
        found = self.rejects(text)
        if not found:
            return None
        return t("non_grocery" if any(k == "non_grocery" for k, _ in found) else "not_available", lang)

    def _with_refusal(self, reply: DialogReply, note: str | None) -> DialogReply:
        if note:
            reply.text = note + "\n\n" + reply.text
            reply.speech = ""
            reply.__post_init__()
        return reply

    # --- basket commands (work while the list is on screen, in any language) ---
    def _find_in_order(self, s, text):
        """Resolve the item named in the text to ids in the basket. Returns (ids, ambiguous_names)."""
        ex = extract(text, self.cat)
        named = [i.item_id for i in ex.items] + list(ex.missing_qty)
        ids = []
        for iid in named:
            if self.prices.is_category(iid):
                ids += [v for v in self.prices.varieties_of(iid) if v in s["order"]]
            elif iid in s["order"]:
                ids.append(iid)
        ids = list(dict.fromkeys(ids))
        return ids, ex

    def _command(self, phone, s, text, tokens):
        lang, tset = s["lang"], set(tokens)
        padded = " " + " ".join(tokens) + " "
        items, missing = self._read(text)
        ex0 = extract(text, self.cat)
        if ex0.items or ex0.missing_qty:
            items, missing = items or {i.item_id: {} for i in ex0.items}, missing or list(ex0.missing_qty)
        if items or missing:
            if tset & (INC_WORDS | DEC_WORDS | SET_WORDS) and s["order"]:
                return self._modify(s, text, tset)
            if tset & REMOVE_ITEM_WORDS and s["order"]:
                ids, _ = self._find_in_order(s, text)
                if not ids:
                    return DialogReply(t("not_in_basket", lang))
                for i in ids:
                    s["order"].pop(i, None)
                note = t("removed_items", lang, items=", ".join(self._name(s, i) for i in ids))
                if not s["order"]:
                    s.update(stage="collect", queue=[], todo=[])
                    return DialogReply(note + "\n" + t("list_empty", lang))
                return DialogReply(note + "\n\n" + self._list(s).text)
            if s["stage"] == "confirm":                     # "add one litre milk" while the list is showing
                note = self.refusal(text, lang)
                before = set(s["order"])
                self._take(s, items, missing)
                reply = self._next_missing(s)
                return self._with_refusal(reply, note)
            return None
        if s["stage"] == "confirm" and len(tokens) == 1:   # menu numbers and one-word answers go to _confirm
            return None
        if s["stage"] == "confirm" and self.refusal(text, lang):
            return DialogReply(self.refusal(text, lang) + "\n\n" + t("confirm_menu", lang))
        if any(f" {p} " in padded for p in CHECKOUT):
            if not s["order"]:
                return DialogReply(t("basket_empty", lang))
            return self._checkout(s)
        if tset & {"clear"} or any(f" {p} " in padded for p in CLEAR_WORDS):
            s.update(stage="collect", order={}, queue=[], todo=[])
            return DialogReply(t("basket_cleared", lang) + "\n" + t("ask_order", lang))
        if any(f" {p} " in padded for p in TOTAL_WORDS) or tset & BILL_WORDS:
            if not s["order"]:
                return DialogReply(t("basket_empty", lang))
            return DialogReply(self._bill(s) + "\n\n" + t("confirm_menu", lang))
        return None

    def _modify(self, s, text, tset):
        lang = s["lang"]
        ids, ex = self._find_in_order(s, text)
        if not ids:
            return DialogReply(t("not_in_basket", lang))
        if len(ids) > 1:
            return DialogReply(t("which_one", lang, names=", ".join(self._name(s, i) for i in ids)))
        vid = ids[0]
        cur = s["order"][vid]
        spec = self.prices.varieties[vid]
        step = float(spec.get("pack_amount") or 1)
        got = next((i for i in ex.items if i.item_id == vid or self.prices.is_category(i.item_id)), None)
        qty = got.qty if got else None
        if tset & SET_WORDS and qty is not None:
            new = qty
        elif tset & DEC_WORDS:
            new = cur["qty"] - (qty if qty is not None else step)
        else:
            new = cur["qty"] + (qty if qty is not None else step)
        if new <= 0.0005:
            s["order"].pop(vid)
            if not s["order"]:
                s.update(stage="collect", queue=[], todo=[])
                return DialogReply(t("removed_items", lang, items=self._name(s, vid)) + "\n" + t("list_empty", lang))
            return DialogReply(t("removed_items", lang, items=self._name(s, vid)) + "\n\n" + self._list(s).text)
        s["order"][vid] = {"qty": round(new, 3), "unit": cur["unit"]}
        note = t("qty_changed", lang, name=self._name(s, vid), qty=qty_text(s["order"][vid]["qty"], cur["unit"], lang))
        return DialogReply(note + "\n\n" + self._list(s).text)

    def _checkout(self, s):
        if not self.require_payment:
            order = s["order"]
            return DialogReply(t("order_done", s["lang"]), done=True, order=order)
        s["stage"] = "payment"
        return DialogReply(t("pay_menu", s["lang"]))

    def _payment(self, phone, s, text, tokens):
        tset = set(tokens)
        pick = self._pick(tokens, (1, 2))
        method = "cod" if pick == 1 or tset & COD_WORDS or "cash on delivery" in text.lower() else \
                 "upi" if pick == 2 or tset & UPI_WORDS else None
        if method is None:
            if tset & CHANGE_WORDS or tset & {"back"}:
                return self._list(s)
            return DialogReply(t("pay_menu", s["lang"]))
        if method == "upi" and not self.upi_enabled:
            return DialogReply(t("pay_upi_off", s["lang"]))
        lang, order = s["lang"], s["order"]
        del self.sessions[phone]
        return DialogReply(t("order_placed_cod" if method == "cod" else "order_placed_upi", lang),
                           done=True, order=order, payment=method)

    # --- stages ---
    def _collect(self, phone, s, text, tokens):
        items, missing = self._read(text)
        note = self.refusal(text, s["lang"])
        if not items and not missing:
            return DialogReply(note or t("no_items", s["lang"]))
        s.update(order={}, queue=[], todo=[])
        self._take(s, items, missing)
        return self._with_refusal(self._next_missing(s), note)

    def _qty(self, phone, s, text, tokens):
        item_id = s["queue"][0]
        found = extract(f"{text} {self.cat.name(item_id, 'en')}", self.cat).items
        if not found:
            return DialogReply(t("ask_qty", s["lang"], item=self._name(s, item_id)))
        self._add_order(s, item_id, found[0].qty, found[0].unit)
        s["queue"].pop(0)
        return self._next_missing(s)

    def _bill(self, s) -> str:
        """Bill estimate: shop price (average of the sheet's low and high) against the best distributor price."""
        lang, lines = s["lang"], []
        shop = group = Decimal(0)
        for n, (vid, v) in enumerate(s["order"].items(), 1):
            c = self.prices.cost(vid, v["qty"])
            shop, group = shop + c.shop, group + c.group
            lines.append(t("bill_line", lang, n=n, name=self._name(s, vid), qty=qty_text(v["qty"], v["unit"], lang),
                           shop=money(c.shop), group=money(c.group)))
        saved = shop - group
        if saved > 0:
            total = t("bill_total", lang, shop=money(shop), group=money(group), saved=money(saved),
                      pct=f"{saved / shop * 100:.0f}")
        else:
            total = t("bill_total_nosave", lang, shop=money(shop), group=money(group))
        return "\n".join([t("bill_title", lang)] + lines + [total, t("bill_note", lang)])

    def _confirm(self, phone, s, text, tokens):
        """1 confirm, 2 repeat the list, 3 change, 4 show the bill."""
        pick = self._pick(tokens, (1, 2, 3, 4))
        if pick is None and len(tokens) == 1:
            w = tokens[0]
            pick = 1 if w in OK_WORDS else 2 if w in REPEAT_WORDS else 3 if w in CHANGE_WORDS else \
                4 if w in BILL_WORDS else None
        if pick == 1:
            if self.require_payment:
                return self._checkout(s)
            lang, order = s["lang"], s["order"]
            del self.sessions[phone]
            return DialogReply(t("order_done", lang), done=True, order=order)
        if pick == 2:
            return self._list(s)
        if pick == 3:
            s["stage"] = "change"
            return DialogReply(t("change_menu", s["lang"]))
        if pick == 4:
            return DialogReply(self._bill(s) + "\n\n" + t("confirm_menu", s["lang"]))
        return self._again(s, (1, 2, 3, 4))

    def _change(self, phone, s, text, tokens):
        pick = self._pick(tokens, (1, 2, 3, 4))
        if pick == 1:
            s["stage"] = "add"
            return DialogReply(t("ask_add", s["lang"]))
        if pick == 2:
            s["stage"] = "remove"
            return DialogReply(t("ask_remove", s["lang"]))
        if pick == 3:
            s.update(stage="collect", order={}, queue=[], todo=[])
            return DialogReply(t("ask_order", s["lang"]))
        if pick == 4:
            return self._list(s)
        return self._again(s, (1, 2, 3, 4))

    def _add(self, phone, s, text, tokens):
        items, missing = self._read(text)
        note = self.refusal(text, s["lang"])
        if not items and not missing:
            return DialogReply(note or t("no_items", s["lang"]))
        self._take(s, items, missing)
        return self._with_refusal(self._next_missing(s), note)

    def _remove(self, phone, s, text, tokens):
        ex = extract(text, self.cat)
        ids = [i.item_id for i in ex.items] + ex.missing_qty
        for cid in [i for i in ids if self.prices.is_category(i)]:  # 'remove rice' removes every rice on the list
            ids += [v for v in self.prices.varieties_of(cid) if v in s["order"]]
        gone = [i for i in dict.fromkeys(ids) if s["order"].pop(i, None) is not None]
        if not gone:
            return DialogReply(t("remove_none", s["lang"]) + "\n" + t("ask_remove", s["lang"]))
        note = t("removed_items", s["lang"], items=", ".join(self._name(s, i) for i in gone))
        if not s["order"]:
            s.update(stage="collect", queue=[], todo=[])
            return DialogReply(note + "\n" + t("list_empty", s["lang"]) + "\n" + t("ask_order", s["lang"]))
        reply = self._list(s)
        return DialogReply(note + "\n\n" + reply.text)


def save_confirmed(store, phone: str, village: str, order: dict, cat=None) -> dict:
    """Store a confirmed order. Items that exist in the database catalogue join the village basket; the whole order is
    also logged as one 'order_confirmed' event (used when the database still has the old catalogue)."""
    cat = cat or load_catalog()
    known = store.get_items()
    basket = [{"item_id": k, "qty": v["qty"], "unit": v["unit"], "confidence": 1.0} for k, v in order.items() if k in known]
    if basket:
        store.add_order_items(phone, basket, village)
    lines = [f"{cat.name(k)}: {qty_text(v['qty'], v['unit'])}" for k, v in order.items()]
    store.log_event(phone, "order_confirmed", f"{village}; " + "; ".join(lines))
    return {"lines": lines, "basket": basket}
