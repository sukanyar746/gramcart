"""Start the PunarKoota web app.   python scripts/run_server.py [--port 8000] [--db punarkoota.sqlite] [--demo]

--demo   creates clearly labelled DEMO accounts, villages and distributor prices (only if they do not exist yet)
         and writes the generated passwords to demo_credentials.txt. Never use --demo for real data.
"""
import argparse
import datetime as dt
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.server import make_server          # noqa: E402
from app.storage import DEFAULT_DB_PATH, Store  # noqa: E402


def seed_demo(server) -> list[str]:
    app, store = server.app, server.app.store
    if store.db.execute("SELECT 1 FROM accounts WHERE demo = 1").fetchone():
        return []
    store.seed_distributors(__import__("app.catalog", fromlist=["load_json"]).load_json("distributors.json")["distributors"])
    for vid, name in (("HOSAHALLI-01", "Hosahalli (DEMO)"), ("KUPPE-02", "Kuppe (DEMO)")):
        store.db.execute("INSERT OR REPLACE INTO villages (id, name, district) VALUES (?,?,?)", (vid, name, "DEMO"))
    store.db.commit()
    valid = (dt.date.today() + dt.timedelta(days=30)).isoformat()
    now = __import__("time").time()
    items = store.get_items()
    for d in store.get_distributors():   # mock distributors: reference price x their multiplier (see data/distributors.json)
        store.db.execute("UPDATE distributors SET demo = 1, status = 'active', service_villages = '', "
                         "contact_person = 'DEMO contact', phone = '+910000000000', address = 'DEMO address' WHERE id = ?", (d["id"],))
        for iid, it in items.items():
            store.db.execute("INSERT OR IGNORE INTO distributor_prices VALUES (?,?,?,?,?,?,?,?,?)",
                             (d["id"], iid, round(it["wholesale_ref"] * d["price_multiplier"], 2), 1, None, 0, valid,
                              "DEMO price (mock multiplier)", now))
    store.db.commit()
    lines, creds = [], []

    def make(user, role, name, **kw):
        pw = secrets.token_urlsafe(9)
        app.acc.create(user, pw, role, name, demo=True, **kw)
        creds.append(f"{role:12} username: {user:14} password: {pw}")

    make("admin", "admin", "DEMO Platform Admin")
    make("collector1", "collector", "DEMO Delivery Partner (Hosahalli)", villages=["HOSAHALLI-01"])
    make("collector2", "collector", "DEMO Collector (Kuppe)", villages=["KUPPE-02"])
    for i, d in enumerate(store.get_distributors(), 1):
        make(f"dist{i}", "distributor", f"DEMO {d['name']}", distributor_id=d["id"])
    (ROOT / "demo_credentials.txt").write_text("DEMO accounts (generated, local only)\n" + "\n".join(creds) + "\n", encoding="utf-8")
    return creds


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--db", default=DEFAULT_DB_PATH)
    ap.add_argument("--demo", action="store_true")
    args = ap.parse_args()
    server = make_server(Store(args.db), args.host, args.port)
    if args.demo:
        creds = seed_demo(server)
        print("\n".join(["DEMO accounts created (saved in demo_credentials.txt):"] + creds) if creds
              else "DEMO accounts already exist (see demo_credentials.txt).")
    print(f"PunarKoota is running: open http://{args.host}:{args.port}  (Ctrl+C to stop)")
    import threading
    from app.varieties import fetch_photos
    threading.Thread(target=lambda: print(f"Product photos downloaded from your Excel links: {fetch_photos(lambda m: None)}"),
                     daemon=True).start()   # needs internet; items without a photo keep their drawn picture
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
