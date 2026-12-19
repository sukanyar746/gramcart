"""End-to-end tests: a real server on a local port, real HTTP calls, in-memory database."""
import datetime as dt
import json
import threading
import unittest
import urllib.error
import urllib.request

from app.server import make_server
from app.storage import Store

TODAY = dt.date.today()
NEXT_MONTH = (TODAY + dt.timedelta(days=30)).isoformat()



def confirm_order(client, method="1"):
    """Confirm the list (1), then pick Cash on Delivery (1) or UPI (2)."""
    client.post("/api/chat/message", {"text": "1"})
    return client.post("/api/chat/message", {"text": method})

class Client:
    def __init__(self, base):
        self.base, self.cookie = base, None

    def call(self, method, path, body=None, raw=None, headers=None):
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
        req = urllib.request.Request(self.base + path, data=data, method=method)
        req.add_header("Content-Type", "application/json")
        for k, v in (headers or {}).items():
            req.add_header(k, v)
        if self.cookie:
            req.add_header("Cookie", self.cookie)
        try:
            with urllib.request.urlopen(req) as r:
                sc = r.headers.get("Set-Cookie")
                if sc and "pk_session=" in sc:
                    self.cookie = sc.split(";")[0]
                return r.status, json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"null")

    def get(self, p): return self.call("GET", p)
    def post(self, p, b=None): return self.call("POST", p, b or {})
    def put(self, p, b): return self.call("PUT", p, b)
    def delete(self, p): return self.call("DELETE", p)


class PortalTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = make_server(Store(), "127.0.0.1", 0)
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        app = cls.server.app
        s = app.store
        s.db.execute("INSERT OR IGNORE INTO villages (id, name) VALUES ('KUPPE-02', 'Kuppe')")
        s.seed_distributors([{"id": "d1", "name": "Dist One (DEMO)", "price_multiplier": 1.0, "delivery_fee": 60},
                             {"id": "d2", "name": "Dist Two (DEMO)", "price_multiplier": 1.0, "delivery_fee": 0}])
        app.acc.create("admin", "adminpass1", "admin", "Admin")
        app.acc.create("coll1", "collpass1", "collector", "Coll", villages=["HOSAHALLI-01"])
        app.acc.create("coll2", "collpass2", "collector", "Coll2", villages=["KUPPE-02"])
        app.acc.create("dist1", "distpass1", "distributor", "D1", distributor_id="d1")
        app.acc.create("dist2", "distpass2", "distributor", "D2", distributor_id="d2")

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def login(self, user, pw):
        c = Client(self.base)
        code, body = c.post("/api/login", {"username": user, "password": pw})
        self.assertEqual(code, 200, body)
        return c

    def villager(self, name="Asha", phone="9876543210", village="HOSAHALLI-01"):
        c = Client(self.base)
        code, body = c.post("/api/villager/login", {"name": name, "phone": phone, "village": village, "lang": "en"})
        self.assertEqual(code, 200, body)
        return c


class AuthTest(PortalTest):
    def test_login_and_wrong_password(self):
        self.assertEqual(Client(self.base).post("/api/login", {"username": "admin", "password": "nope"})[0], 401)
        c = self.login("admin", "adminpass1")
        self.assertEqual(c.get("/api/me")[1]["user"]["role"], "admin")
        c.post("/api/logout")
        self.assertIsNone(c.get("/api/me")[1]["user"])

    def test_passwords_are_hashed(self):
        rows = self.server.app.store.db.execute("SELECT salt, pw_hash FROM accounts").fetchall()
        for r in rows:
            self.assertNotIn("adminpass1", r["pw_hash"] + r["salt"])
            self.assertEqual(len(r["pw_hash"]), 64)

    def test_no_login_no_access(self):
        c = Client(self.base)
        for p in ("/api/admin/stats", "/api/distributor/stats", "/api/collector/stats", "/api/chat/history", "/api/catalogue"):
            self.assertEqual(c.get(p)[0], 401, p)

    def test_roles_cannot_cross(self):
        admin, dist, coll, vil = (self.login("admin", "adminpass1"), self.login("dist1", "distpass1"),
                                  self.login("coll1", "collpass1"), self.villager())
        self.assertEqual(dist.get("/api/admin/stats")[0], 403)
        self.assertEqual(coll.get("/api/admin/stats")[0], 403)
        self.assertEqual(vil.get("/api/admin/stats")[0], 403)
        self.assertEqual(coll.get("/api/distributor/stats")[0], 403)
        self.assertEqual(dist.get("/api/collector/stats")[0], 403)
        self.assertEqual(admin.get("/api/distributor/stats")[0], 403)
        self.assertEqual(dist.post("/api/catalogue", {"name": {"en": "X"}})[0], 403)
        self.assertEqual(vil.get("/api/catalogue")[0], 403)
        self.assertEqual(coll.get("/api/chat/history")[0], 403)

    def test_cross_site_post_blocked(self):
        c = Client(self.base)
        code, _ = c.call("POST", "/api/login", {"username": "admin", "password": "adminpass1"}, headers={"Origin": "http://evil.example"})
        self.assertEqual(code, 403)

    def test_lockout_after_repeated_failures(self):
        c = Client(self.base)
        codes = [c.post("/api/login", {"username": "coll2", "password": "bad"})[0] for _ in range(6)]
        self.assertEqual(codes[-1], 429)
        self.server.app.acc._fails.clear()

    def test_static_path_traversal(self):
        req = urllib.request.Request(self.base + "/../app/server.py")
        try:
            urllib.request.urlopen(req)
            self.fail("should not serve")
        except urllib.error.HTTPError as e:
            self.assertEqual(e.code, 404)


