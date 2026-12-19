"""SQLite storage for users, confirmed orders, message logs and shopkeeper alerts."""
from __future__ import annotations

import json
import os
import sqlite3
import time

from .catalog import load_json

DEFAULT_VILLAGE = "HOSAHALLI-01"
DEFAULT_DB_PATH = os.environ.get("DATABASE_PATH", "punarkoota.sqlite")


class Store:
    def __init__(self, path: str = ":memory:"):
        """path=':memory:' is for tests only. Real runs use a file (see DATABASE_PATH)."""
        self.path = path
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                phone TEXT PRIMARY KEY, name TEXT, lang TEXT DEFAULT 'en',
                village TEXT, pending_json TEXT);
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT, phone TEXT, item_id TEXT,
                qty REAL, unit TEXT, status TEXT DEFAULT 'open', village TEXT, created_at REAL);
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT, phone TEXT, text TEXT,
                intent TEXT, confidence REAL, created_at REAL);
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT, phone TEXT, kind TEXT,
                detail TEXT, created_at REAL);
            CREATE TABLE IF NOT EXISTS items (
                item_id TEXT PRIMARY KEY, name_json TEXT NOT NULL, unit TEXT NOT NULL,
                local_price REAL NOT NULL, wholesale_ref REAL NOT NULL, aliases_json TEXT NOT NULL,
                price_source TEXT NOT NULL DEFAULT 'placeholder', updated_at REAL);
            CREATE TABLE IF NOT EXISTS price_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT, item_id TEXT, local_price REAL,
                wholesale_ref REAL, source TEXT, recorded_at REAL);
            CREATE TABLE IF NOT EXISTS distributors (
                id TEXT PRIMARY KEY, name TEXT NOT NULL, price_multiplier REAL NOT NULL,
                delivery_fee REAL NOT NULL, active INTEGER NOT NULL DEFAULT 1);
            CREATE TABLE IF NOT EXISTS cycles (
                id INTEGER PRIMARY KEY AUTOINCREMENT, village TEXT, chosen TEXT, totals_json TEXT,
                summary_json TEXT, placeholder_prices_json TEXT, closed_at REAL);
            CREATE TABLE IF NOT EXISTS quotes (
                id INTEGER PRIMARY KEY AUTOINCREMENT, cycle_id INTEGER, distributor TEXT,
                items_cost REAL, delivery_fee REAL, landed_total REAL, flags_json TEXT);
            CREATE TABLE IF NOT EXISTS bills (
                id INTEGER PRIMARY KEY AUTOINCREMENT, cycle_id INTEGER, phone TEXT,
                local_cost INTEGER, wholesale_cost INTEGER, hub_fee INTEGER, delivery_share INTEGER,
                pay INTEGER, saved INTEGER, paid INTEGER NOT NULL DEFAULT 0, payment_mode TEXT);
            """
        )
        self._migrate()

    def _add_cols(self, table: str, cols: dict) -> None:
        have = {r[1] for r in self.db.execute(f"PRAGMA table_info({table})")}
        for name, ddl in cols.items():
            if name not in have:
                self.db.execute(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")

    def _migrate(self) -> None:
        """Extend the existing tables with new columns (old databases keep working). Portal tables live in app/portal.py."""
        self._add_cols("items", {"category": "TEXT DEFAULT 'other'", "group_id": "TEXT", "pack_amount": "REAL DEFAULT 1",
                                 "description": "TEXT DEFAULT ''", "image": "TEXT", "active": "INTEGER DEFAULT 1",
                                 "created_at": "REAL"})
        self._add_cols("distributors", {"contact_person": "TEXT", "phone": "TEXT", "address": "TEXT",
                                        "service_villages": "TEXT DEFAULT ''", "min_order_value": "REAL DEFAULT 0",
                                        "status": "TEXT DEFAULT 'active'", "demo": "INTEGER DEFAULT 0"})
        self._add_cols("bills", {"payment_choice": "TEXT", "collected": "INTEGER NOT NULL DEFAULT 0"})
        self._add_cols("cycles", {"delivery_status": "TEXT DEFAULT 'pending'", "basket_id": "INTEGER",
                                  "distributor_id": "TEXT"})
        self.db.commit()

    # users
    def upsert_user(self, phone: str, village: str = DEFAULT_VILLAGE, name: str | None = None) -> dict:
        self.db.execute("INSERT OR IGNORE INTO users (phone, village, name) VALUES (?, ?, ?)", (phone, village, name))
        self.db.commit()
        return self.get_user(phone)

    def get_user(self, phone: str) -> dict:
        row = self.db.execute("SELECT * FROM users WHERE phone = ?", (phone,)).fetchone()
        return dict(row) if row else {}

    def set_lang(self, phone: str, lang: str) -> None:
        self.db.execute("UPDATE users SET lang = ? WHERE phone = ?", (lang, phone))
        self.db.commit()

    # pending (waiting for yes/no)
    def set_pending(self, phone: str, items: list[dict]) -> None:
        self.db.execute("UPDATE users SET pending_json = ? WHERE phone = ?", (json.dumps(items), phone))
        self.db.commit()

    def get_pending(self, phone: str) -> list[dict]:
        row = self.db.execute("SELECT pending_json FROM users WHERE phone = ?", (phone,)).fetchone()
        return json.loads(row["pending_json"]) if row and row["pending_json"] else []

    def clear_pending(self, phone: str) -> None:
        self.db.execute("UPDATE users SET pending_json = NULL WHERE phone = ?", (phone,))
        self.db.commit()

    # orders
    def add_order_items(self, phone: str, items: list[dict], village: str) -> None:
        now = time.time()
        self.db.executemany(
            "INSERT INTO orders (phone, item_id, qty, unit, village, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            [(phone, i["item_id"], i["qty"], i["unit"], village, now) for i in items],
        )
        self.db.commit()

    def user_items(self, phone: str, status: str = "open") -> list[dict]:
        rows = self.db.execute(
            "SELECT item_id, SUM(qty) AS qty, unit FROM orders WHERE phone = ? AND status = ? "
            "GROUP BY item_id, unit ORDER BY item_id", (phone, status)).fetchall()
        return [dict(r) for r in rows]

    def remove_items(self, phone: str, item_ids: list[str]) -> int:
        cur = self.db.executemany(
            "DELETE FROM orders WHERE phone = ? AND status = 'open' AND item_id = ?",
            [(phone, i) for i in item_ids])
        self.db.commit()
        return cur.rowcount

    def cancel_orders(self, phone: str) -> int:
        cur = self.db.execute("DELETE FROM orders WHERE phone = ? AND status = 'open'", (phone,))
        self.db.commit()
        return cur.rowcount

    def basket(self, village: str, status: str = "open") -> dict:
        rows = self.db.execute(
            "SELECT phone, item_id, SUM(qty) AS qty FROM orders WHERE village = ? AND status = ? "
            "GROUP BY phone, item_id", (village, status)).fetchall()
        totals: dict[str, float] = {}
        by_user: dict[str, dict[str, float]] = {}
        for r in rows:
            totals[r["item_id"]] = totals.get(r["item_id"], 0) + r["qty"]
            by_user.setdefault(r["phone"], {})[r["item_id"]] = r["qty"]
        return {"totals": totals, "by_user": by_user, "households": len(by_user)}

    def close_cycle(self, village: str) -> int:
        cur = self.db.execute("UPDATE orders SET status = 'closed' WHERE village = ? AND status = 'open'", (village,))
        self.db.commit()
        return cur.rowcount

    # logs
    def log_message(self, phone: str, text: str, intent: str, confidence: float) -> None:
        self.db.execute("INSERT INTO messages (phone, text, intent, confidence, created_at) VALUES (?, ?, ?, ?, ?)",
                        (phone, text, intent, confidence, time.time()))
        self.db.commit()

    def log_event(self, phone: str, kind: str, detail: str) -> None:
        self.db.execute("INSERT INTO events (phone, kind, detail, created_at) VALUES (?, ?, ?, ?)",
                        (phone, kind, detail, time.time()))
        self.db.commit()

    def events(self, kind: str | None = None) -> list[dict]:
        if kind:
            rows = self.db.execute("SELECT * FROM events WHERE kind = ? ORDER BY id", (kind,)).fetchall()
        else:
            rows = self.db.execute("SELECT * FROM events ORDER BY id").fetchall()
        return [dict(r) for r in rows]

    def messages(self, phone: str | None = None) -> list[dict]:
        if phone:
            rows = self.db.execute("SELECT * FROM messages WHERE phone = ? ORDER BY id", (phone,)).fetchall()
        else:
            rows = self.db.execute("SELECT * FROM messages ORDER BY id").fetchall()
        return [dict(r) for r in rows]

    # ---- catalog and prices (live data, editable without code changes) ----
    def seed_items(self, items: dict, sync_definitions: bool = False) -> int:
        """Insert items that do not exist yet. With sync_definitions=True also refresh names,
        unit and aliases of existing items (prices are never overwritten here)."""
        now = time.time()
        for item_id, spec in items.items():
            self.db.execute(
                "INSERT OR IGNORE INTO items (item_id, name_json, unit, local_price, wholesale_ref, aliases_json, "
                "price_source, updated_at) VALUES (?, ?, ?, ?, ?, ?, 'placeholder', ?)",
                (item_id, json.dumps(spec["name"], ensure_ascii=False), spec["unit"], spec["local_price"],
                 spec["wholesale_ref"], json.dumps(spec["aliases"], ensure_ascii=False), now))
            if sync_definitions:
                self.db.execute("UPDATE items SET name_json = ?, unit = ?, aliases_json = ? WHERE item_id = ?",
                                (json.dumps(spec["name"], ensure_ascii=False), spec["unit"],
                                 json.dumps(spec["aliases"], ensure_ascii=False), item_id))
        self.db.commit()
        return self.db.execute("SELECT COUNT(*) FROM items").fetchone()[0]

    def get_items(self, include_inactive: bool = False) -> dict:
        where = "" if include_inactive else "WHERE COALESCE(active, 1) = 1"
        rows = self.db.execute(f"SELECT * FROM items {where} ORDER BY item_id").fetchall()
        return {r["item_id"]: {"name": json.loads(r["name_json"]), "unit": r["unit"],
                               "local_price": r["local_price"], "wholesale_ref": r["wholesale_ref"],
                               "aliases": json.loads(r["aliases_json"]), "price_source": r["price_source"],
                               "category": r["category"], "group_id": r["group_id"],
                               "pack_amount": r["pack_amount"] or 1, "description": r["description"] or "",
                               "image": r["image"], "active": 1 if r["active"] is None else r["active"],
                               "created_at": r["created_at"], "updated_at": r["updated_at"]}
                for r in rows}

    def set_price(self, item_id: str, local_price: float, wholesale_ref: float, source: str) -> None:
        """Record a REAL price. `source` is required (for example 'Mysuru kirana, 3 Dec 2026')."""
        if not source or not source.strip():
            raise ValueError("source is required so every price can be traced")
        if local_price <= 0 or wholesale_ref <= 0:
            raise ValueError("prices must be positive")
        if not self.db.execute("SELECT 1 FROM items WHERE item_id = ?", (item_id,)).fetchone():
            raise KeyError(f"unknown item: {item_id}")
        now = time.time()
        self.db.execute("UPDATE items SET local_price = ?, wholesale_ref = ?, price_source = ?, updated_at = ? "
                        "WHERE item_id = ?", (local_price, wholesale_ref, source.strip(), now, item_id))
        self.db.execute("INSERT INTO price_history (item_id, local_price, wholesale_ref, source, recorded_at) "
                        "VALUES (?, ?, ?, ?, ?)", (item_id, local_price, wholesale_ref, source.strip(), now))
        self.db.commit()

    def price_history(self, item_id: str) -> list[dict]:
        rows = self.db.execute("SELECT * FROM price_history WHERE item_id = ? ORDER BY id", (item_id,)).fetchall()
        return [dict(r) for r in rows]

    # ---- distributors ----
    def seed_distributors(self, rows: list[dict]) -> None:
        for d in rows:
            self.db.execute("INSERT OR IGNORE INTO distributors (id, name, price_multiplier, delivery_fee) "
                            "VALUES (?, ?, ?, ?)", (d["id"], d["name"], d["price_multiplier"], d["delivery_fee"]))
        self.db.commit()

    def get_distributors(self) -> list[dict]:
        rows = self.db.execute("SELECT id, name, price_multiplier, delivery_fee FROM distributors "
                               "WHERE active = 1 ORDER BY id").fetchall()
        out = [dict(r) for r in rows]
        for d in out:
            if float(d["delivery_fee"]).is_integer():
                d["delivery_fee"] = int(d["delivery_fee"])
        return out

    def ensure_seeded(self) -> None:
        """First run only: load the starter catalog and mock distributors into empty tables."""
        if not self.db.execute("SELECT 1 FROM items LIMIT 1").fetchone():
            self.seed_items(load_json("catalog.json")["items"])
        if not self.db.execute("SELECT 1 FROM distributors LIMIT 1").fetchone():
            self.seed_distributors(load_json("distributors.json")["distributors"])

    # ---- settled cycles (feeds the dashboard and payment tracking) ----
    def save_cycle(self, village, chosen, totals, summary, quotes, bills, placeholder_prices) -> int:
        cur = self.db.execute(
            "INSERT INTO cycles (village, chosen, totals_json, summary_json, placeholder_prices_json, closed_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (village, chosen, json.dumps(totals), json.dumps(summary), json.dumps(placeholder_prices), time.time()))
        cycle_id = cur.lastrowid
        self.db.executemany(
            "INSERT INTO quotes (cycle_id, distributor, items_cost, delivery_fee, landed_total, flags_json) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            [(cycle_id, q["name"], q["items_cost"], q["delivery_fee"], q["landed_total"], json.dumps(q["flags"]))
             for q in quotes])
        self.db.executemany(
            "INSERT INTO bills (cycle_id, phone, local_cost, wholesale_cost, hub_fee, delivery_share, pay, saved) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [(cycle_id, p, b["local_cost"], b["wholesale_cost"], b["hub_fee"], b["delivery_share"], b["pay"], b["saved"])
             for p, b in bills.items()])
        self.db.commit()
        return cycle_id

    def bills_for_cycle(self, cycle_id: int) -> list[dict]:
        rows = self.db.execute("SELECT * FROM bills WHERE cycle_id = ? ORDER BY phone", (cycle_id,)).fetchall()
        return [dict(r) for r in rows]

    def mark_paid(self, cycle_id: int, phone: str, mode: str) -> None:
        if mode not in ("upi", "cod"):
            raise ValueError("mode must be 'upi' or 'cod'")
        self.db.execute("UPDATE bills SET paid = 1, payment_mode = ? WHERE cycle_id = ? AND phone = ?",
                        (mode, cycle_id, phone))
        self.db.commit()

    def cycles(self, village: str | None = None) -> list[dict]:
        if village:
            rows = self.db.execute("SELECT * FROM cycles WHERE village = ? ORDER BY id", (village,)).fetchall()
        else:
            rows = self.db.execute("SELECT * FROM cycles ORDER BY id").fetchall()
        return [dict(r) for r in rows]
