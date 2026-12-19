import unittest

from app.billing import allocate, split_bill
from app.catalog import Catalog
from app.sourcing import get_quotes, pick_best

RAW = {
    "items": {"grain": {"name": {"en": "grain"}, "unit": "kg", "local_price": 100, "wholesale_ref": 88, "aliases": ["grain"]}},
    "units": {"kg": ["kg"]},
    "number_words": {"1": ["one"]},
}
CAT = Catalog(RAW)


class BillingTests(unittest.TestCase):
    def test_allocate_adds_up_exactly(self):
        for total in (0, 1, 7, 100, 1200):
            for weights in ([1, 1, 1], [5, 3, 2], [0, 0], [0.3, 0.3, 0.4]):
                self.assertEqual(sum(allocate(total, weights)), total)

    def test_pitch_example_40_households(self):
        # 40 households x Rs 800 local, 12% wholesale discount, 3% hub fee, Rs 1200 delivery
        by_user = {f"u{i}": {"grain": 8} for i in range(40)}
        bills, s = split_bill(by_user, {"grain": 88}, CAT, hub_fee_pct=0.03, delivery_fee=1200)
        self.assertEqual(s["local_total"], 32000)
        self.assertEqual(s["wholesale_total"], 28160)
        self.assertEqual(s["hub_fee_total"], 845)
        self.assertEqual(s["delivery_total"], 1200)
        self.assertEqual(s["saved_total"], 1795)
        self.assertEqual(round(s["saved_per_household"]), 45)

    def test_pay_is_sum_of_parts(self):
        by_user = {"a": {"grain": 3}, "b": {"grain": 7}}
        bills, _ = split_bill(by_user, {"grain": 88}, CAT, 0.03, 61)
        for b in bills.values():
            self.assertEqual(b.pay, b.wholesale_cost + b.hub_fee + b.delivery_share)
        self.assertEqual(sum(b.delivery_share for b in bills.values()), 61)


class SourcingTests(unittest.TestCase):
    def test_best_is_lowest_landed_cost_and_skips_overpriced(self):
        cat = Catalog()
        quotes = get_quotes({"rice": 20, "sugar": 5}, cat)
        best = pick_best(quotes)
        self.assertNotIn("Overpriced", best.name)
        overpriced = [q for q in quotes if "Overpriced" in q.name][0]
        self.assertTrue(overpriced.flags)
        self.assertLessEqual(best.landed_total, min(q.landed_total for q in quotes if not q.flags))

    def test_delivery_counts_in_landed_cost(self):
        quotes = get_quotes({"rice": 1}, Catalog())
        for q in quotes:
            self.assertAlmostEqual(q.landed_total, q.items_cost + q.delivery_fee, places=2)


if __name__ == "__main__":
    unittest.main()