class CatalogueTest(PortalTest):
    def test_admin_item_reaches_the_bot(self):
        admin = self.login("admin", "adminpass1")
        code, body = admin.post("/api/catalogue", {
            "name": {"en": "Ragi Flour", "kn": "ರಾಗಿ ಹಿಟ್ಟು"}, "category": "Rice and grains", "unit": "kg",
            "shop_price": 60, "ref_price": 50, "aliases": "ragi flour, ragi hittu"})
        self.assertEqual(code, 201, body)
        iid = body["item_id"]
        self.assertEqual(admin.post("/api/bot-test", {"text": "2 kg ragi flour"})[1]["items"][0]["item_id"], iid)
        v = self.villager("Ravi", "9876500001")
        r = v.post("/api/chat/message", {"text": "2 kg ragi flour", "lang": "en"})[1]["reply"]
        self.assertIn("Ragi Flour - 2 kg - ₹100", r["text"])
        # disabling removes it from the bot at once, and it is not silently turned into another item
        admin.post(f"/api/catalogue/{iid}/active", {"active": False})
        self.assertEqual(admin.post("/api/bot-test", {"text": "2 kg ragi flour"})[1]["items"], [])
        v.post("/api/chat/message", {"text": "stop", "lang": "en"})
        r = v.post("/api/chat/message", {"text": "2 kg ragi flour", "lang": "en"})[1]["reply"]
        self.assertNotIn("Ragi", r["text"])
        self.assertTrue(any(a["action"] == "catalogue.create" for a in admin.get("/api/admin/audit")[1]["logs"]))

    def test_validation(self):
        admin = self.login("admin", "adminpass1")
        ok = {"name": {"en": "Test Item"}, "category": "Spices", "unit": "kg", "shop_price": 10}
        self.assertEqual(admin.post("/api/catalogue", {**ok, "category": "Nope"})[0], 400)
        self.assertEqual(admin.post("/api/catalogue", {**ok, "shop_price": -1})[0], 400)
        self.assertEqual(admin.post("/api/catalogue", {**ok, "unit": "tonne"})[0], 400)
        self.assertEqual(admin.post("/api/catalogue", {**ok, "name": {"en": ""}})[0], 400)
        self.assertEqual(admin.post("/api/catalogue", {**ok, "aliases": "sugar"})[0], 409)  # alias already used by Sugar

    def test_edit_price_keeps_history_and_item_in_use_is_not_deleted(self):
        admin = self.login("admin", "adminpass1")
        before = self.server.app.store.price_history("sugar")
        code, _ = admin.put("/api/catalogue/sugar", {"shop_price": 55, "reason": "test"})
        self.assertEqual(code, 200)
        self.assertEqual(len(self.server.app.store.price_history("sugar")), len(before) + 1)
        admin.put("/api/catalogue/sugar", {"shop_price": 52.5})
        v = self.villager("Sita", "9876500002")
        v.post("/api/chat/message", {"text": "1 kg onion"})
        confirm_order(v)
        res = admin.delete("/api/catalogue/onion")[1]
        self.assertTrue(res["deactivated"] and not res["deleted"])
        admin.post("/api/catalogue/onion/active", {"active": True})

    def test_unused_item_can_be_deleted(self):
        admin = self.login("admin", "adminpass1")
        _, b = admin.post("/api/catalogue", {"name": {"en": "Temp Thing"}, "category": "Other groceries", "unit": "piece", "shop_price": 5})
        self.assertTrue(admin.delete(f"/api/catalogue/{b['item_id']}")[1]["deleted"])

    def test_image_upload_checks_content(self):
        admin = self.login("admin", "adminpass1")
        import base64
        self.assertEqual(admin.post("/api/catalogue/sugar/image", {"type": "image/png", "data": base64.b64encode(b"not an image").decode()})[0], 400)


