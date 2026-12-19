import unittest

from app.catalog import Catalog
from app.extract import extract

CAT = Catalog()


def lines(text):
    return {i.item_id: (i.qty, i.unit) for i in extract(text, CAT).items}


class ExtractTests(unittest.TestCase):
    def test_english(self):
        self.assertEqual(lines("5 kg rice and 2 litres oil"),
                         {"rice": (5, "kg"), "cooking_oil": (2, "litre")})

    def test_hinglish(self):
        self.assertEqual(lines("Mujhe do kilo cheeni aur ek litre tel chahiye"),
                         {"sugar": (2, "kg"), "cooking_oil": (1, "litre")})

    def test_kannada_roman(self):
        self.assertEqual(lines("Nanage aidu kg akki mattu eradu litre adige enne beku"),
                         {"rice": (5, "kg"), "cooking_oil": (2, "litre")})

    def test_telugu_roman(self):
        self.assertEqual(lines("Naaku aidu kilo biyyam, moodu litres noone kavali"),
                         {"rice": (5, "kg"), "cooking_oil": (3, "litre")})

    def test_kannada_script(self):
        self.assertEqual(lines("ನನಗೆ ಐದು ಕೇಜಿ ಅಕ್ಕಿ ಮತ್ತು ಎರಡು ಲೀಟರ್ ಅಡುಗೆ ಎಣ್ಣೆ ಬೇಕು"),
                         {"rice": (5, "kg"), "cooking_oil": (2, "litre")})

    def test_telugu_script(self):
        self.assertEqual(lines("నాకు ఐదు కిలోల బియ్యం, మూడు లీటర్ల నూనె కావాలి"),
                         {"rice": (5, "kg"), "cooking_oil": (3, "litre")})

    def test_item_first_order(self):
        self.assertEqual(lines("rice 5 kg and sugar 2 kg"), {"rice": (5, "kg"), "sugar": (2, "kg")})

    def test_attached_unit_and_grams(self):
        self.assertEqual(lines("5kg rice and 500 gram salt"), {"rice": (5, "kg"), "salt": (0.5, "kg")})

    def test_half_and_decimal(self):
        self.assertEqual(lines("half kilo sugar, 1.5 kg onion"), {"sugar": (0.5, "kg"), "onion": (1.5, "kg")})

    def test_coconut_oil_beats_plain_oil(self):
        self.assertEqual(lines("2 litre coconut oil"), {"coconut_oil": (2, "litre")})

    def test_missing_quantity_is_reported_not_guessed(self):
        r = extract("I need rice", CAT)
        self.assertEqual(r.items, [])
        self.assertEqual(r.missing_qty, ["rice"])

    def test_unit_assumed_lowers_confidence(self):
        r = extract("2 sugar", CAT)
        self.assertEqual(r.items[0].unit, "kg")
        self.assertLess(r.items[0].confidence, 0.8)

    def test_unknown_item_not_invented(self):
        self.assertEqual(extract("2 kg mangoes", CAT).items, [])

    def test_duplicates_are_merged(self):
        self.assertEqual(lines("2 kg rice and 3 kg rice"), {"rice": (5, "kg")})


if __name__ == "__main__":
    unittest.main()
