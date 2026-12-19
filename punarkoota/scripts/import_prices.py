"""Import REAL prices from a CSV.  Usage: python scripts/import_prices.py data/prices.csv [--db ...]

CSV columns: item_id,local_price,wholesale_ref,source
Rows with an empty `source` are rejected, so every price can be traced (shop name and date).
"""
import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.storage import DEFAULT_DB_PATH, Store  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("csv_file")
ap.add_argument("--db", default=DEFAULT_DB_PATH)
args = ap.parse_args()

store = Store(args.db)
store.ensure_seeded()
ok, bad = 0, []
with open(args.csv_file, newline="", encoding="utf-8") as f:
    for n, row in enumerate(csv.DictReader(f), start=2):
        try:
            store.set_price(row["item_id"].strip(), float(row["local_price"]), float(row["wholesale_ref"]),
                            row.get("source", ""))
            ok += 1
        except (ValueError, KeyError) as exc:
            bad.append(f"line {n}: {exc}")
print(f"Imported {ok} prices.")
for msg in bad:
    print("REJECTED", msg)
sys.exit(1 if bad else 0)
