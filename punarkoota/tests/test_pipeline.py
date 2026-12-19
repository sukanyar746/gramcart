import unittest

from app.cycle import settle
from app.llm_backend import from_llm_json
from app.catalog import Catalog
from app.pipeline import Bot
from app.storage import Store


def new_bot():
    return Bot(Store(":memory:"))


class PipelineTests(unittest.TestCase):
    def test_order_needs_confirmation_before_it_counts(self):
        bot = new_bot()
        r = bot.handle("p1", "5 kg rice and 2 litres oil")
        self.assertEqual(r.intent, "order")
        self.assertEqual(bot.store.basket("HOSAHALLI-01")["households"], 0)
        r = bot.handle("p1", "1")
        self.assertEqual(r.intent, "confirmed")
        self.assertEqual(bot.store.basket("HOSAHALLI-01")["totals"], {"rice": 5, "cooking_oil": 2})

    def test_rejecting_discards_the_order(self):
        bot = new_bot()
        bot.handle("p1", "5 kg rice")
        r = bot.handle("p1", "2")
        self.assertEqual(r.intent, "rejected")
        self.assertEqual(bot.store.basket("HOSAHALLI-01")["totals"], {})

    def test_off_topic_never_creates_an_order(self):
        bot = new_bot()
        for msg in ["What are you doing?", "Who are you?", "Tell me a joke", "I need a TV", "hmm ...", ""]:
            bot.handle("p1", msg)
            self.assertEqual(bot.store.get_pending("p1"), [], msg)
        self.assertEqual(bot.store.basket("HOSAHALLI-01")["totals"], {})

    def test_chitchat_answers_and_steers_back(self):
        r = new_bot().handle("p1", "What are you doing?")
        self.assertEqual(r.intent, "chitchat")
        self.assertIn("rice", r.text)

    def test_unsupported_item_alerts_shopkeeper(self):
        bot = new_bot()
        bot.handle("p1", "I need a TV")
        self.assertEqual(len(bot.store.events("unsupported_item")), 1)

    def test_missing_quantity_asks_instead_of_guessing(self):
        bot = new_bot()
        r = bot.handle("p1", "I need rice")
        self.assertIn("How much", r.text)
        self.assertEqual(bot.store.get_pending("p1"), [])

    def test_language_follows_script_and_replies_in_it(self):
        bot = new_bot()
        r = bot.handle("p1", "ನನಗೆ ಐದು ಕೇಜಿ ಅಕ್ಕಿ ಬೇಕು")
        self.assertEqual(bot.store.get_user("p1")["lang"], "kn")
        self.assertIn("ಅಕ್ಕಿ", r.text)

    def test_remove_and_cancel(self):
        bot = new_bot()
        bot.handle("p1", "5 kg rice and 2 litres oil")
        bot.handle("p1", "1")
        r = bot.handle("p1", "Remove the oil")
        self.assertEqual(r.intent, "remove_items")
        self.assertEqual(bot.store.user_items("p1")[0]["item_id"], "rice")
        bot.handle("p1", "Cancel my order")
        self.assertEqual(bot.store.user_items("p1"), [])

    def test_full_cycle(self):
        bot = new_bot()
        for phone, msg, lang in [("p1", "5 kg rice and 2 litres oil", "en"),
                                 ("p2", "10 kg rice and 1 kg sugar", "en"),
                                 ("p3", "నాకు ఐదు కిలోల బియ్యం కావాలి", "te")]:
            bot.handle(phone, msg, lang=lang)
            bot.handle(phone, "1")
        result = settle(bot.store, bot.cat, "HOSAHALLI-01")
        self.assertEqual(result.totals["rice"], 20)
        self.assertEqual(set(result.bills), {"p1", "p2", "p3"})
        self.assertEqual(sum(b.delivery_share for b in result.bills.values()), result.chosen.delivery_fee)
        self.assertIn("₹", result.messages["p3"])  # Telugu bill
        self.assertEqual(bot.store.basket("HOSAHALLI-01")["totals"], {})  # cycle closed


class LlmValidatorTests(unittest.TestCase):
    cat = Catalog()

    def test_accepts_valid_output(self):
        r = from_llm_json({"items": [{"item_id": "rice", "qty": 5, "unit": "kg"}]}, self.cat)
        self.assertEqual(r.items[0].qty, 5)

    def test_rejects_invented_items_and_bad_quantities(self):
        for bad in ({"items": [{"item_id": "tv", "qty": 1, "unit": "kg"}]},
                    {"items": [{"item_id": "rice", "qty": -2, "unit": "kg"}]},
                    {"items": [{"item_id": "rice", "qty": "five", "unit": "kg"}]},
                    {"items": "rice"}, "rice"):
            self.assertIsNone(from_llm_json(bad, self.cat))


if __name__ == "__main__":
    unittest.main()
