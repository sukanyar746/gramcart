import os
import sys
import tempfile
import unittest
from unittest import mock

from app import tts
from app.dialog import OrderDialog, save_confirmed
from app.grocery import load_catalog, load_prices
from app.pricing import qty_text
from app.storage import Store

CAT = load_catalog()
PRICES = load_prices()


def talk(messages, lang="en"):
    d = OrderDialog(CAT)
    return d, [d.handle("p", m, lang) for m in messages]


def lines(reply):
    return [ln.split(". ", 1)[1] for ln in reply.text.splitlines() if ln[:1].isdigit() and ". " in ln]


class ListingTest(unittest.TestCase):
    def test_items_without_variety_listed_with_price(self):
        _, r = talk(["1 kg sugar and 1 kg onion"])
        self.assertEqual(lines(r[0]), ["Sugar - 1 kg - ₹47", "Onion - 1 kg - ₹39"])

    def test_items_outside_the_sheet_are_ignored(self):
        for text in ["1 liter milk", "12 eggs", "1 kg urad dal", "what's the cost of 1 refrigerator", "how are you",
                     "मुझे एक मोबाइल चाहिए।", "आप कैसे हैं"]:
            _, r = talk([text])
            self.assertEqual(lines(r[0]), [], text)
            self.assertFalse(r[0].images, text)

    def test_chitchat_with_order(self):
        _, r = talk(["how are you? 2 kg sugar please"])
        self.assertEqual(lines(r[0]), ["Sugar - 2 kg - ₹94"])

    def test_named_variety_skips_the_question(self):
        _, r = talk(["2 kg basmati rice and 500 ml sunpure oil"])
        self.assertEqual(lines(r[0]), ["Basmati Rice - 2 kg - ₹276", "Sunpure Sunflower Oil - 500 ml - ₹77.50"])

    def test_other_languages(self):
        _, r = talk(["अरहर दाल 1 किलो"], "hi")
        self.assertTrue(r[0].images)  # toor dal has two varieties
        _, r = talk(["1 ಕೆಜಿ ಸಕ್ಕರೆ"], "kn")
        self.assertEqual(len(lines(r[0])), 1)


class VarietyTest(unittest.TestCase):
    def test_every_multi_variety_category_asks_with_pictures(self):
        for cid in PRICES.categories:
            _, r = talk([f"2 kg {CAT.name(cid, 'en')}"])
            self.assertEqual([v[0] for v in r[0].images], PRICES.varieties_of(cid), cid)
            for vid, path, caption in r[0].images:
                self.assertIsNotNone(path, f"no image for {vid}")
                self.assertTrue(path.exists())

    def test_choose_by_number(self):
        _, r = talk(["2 kg rice", "2"])
        self.assertEqual(lines(r[1]), ["Basmati Rice - 2 kg - ₹276"])

    def test_choose_by_name_and_keep_quantity(self):
        _, r = talk(["3 kg rice", "sona masoori"])
        self.assertEqual(lines(r[1]), ["Sona Masoori Rice - 3 kg - ₹207"])

    def test_bad_answer_asks_again(self):
        _, r = talk(["2 kg rice", "banana"])
        self.assertTrue(r[1].images)
        self.assertIn("number or the name", r[1].text)

    def test_no_quantity_asks_variety_then_quantity(self):
        _, r = talk(["I need rice", "3", "2 kg"])
        self.assertEqual(lines(r[2]), ["Idli Rice - 2 kg - ₹92"])

    def test_two_categories_asked_in_turn(self):
        _, r = talk(["1 kg rice and 1 litre oil", "1", "3"])
        self.assertEqual(lines(r[2]), ["Sona Masoori Rice - 1 kg - ₹69", "Freedom Sunflower Oil - 1 litre - ₹155"])


class PriceTest(unittest.TestCase):
    def test_quantity_multiplies_unit_price(self):
        c = PRICES.cost("basmati_rice", 2)
        self.assertEqual((c.shop, c.group), (300, 276))
        c = PRICES.cost("basmati_rice", 3)
        self.assertEqual((c.shop, c.group), (450, 414))

    def test_100g_packs(self):
        c = PRICES.cost("tata_tea", 0.25)  # 250 g = 2.5 packs of 100 g
        self.assertEqual((c.shop, c.group), (156.25, 140))
        c = PRICES.cost("tata_tea", 1)  # 1 kg = 10 packs
        self.assertEqual(c.group, 560)

    def test_units_are_converted(self):
        _, r = talk(["500 g sugar, 250 g tata tea, 2 packets of red label"])
        self.assertEqual(lines(r[0]), ["Sugar - 500 g - ₹23.50", "Tata Tea - 250 g - ₹140",
                                      "Red Label Tea - 200 g - ₹84"])

    def test_totals_in_list(self):
        _, r = talk(["2 kg basmati rice and 1 kg sugar"])
        self.assertIn("Total: ₹323 at the Punarkoota price (shop ₹352.50)", r[0].text)

    def test_bill(self):
        _, r = talk(["2 kg basmati rice", "4"])
        self.assertIn("Basmati Rice - 2 kg: Punarkoota price ₹276 (shop ₹300)", r[1].text)
        self.assertIn("save about ₹24 (8%)", r[1].text)
        self.assertIn("estimates", r[1].text)
        self.assertIn("Reply 1 to confirm", r[1].text)

    def test_qty_text(self):
        self.assertEqual(qty_text(0.25, "kg"), "250 g")
        self.assertEqual(qty_text(0.5, "litre"), "500 ml")
        self.assertEqual(qty_text(2, "kg"), "2 kg")


