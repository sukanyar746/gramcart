import csv
import os
import subprocess
import sys
import tempfile
import unittest

from app.cycle import settle
from app.pipeline import Bot
from app.storage import Store

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def order(bot, phone, text):
    bot.handle(phone, text)
    bot.handle(phone, "1")


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.dir.name, "test.sqlite")

    def tearDown(self):
        self.dir.cleanup()

    def test_data_survives_restart(self):
        bot = Bot(Store(self.path))
        order(bot, "p1", "5 kg rice")
        bot.store.db.close()
        again = Store(self.path)                      # new process, same file
        self.assertEqual(again.basket("HOSAHALLI-01")["totals"], {"rice": 5})

    def test_catalog_and_distributors_live_in_tables(self):
        store = Store(self.path)
        store.ensure_seeded()
        self.assertIn("rice", store.get_items())
        self.assertGreaterEqual(len(store.get_distributors()), 3)
        store.ensure_seeded()                          # second call must not duplicate
        self.assertEqual(len(store.get_items()), 11)

    def test_real_price_changes_the_bill_and_clears_placeholder_warning(self):
        bot = Bot(Store(self.path))
        order(bot, "p1", "10 kg rice")
        first = settle(bot.store, None, "HOSAHALLI-01", close=False)
        self.assertEqual(first.placeholder_prices, ["rice"])
        bot.store.set_price("rice", 70, 60, "Test kirana and wholesaler, 4 Dec 2026")
        second = settle(bot.store, None, "HOSAHALLI-01", close=False)
        self.assertEqual(second.placeholder_prices, [])
        self.assertEqual(second.bills["p1"].local_cost, 700)
        self.assertNotEqual(first.bills["p1"].pay, second.bills["p1"].pay)

    def test_price_needs_a_source_and_valid_values(self):
        store = Store(self.path)
        store.ensure_seeded()
        with self.assertRaises(ValueError):
            store.set_price("rice", 60, 50, "")
        with self.assertRaises(ValueError):
            store.set_price("rice", -1, 50, "shop")
        with self.assertRaises(KeyError):
            store.set_price("gold", 60, 50, "shop")

    def test_price_history_is_kept(self):
        store = Store(self.path)
        store.ensure_seeded()
        store.set_price("rice", 60, 52, "shop A, 1 Dec")
        store.set_price("rice", 62, 53, "shop A, 4 Dec")
        self.assertEqual([h["local_price"] for h in store.price_history("rice")], [60, 62])

    def test_settled_cycle_is_saved_with_quotes_and_bills(self):
        bot = Bot(Store(self.path))
        order(bot, "p1", "5 kg rice")
        order(bot, "p2", "3 kg sugar")
        result = settle(bot.store, None, "HOSAHALLI-01")
        saved = bot.store.cycles("HOSAHALLI-01")
        self.assertEqual(len(saved), 1)
        self.assertEqual(len(bot.store.bills_for_cycle(result.cycle_id)), 2)
        bot.store.mark_paid(result.cycle_id, "p1", "cod")
        paid = [b for b in bot.store.bills_for_cycle(result.cycle_id) if b["paid"]]
        self.assertEqual([b["payment_mode"] for b in paid], ["cod"])

    def test_csv_import_accepts_sourced_rows_and_rejects_unsourced(self):
        csv_path = os.path.join(self.dir.name, "prices.csv")
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["item_id", "local_price", "wholesale_ref", "source"])
            w.writerow(["rice", 61, 53, "Kirana X and wholesaler Y, 4 Dec"])
            w.writerow(["sugar", 47, 42, ""])          # no source: must be rejected
        run = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "import_prices.py"), csv_path,
                              "--db", self.path], capture_output=True, text=True)
        self.assertEqual(run.returncode, 1)
        self.assertIn("REJECTED", run.stdout)
        items = Store(self.path).get_items()
        self.assertEqual(items["rice"]["local_price"], 61)
        self.assertEqual(items["rice"]["price_source"], "Kirana X and wholesaler Y, 4 Dec")
        self.assertEqual(items["sugar"]["price_source"], "placeholder")


if __name__ == "__main__":
    unittest.main()
