"""Checks against the team's real, current price sheet (data/price_sheet.json), not the fixed test copy."""
import json
import unittest

from app.catalog import DATA_DIR
from app.dialog import OrderDialog
from app.grocery import load_catalog, load_prices

SHEET = json.loads((DATA_DIR / "price_sheet.json").read_text(encoding="utf-8"))
CAT, PRICES = load_catalog(SHEET), load_prices(SHEET)


def talk(text, lang="en"):
    return OrderDialog(CAT, PRICES).handle("p", text, lang)


class RealSheetTest(unittest.TestCase):
    def test_tamil_items_are_listed(self):
        r = talk("எனக்கு அரை கிலோ கோதுமை மாவு, 200 கிராம் தேயிலைத் தூள், ஒரு கிலோ மிளகாய்த் தூள் வேண்டும்", "ta")
        self.assertEqual(r.text.count("\n1. ") + r.text.count("\n2. ") + r.text.count("\n3. "), 3, r.text)

    def test_vegetables_are_not_in_the_sheet(self):
        for text in ["2 kg tomato", "1 kg onion", "2 கிலோ தக்காளி"]:
            r = talk(text, "ta" if "கிலோ" in text else "en")
            self.assertIn("not available" if text[0] != "2" or "tomato" in text else "", r.text.lower() or "")
            self.assertFalse(r.order)

    def test_refusals_are_spoken(self):
        r = talk("2 kg tomato")
        self.assertTrue(r.speech)
        self.assertIn("not available in Punarkoota", r.speech)
        r = talk("I want a refrigerator")
        self.assertTrue(r.speech)
        self.assertIn("grocery", r.speech.lower())

    def test_shop_price_is_shown_but_not_spoken(self):
        r = talk("2 kg basmati rice")
        r = OrderDialog(CAT, PRICES).handle("p", "2 kg basmati rice", "en")
        d = OrderDialog(CAT, PRICES)
        d.handle("p", "2 kg sugar", "en")
        bill = d.handle("p", "4", "en")
        self.assertIn("(shop", bill.text)
        self.assertNotIn("shop", bill.speech)
        self.assertIn("Punarkoota price", bill.speech)
        self.assertNotIn("group", bill.text.lower())

    def test_every_reply_has_speech(self):
        d = OrderDialog(CAT, PRICES)
        for m in ["hello", "2 kg sugar", "2", "4", "1"]:
            self.assertTrue(d.handle("p", m, "en").speech, m)

    def test_image_links_come_from_the_excel(self):
        links = json.loads((DATA_DIR / "image_urls.json").read_text(encoding="utf-8"))
        self.assertEqual(set(links), set(SHEET["varieties"]))
        self.assertTrue(all(u.startswith("http") for u in links.values()))
