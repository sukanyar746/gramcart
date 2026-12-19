"""Message handler: text in, reply out. Works the same for WhatsApp, Telegram or the demo CLI."""
from __future__ import annotations

from dataclasses import dataclass, asdict, field

from .catalog import Catalog
from .intent import classify, detect_language
from .messages import fmt_items, t
from .storage import DEFAULT_VILLAGE, Store

YES = {"1", "yes", "y", "haan", "ha", "haa", "howdu", "avunu", "sari", "ok", "okay", "ಹೌದು", "అవును", "సరే"}
NO = {"2", "no", "n", "nahi", "illa", "kaadu", "beda", "ಇಲ್ಲ", "కాదు"}


@dataclass
class Reply:
    text: str
    intent: str
    data: dict = field(default_factory=dict)


class Bot:
    def __init__(self, store: Store, catalog: Catalog | None = None):
        self.store = store
        self.cat = catalog or Catalog.from_store(store)

    def handle(self, phone: str, text: str, lang: str | None = None, village: str = DEFAULT_VILLAGE) -> Reply:
        text = (text or "").strip()
        user = self.store.upsert_user(phone, village=village)
        new_lang = lang or detect_language(text) or user.get("lang") or "en"
        if new_lang != user.get("lang"):
            self.store.set_lang(phone, new_lang)
        lang = new_lang

        tokens = self.cat.tokenize(text)
        if self.store.get_pending(phone) and len(tokens) == 1:
            if tokens[0] in YES:
                return self._confirm(phone, lang, village)
            if tokens[0] in NO:
                return self._reject(phone, lang)

        cls = classify(text, self.cat)
        self.store.log_message(phone, text, cls.intent, cls.confidence)
        handler = getattr(self, f"_on_{cls.intent}", self._on_unclear)
        return handler(phone, lang, village, cls, text)

    # --- yes / no on a pending order ---
    def _confirm(self, phone, lang, village):
        items = self.store.get_pending(phone)
        self.store.add_order_items(phone, items, village)
        self.store.clear_pending(phone)
        households = self.store.basket(village)["households"]
        return Reply(t("confirmed", lang, households=households), "confirmed", {"households": households})

    def _reject(self, phone, lang):
        self.store.clear_pending(phone)
        return Reply(t("rejected", lang), "rejected")

    # --- intents ---
    def _on_order(self, phone, lang, village, cls, text):
        ex = cls.extraction
        if ex.items:
            items = [asdict(i) for i in ex.items]
            self.store.set_pending(phone, items)
            reply = t("confirm", lang, items=fmt_items(items, self.cat, lang))
            if ex.missing_qty:
                reply += "\n" + t("ask_qty", lang, item=self.cat.name(ex.missing_qty[0], lang))
            needs_check = any(i["confidence"] < 0.7 for i in items)
            return Reply(reply, "order", {"items": items, "needs_check": needs_check})
        item = self.cat.name(ex.missing_qty[0], lang)
        return Reply(t("ask_qty", lang, item=item), "order", {"missing_qty": ex.missing_qty})

    def _on_remove_items(self, phone, lang, village, cls, text):
        ids = [i.item_id for i in cls.extraction.items] + cls.extraction.missing_qty
        removed = self.store.remove_items(phone, ids)
        pending = [i for i in self.store.get_pending(phone) if i["item_id"] not in ids]
        self.store.set_pending(phone, pending) if pending else self.store.clear_pending(phone)
        if not removed and not pending:
            return Reply(t("nothing_to_remove", lang), "remove_items", {"removed": 0})
        remaining = self.store.user_items(phone)
        return Reply(t("removed", lang, items=fmt_items(remaining, self.cat, lang) or "-"),
                     "remove_items", {"removed": removed})

    def _on_cancel_order(self, phone, lang, village, cls, text):
        self.store.clear_pending(phone)
        n = self.store.cancel_orders(phone)
        return Reply(t("cancelled", lang), "cancel_order", {"cancelled_rows": n})

    def _on_order_status(self, phone, lang, village, cls, text):
        items = self.store.user_items(phone)
        households = self.store.basket(village)["households"]
        if not items:
            return Reply(t("status_empty", lang, households=households), "order_status")
        return Reply(t("status", lang, items=fmt_items(items, self.cat, lang), households=households),
                     "order_status")

    def _on_price_question(self, phone, lang, village, cls, text):
        items = self.store.user_items(phone)
        if not items:
            return Reply(t("price_generic", lang), "price_question")
        est = sum((self.cat.items[i["item_id"]]["local_price"] - self.cat.items[i["item_id"]]["wholesale_ref"])
                  * i["qty"] for i in items)
        return Reply(t("price", lang, estimate=max(0, round(est))), "price_question", {"estimate": est})

    def _on_greeting(self, phone, lang, village, cls, text):
        return Reply(t("greeting", lang), "greeting")

    def _on_chitchat(self, phone, lang, village, cls, text):
        return Reply(t("chitchat", lang), "chitchat")

    def _on_help(self, phone, lang, village, cls, text):
        self.store.log_event(phone, "help", text)
        return Reply(t("help", lang), "help")

    def _on_unsupported_item(self, phone, lang, village, cls, text):
        self.store.log_event(phone, "unsupported_item", text)
        return Reply(t("unsupported", lang), "unsupported_item")

    def _on_unclear(self, phone, lang, village, cls, text):
        return Reply(t("unclear", lang), "unclear")