class ChatTest(PortalTest):
    def test_chat_confirm_adds_to_basket_only_when_confirmed(self):
        v = self.villager("Lata", "9876500003")
        r = v.post("/api/chat/message", {"text": "3 kg basmati rice and 1 kg sugar"})[1]["reply"]
        self.assertIn("Basmati Rice - 3 kg - ₹414", r["text"])
        self.assertEqual(r["card"]["lines"][0]["name"], "Basmati Rice")
        basket = self.server.app.store.basket("HOSAHALLI-01")["by_user"].get("9876500003")
        self.assertIsNone(basket)                       # not confirmed yet
        r = confirm_order(v)[1]["reply"]
        self.assertTrue(r["done"])
        self.assertEqual(self.server.app.store.basket("HOSAHALLI-01")["by_user"]["9876500003"], {"basmati_rice": 3.0, "sugar": 1.0})

    def test_variety_question_returns_images(self):
        v = self.villager("Mani", "9876500004")
        r = v.post("/api/chat/message", {"text": "I need rice"})[1]["reply"]
        self.assertEqual([i["id"] for i in r["images"]], ["sona_masoori_rice", "basmati_rice", "idli_rice"])
        self.assertTrue(all(i["has_image"] for i in r["images"]))
        with urllib.request.urlopen(self.base + r["images"][0]["url"]) as img:
            self.assertEqual(img.headers["Content-Type"], "image/png")
        v.post("/api/chat/message", {"text": "stop"})

    def test_history_and_non_grocery(self):
        v = self.villager("Nima", "9876500005")
        r = v.post("/api/chat/message", {"text": "how are you"})[1]["reply"]
        self.assertNotIn("card", r)
        hist = v.get("/api/chat/history")[1]["messages"]
        self.assertEqual([m["who"] for m in hist], ["me", "bot"])

    def test_voice_needs_wav(self):
        v = self.villager("Voice", "9876500006")
        self.assertEqual(v.call("POST", "/api/chat/voice?lang=en", raw=b"x" * 2000, headers={"Content-Type": "audio/wav"})[0], 400)

    def test_villager_sees_only_own_orders(self):
        a, b = self.villager("A", "9876500007"), self.villager("B", "9876500008")
        a.post("/api/chat/message", {"text": "1 kg potato"})
        confirm_order(a)
        self.assertEqual(len(a.get("/api/my/orders")[1]["items"]), 1)
        self.assertEqual(b.get("/api/my/orders")[1]["items"], [])


