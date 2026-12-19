"""Create or refresh the database.  Usage: python scripts/seed.py [--db punarkoota.sqlite]

- Creates tables if missing and loads the starter catalog and mock distributors into EMPTY tables.
- Always syncs item names, units and aliases from data/catalog.json (prices are never overwritten).
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.catalog import load_json          # noqa: E402
from app.storage import DEFAULT_DB_PATH, Store  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--db", default=DEFAULT_DB_PATH)
args = ap.parse_args()

store = Store(args.db)
store.ensure_seeded()
n = store.seed_items(load_json("catalog.json")["items"], sync_definitions=True)
placeholders = [i for i, v in store.get_items().items() if v["price_source"] == "placeholder"]
print(f"Database {args.db}: {n} items, {len(store.get_distributors())} distributors.")
print(f"{len(placeholders)} items still use PLACEHOLDER prices: {', '.join(placeholders)}")