class ConfirmLoopTest(unittest.TestCase):
    def test_menu_repeats_until_confirmed(self):
        _, r = talk(["2 kg sugar", "2", "4", "7", "1"])
        self.assertIn("Your grocery list", r[1].text)
        self.assertIn("bill", r[2].text.lower())
        self.assertIn("Please reply with 1, 2, 3, 4", r[3].text)
        self.assertTrue(r[4].done)
        self.assertEqual(r[4].order, {"sugar": {"qty": 2, "unit": "kg"}})
        self.assertIn("confirmed", r[4].text)

    def test_change_add_and_remove(self):
        _, r = talk(["2 kg sugar", "3", "1", "1 kg onion", "3", "2", "sugar"])
        self.assertEqual(lines(r[3]), ["Sugar - 2 kg - ₹94", "Onion - 1 kg - ₹39"])
        self.assertEqual(lines(r[6]), ["Onion - 1 kg - ₹39"])

    def test_add_a_variety_item(self):
        _, r = talk(["2 kg sugar", "3", "1", "1 kg tea", "1"])
        self.assertTrue(r[3].images)
        self.assertEqual(lines(r[4])[1], "Tata Tea - 1 kg - ₹560")

    def test_remove_category_removes_its_varieties(self):
        _, r = talk(["2 kg basmati rice and 1 kg sugar", "3", "2", "rice"])
        self.assertEqual(lines(r[3]), ["Sugar - 1 kg - ₹47"])

    def test_spoken_answers(self):
        _, r = talk(["2 kg sugar", "ok"])
        self.assertTrue(r[1].done)
        _, r = talk(["2 kg sugar", "bill"])
        self.assertIn("Your bill", r[1].text)
        _, r = talk(["2 kg sugar", "repeat"])
        self.assertIn("Your grocery list", r[1].text)

    def test_stop(self):
        _, r = talk(["2 kg sugar", "stop"])
        self.assertTrue(r[1].cancelled)

    def test_messages_in_every_language(self):
        for lang in ("en", "kn", "te", "hi"):
            d = OrderDialog(CAT)
            start = d.start("p", lang)
            self.assertTrue(start.text and start.speech)
            for m in ("2 kg rice", "banana", "2", "4"):
                r = d.handle("p", m, lang)
                self.assertNotIn("{", r.text)

    def test_speech_has_no_symbols(self):
        _, r = talk(["2 kg sugar"])
        self.assertNotIn("*", r[0].speech)


class SaveTest(unittest.TestCase):
    def test_confirmed_order_is_logged(self):
        store = Store()
        store.ensure_seeded()
        out = save_confirmed(store, "p", "v", {"basmati_rice": {"qty": 2, "unit": "kg"}}, CAT)
        self.assertEqual(out["lines"], ["Basmati Rice: 2 kg"])
        self.assertEqual(store.events("order_confirmed")[0]["detail"], "v; Basmati Rice: 2 kg")


class TtsTest(unittest.TestCase):
    def test_request_and_decode(self):
        post = mock.Mock()
        post.return_value.json.return_value = {"audios": ["QUJD"]}
        with mock.patch.dict(sys.modules, {"requests": mock.Mock(post=post)}), \
                mock.patch.dict(os.environ, {"SARVAM_API_KEY": "dummy"}):
            self.assertEqual(tts.synthesize("hello", "kn", "mp3"), b"ABC")
        body = post.call_args.kwargs["json"]
        self.assertEqual((body["language_code"], body["output_audio_codec"]), ("kn-IN", "mp3"))

    def test_no_key_is_silent_not_a_crash(self):
        with mock.patch.dict(os.environ, {"SARVAM_API_KEY": ""}):
            with mock.patch("builtins.print"):
                self.assertFalse(tts.speak("hello"))


if __name__ == "__main__":
    unittest.main()