class FlowTest(PortalTest):
    """Admin -> villagers -> collector closes basket -> distributors quote -> approval -> bills -> payment/delivery."""

    def test_full_flow(self):
        app = self.server.app
        village = "KUPPE-02"
        for n, ph in (("H1", "9000000001"), ("H2", "9000000002")):
            c = self.villager(n, ph, village)
            c.post("/api/chat/message", {"text": "2 kg basmati rice and 1 kg sugar" if n == "H1" else "1 kg basmati rice and 1 kg onion"})
            self.assertTrue(confirm_order(c)[1]["reply"]["done"])
        coll, coll_other = self.login("coll2", "collpass2"), self.login("coll1", "collpass1")
        stats = coll.get("/api/collector/stats")[1]
        self.assertEqual((stats["ordered_households"], stats["items_requested"]), (2, 3))
        hh = coll.get("/api/collector/households")[1]["households"]
        self.assertTrue(all(h["phone"].startswith("xxxxxx") for h in hh))           # no full phone numbers
        self.assertEqual(coll_other.get(f"/api/collector/households?village={village}")[0], 403)
        self.assertEqual(coll_other.post(f"/api/collector/close-basket?village={village}")[0], 403)

        code, b = coll.post("/api/collector/close-basket")
        self.assertEqual(code, 201, b)
        bid = b["basket_id"]
        self.assertEqual(coll.post("/api/collector/close-basket")[0], 409)            # one basket at a time
        self.assertEqual(app.store.basket(village)["totals"], {})                     # open set is empty now

        d1, d2 = self.login("dist1", "distpass1"), self.login("dist2", "distpass2")
        reqs = d1.get("/api/distributor/requests")[1]["requests"]
        self.assertEqual([r["id"] for r in reqs], [bid])
        form = d1.get(f"/api/distributor/requests/{bid}")[1]
        self.assertEqual({i["item_id"]: i["qty"] for i in form["basket"]["items"]}, {"basmati_rice": 3.0, "sugar": 1.0, "onion": 1.0})
        # d1: cheap but sugar unavailable (incomplete). d2: complete.
        code, q1 = d1.post(f"/api/distributor/requests/{bid}/quote", {"valid_until": NEXT_MONTH, "delivery_fee": 60, "lines": [
            {"item_id": "basmati_rice", "price": 130}, {"item_id": "sugar", "available": False}, {"item_id": "onion", "price": 38}]})
        self.assertEqual((code, q1["version"], q1["landed_total"]), (201, 1, 488.0))
        code, q2 = d2.post(f"/api/distributor/requests/{bid}/quote", {"valid_until": NEXT_MONTH, "delivery_fee": 0, "lines": [
            {"item_id": "basmati_rice", "price": 138}, {"item_id": "sugar", "price": 47}, {"item_id": "onion", "price": 39}]})
        self.assertEqual(q2["items_cost"], 500.0)
        # a distributor cannot see or approve anything of the other one, and cannot approve at all
        self.assertEqual(d1.post(f"/api/collector/baskets/{bid}/approve", {"distributor_id": "d1"})[0], 403)
        self.assertEqual(d1.get(f"/api/collector/baskets/{bid}/comparison")[0], 403)
        self.assertEqual(coll_other.get(f"/api/collector/baskets/{bid}/comparison")[0], 403)

        cmp = coll.get(f"/api/collector/baskets/{bid}/comparison")[1]
        by = {q["distributor_id"]: q for q in cmp["quotes"]}
        self.assertFalse(by["d1"]["eligible"])
        self.assertTrue(by["d2"]["recommended"])                                     # existing pick_best rule: clean quote wins
        self.assertEqual(cmp["recommended_distributor"], "d2")
        # approving the incomplete one needs a reason
        self.assertEqual(coll.post(f"/api/collector/baskets/{bid}/approve", {"distributor_id": "d1"})[0], 400)
        self.assertEqual(coll.post(f"/api/collector/baskets/{bid}/reject", {"distributor_id": "d1"})[0], 400)
        self.assertEqual(coll.post(f"/api/collector/baskets/{bid}/reject", {"distributor_id": "d1", "reason": "sugar missing"})[0], 200)

        code, ok = coll.post(f"/api/collector/baskets/{bid}/approve", {"distributor_id": "d2"})
        self.assertEqual(code, 200, ok)
        cycle = ok["cycle_id"]
        # accepted quote is frozen
        code, _ = d2.post(f"/api/distributor/requests/{bid}/quote", {"valid_until": NEXT_MONTH, "lines": [
            {"item_id": "basmati_rice", "price": 1}, {"item_id": "sugar", "price": 1}, {"item_id": "onion", "price": 1}]})
        self.assertEqual(code, 409)

        bills = coll.get("/api/collector/bills")[1]["cycles"][0]
        self.assertEqual(bills["cycle_id"], cycle)
        self.assertEqual(len(bills["bills"]), 2)
        self.assertEqual(bills["summary"]["wholesale_total"], 500)                    # existing split_bill on the approved prices
        self.assertEqual(sum(b["pay"] for b in bills["bills"]), bills["summary"]["pay_total"])
        # villager H1 sees own bill and picks cash; collector records it by hand
        h1 = Client(self.base)
        h1.post("/api/villager/login", {"name": "H1", "phone": "9000000001", "village": village})
        mine = h1.get("/api/my/orders")[1]["bills"][0]
        self.assertEqual(mine["cycle_id"], cycle)
        self.assertEqual(h1.post("/api/my/payment-choice", {"cycle_id": cycle, "choice": "cod"})[0], 200)
        bill_id = [b for b in bills["bills"] if b["name"] == "H1"][0]["bill_id"]
        # cash can only be recorded after delivery, and UPI can never be marked by hand
        self.assertEqual(coll.post(f"/api/collector/cycles/{cycle}/bills/{bill_id}/payment", {"paid": True, "mode": "cod"})[0], 409)
        self.assertEqual(coll.post(f"/api/collector/cycles/{cycle}/bills/{bill_id}/payment", {"paid": True, "mode": "upi"})[0], 400)
        self.assertEqual(coll.post(f"/api/collector/cycles/{cycle}/delivery", {"status": "delivered"})[0], 200)
        self.assertEqual(coll.post(f"/api/collector/cycles/{cycle}/bills/{bill_id}/payment", {"paid": True, "mode": "cod"})[0], 200)
        self.assertEqual(coll.post(f"/api/collector/cycles/{cycle}/delivery", {"status": "teleported"})[0], 400)
        self.assertEqual(coll_other.post(f"/api/collector/cycles/{cycle}/delivery", {"status": "delivered"})[0], 403)
        after = coll.get("/api/collector/bills")[1]["cycles"][0]
        self.assertEqual(after["delivery_status"], "delivered")
        self.assertEqual([b["paid"] for b in after["bills"] if b["name"] == "H1"], [1])
        # stats come from the database
        st = self.login("admin", "adminpass1").get("/api/admin/stats")[1]
        self.assertGreaterEqual(st["completed_cycles"], 1)
        self.assertEqual(st["total_order_value"], sum(b["pay"] for c in app.store.cycles() for b in app.store.bills_for_cycle(c["id"])))
        actions = [a["action"] for a in self.login("admin", "adminpass1").get("/api/admin/audit?limit=200")[1]["logs"]]
        for a in ("basket.close", "quote.submit", "quote.reject", "basket.approve", "payment.cod_collected", "delivery.status", "order.status"):
            self.assertIn(a, actions)


class DistributorTest(PortalTest):
    def test_own_prices_only_and_validation(self):
        d1, d2 = self.login("dist1", "distpass1"), self.login("dist2", "distpass2")
        good = {"price": 100, "available": True, "valid_until": NEXT_MONTH, "min_qty": 5, "stock": 200}
        self.assertEqual(d1.put("/api/distributor/products/sugar", good)[0], 200)
        self.assertEqual(d1.put("/api/distributor/products/sugar", {**good, "price": 0})[0], 400)
        self.assertEqual(d1.put("/api/distributor/products/sugar", {**good, "valid_until": "2020-01-01"})[0], 400)
        self.assertEqual(d1.put("/api/distributor/products/nonexistent", good)[0], 404)
        p1 = {p["item_id"]: p for p in d1.get("/api/distributor/products")[1]["products"]}
        p2 = {p["item_id"]: p for p in d2.get("/api/distributor/products")[1]["products"]}
        self.assertEqual(p1["sugar"]["price"], 100)
        self.assertIsNone(p2["sugar"]["price"])                                       # d2 sees nothing of d1's data
        d1.put("/api/distributor/products/sugar", {**good, "price": 95})
        self.assertEqual(len(d1.get("/api/distributor/products/sugar/history")[1]["history"]), 2)   # history kept
        self.assertEqual(d2.get("/api/distributor/products/sugar/history")[1]["history"], [])
        code, prof = d1.put("/api/distributor/profile", {"name": "Dist One (DEMO)", "min_order_value": 500, "delivery_fee": 50,
                                                          "service_villages": "HOSAHALLI-01", "phone": "+919999999999"})
        self.assertEqual((code, prof["profile"]["min_order_value"]), (200, 500))
        self.assertEqual(d1.put("/api/distributor/profile", {"phone": "abc"})[0], 400)
        d1.put("/api/distributor/profile", {"service_villages": "", "min_order_value": 0, "delivery_fee": 60})

    def test_cannot_quote_for_other_village(self):
        d1 = self.login("dist1", "distpass1")
        d1.put("/api/distributor/profile", {"service_villages": "KUPPE-02"})
        v = self.villager("Zed", "9000000009", "HOSAHALLI-01")
        v.post("/api/chat/message", {"text": "1 kg potato"})
        confirm_order(v)
        coll = self.login("coll1", "collpass1")
        code, b = coll.post("/api/collector/close-basket")
        self.assertEqual(code, 201)
        self.assertEqual(d1.get(f"/api/distributor/requests/{b['basket_id']}")[0], 403)
        self.assertEqual(d1.get("/api/distributor/requests")[1]["requests"], [])
        d1.put("/api/distributor/profile", {"service_villages": ""})


if __name__ == "__main__":
    unittest.main()
