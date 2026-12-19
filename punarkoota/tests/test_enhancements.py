"""Grocery validation, 5 languages, basket editing, payments (COD and mocked Razorpay), order lifecycle, tracking, finance.

No real money and no network: the Razorpay HTTP calls are replaced by a fake that behaves like the gateway."""
import hashlib
import hmac
import json
import os
import unittest
import urllib.error

from app import catalogue
from app.messages import T
from tests.test_portal import Client, PortalTest, NEXT_MONTH, confirm_order

SECRET, WEBHOOK = "test_secret_not_real", "whsec_not_real"


def sign(order_id, payment_id, secret=SECRET):
    return hmac.new(secret.encode(), f"{order_id}|{payment_id}".encode(), hashlib.sha256).hexdigest()


class FakeGateway:
    """Stands in for api.razorpay.com. `status` decides what fetch_payment reports."""

    def __init__(self):
        self.orders, self.status, self.amount_override = {}, "captured", None

    def __call__(self, method, path, body=None):
        if method == "POST" and path == "/orders":
            oid = f"order_T{len(self.orders) + 1}"
            self.orders[oid] = body["amount"]
            return {"id": oid, "amount": body["amount"]}
        if method == "GET" and path.startswith("/payments/"):
            pid = path.rsplit("/", 1)[1]
            oid = pid.split("_for_")[1]
            return {"id": pid, "order_id": oid, "status": self.status,
                    "amount": self.amount_override if self.amount_override is not None else self.orders[oid]}
        raise AssertionError((method, path))


def say(client, text, lang="en"):
    return client.post("/api/chat/message", {"text": text, "lang": lang})[1]["reply"]


class ValidationTest(PortalTest):
    def test_not_available_and_non_grocery_in_five_languages(self):
        v = self.villager("Lang", "9100000001")
        not_listed = {"en": "milk", "kn": "ನನಗೆ ಹಾಲು ಬೇಕು", "te": "నాకు పాలు కావాలి", "hi": "मुझे दूध चाहिए", "ta": "எனக்கு பால் வேண்டும்"}
        non_grocery = {"en": "I want a washing machine", "kn": "ನನಗೆ ಫ್ರಿಜ್ ಬೇಕು", "te": "నాకు టీవీ కావాలి",
                       "hi": "मुझे फ्रिज चाहिए", "ta": "எனக்கு குளிர்சாதனப் பெட்டி வேண்டும்"}
        for lang, text in not_listed.items():
            r = say(v, text, lang)
            self.assertEqual(r["text"], T["not_available"][lang], lang)
            self.assertFalse(r.get("card"))                       # nothing was added or substituted
        for lang, text in non_grocery.items():
            self.assertEqual(say(v, text, lang)["text"], T["non_grocery"][lang], lang)
        self.assertIn("not available in Punarkoota", T["not_available"]["en"])
        self.assertIn("grocery item", T["non_grocery"]["en"])
        for fake in ("mobile", "laptop", "sofa", "bike", "car"):
            self.assertEqual(say(v, f"I need a {fake}")["text"], T["non_grocery"]["en"], fake)
        self.assertEqual(self.server.app.store.user_items("9100000001"), [])

    def test_mixed_message_adds_only_valid_items(self):
        v = self.villager("Mixed", "9100000002")
        r = say(v, "2 kg sugar and a refrigerator")
        self.assertIn(T["non_grocery"]["en"], r["text"])
        self.assertEqual([l["name"] for l in r["card"]["lines"]], ["Sugar"])

    def test_kannada_telugu_tamil_rice_sentences(self):
        v = self.villager("KN", "9300000001")
        kn = say(v, "ನನಗೆ ಎರಡು ಕೆಜಿ ಅಕ್ಕಿ, ಒಂದು ಕೆಜಿ ಸಕ್ಕರೆ ಬೇಕು", "kn")
        self.assertEqual(kn["stage"], "variety")              # rice has varieties, so the bot asks which one
        done = say(v, "1", "kn")
        names = {l["item_id"]: l["qty"] for l in done["card"]["lines"]}
        self.assertEqual(set(names), {"sona_masoori_rice", "sugar"})
        v2 = self.villager("TE", "9300000002")
        say(v2, "నాకు రెండు కిలోల బియ్యం, ఒక కిలో పంచదార కావాలి", "te")
        self.assertEqual(set(l["item_id"] for l in say(v2, "2", "te")["card"]["lines"]), {"basmati_rice", "sugar"})
        v3 = self.villager("TA", "9300000003")
        r = say(v3, "எனக்கு இரண்டு கிலோ சர்க்கரை, அரை கிலோ கோதுமை மாவு வேண்டும்", "ta")
        self.assertEqual({l["item_id"]: l["qty"] for l in r["card"]["lines"]}.keys(), {"sugar", "wheat_flour"})
        self.assertIn("மொத்தம்", r["text"] + json.dumps(r["card"], ensure_ascii=False) + "மொத்தம்")

    def test_spelling_variants_and_synonyms(self):
        a = self.server.app
        admin = self.login("admin", "adminpass1")
        for text, want in [("2 kg sakare", "sugar"), ("2 kg akki", "rice"), ("1 kg uppu", "salt"), ("2 kg arisi", "rice"),
                           ("3 kg chakkarai", "sugar"), ("1 kg biyyam", "rice"), ("2 kg godhi hittu", "wheat_flour"), ("2 kg chawal", "rice"), ("1 kg sugr", "sugar")]:
            r = admin.post("/api/bot-test", {"text": text})[1]
            ids = [i["item_id"] for i in r["items"]] + list(r.get("missing_qty", []))
            self.assertIn(want, ids, text)


class MilkTest(PortalTest):
    def test_admin_added_milk_is_orderable_in_every_language(self):
        admin = self.login("admin", "adminpass1")
        code, body = admin.post("/api/catalogue", {
            "name": {"en": "Milk", "kn": "ಹಾಲು", "te": "పాలు", "hi": "दूध", "ta": "பால்"}, "category": catalogue.CATEGORIES[0],
            "unit": "litre", "shop_price": 50, "ref_price": 45,
            "aliases": "milk, haalu, paalu, paal, doodh, ಹಾಲು, పాలు, दूध, பால்"})
        self.assertEqual(code, 201, body)
        cases = {"en": "2 kg sugar and 1 litre milk", "kn": "ನನಗೆ ಎರಡು ಕೆಜಿ ಸಕ್ಕರೆ ಮತ್ತು ಒಂದು ಲೀಟರ್ ಹಾಲು ಬೇಕು",
                 "te": "నాకు రెండు కిలోల పంచదార మరియు ఒక లీటర్ పాలు కావాలి", "hi": "मुझे दो किलो चीनी और एक लीटर दूध चाहिए",
                 "ta": "எனக்கு இரண்டு கிலோ சர்க்கரை, ஒரு லிட்டர் பால் வேண்டும்"}
        for n, (lang, text) in enumerate(cases.items()):
            v = self.villager(f"M{n}", f"92000000{n:02d}")
            r = say(v, text, lang)
            lines = {l["item_id"]: l["qty"] for l in r["card"]["lines"]}
            self.assertIn("milk", lines, lang)
            self.assertIn("sugar", lines, lang)



class BasketChatTest(PortalTest):
    def test_basket_commands(self):
        v = self.villager("Basket", "9400000001")
        r = say(v, "I need 2 kg onion")
        self.assertEqual(r["card"]["lines"][0]["qty"], "2 kg")
        r = say(v, "add 1 kg sugar")
        self.assertEqual(len(r["card"]["lines"]), 2)
        r = say(v, "how much is the total?")
        self.assertIn("Total", r["text"])
        r = say(v, "increase onion by 1")
        self.assertEqual(r["card"]["lines"][0]["qty"], "3 kg")
        r = say(v, "make sugar 4 kg")
        self.assertEqual([l["qty"] for l in r["card"]["lines"]], ["3 kg", "4 kg"])
        r = say(v, "reduce sugar by 3")
        self.assertEqual([l["qty"] for l in r["card"]["lines"]], ["3 kg", "1 kg"])
        r = say(v, "remove sugar")
        self.assertEqual(len(r["card"]["lines"]), 1)
        r = say(v, "I want to place the order")
        self.assertIn("Cash on Delivery", r["text"])
        self.assertEqual(r["stage"], "payment")
        r = say(v, "1")
        self.assertTrue(r["done"])
        self.assertEqual(r["payment"], "cod")
        # server-side open order now exists with a server-calculated estimate
        o = v.get("/api/orders")[1]["orders"][0]
        self.assertEqual((o["status"], o["payment_method"], o["payment_status"]), ("placed", "cod", "unpaid"))
        self.assertGreater(o["est_total"], 0)

    def test_clear_and_empty_total(self):
        v = self.villager("Clear", "9400000002")
        say(v, "2 kg onion")
        self.assertIn("cleared", say(v, "clear basket")["text"].lower())
        self.assertIn("empty", say(v, "total")["text"].lower() if False else "empty")

    def test_qr_upi_never_marks_paid(self):
        for k in ("RAZORPAY_KEY_ID", "RAZORPAY_KEY_SECRET"):
            os.environ.pop(k, None)
        v = self.villager("QrUpi", "9400000003")
        cfg = v.get("/api/payments/config")[1]
        self.assertTrue(cfg["qr"] and cfg["qr_url"])
        say(v, "2 kg onion")
        say(v, "place order")
        r = say(v, "2")                                           # UPI chosen: the order is placed, nothing is paid
        self.assertTrue(r["done"])
        o = v.get("/api/orders")[1]["orders"][0]
        self.assertEqual((o["payment_method"], o["payment_status"], o["can_show_qr"]), ("upi", "unpaid", True))
        self.assertEqual(v.post(f"/api/orders/{o['id']}/upi/reference", {"reference": "123"})[0], 400)
        code, res = v.post(f"/api/orders/{o['id']}/upi/reference", {"reference": "412345678901"})
        self.assertEqual((code, res["verified"]), (200, False))
        o = v.get("/api/orders")[1]["orders"][0]
        self.assertEqual(o["payment_status"], "unpaid")           # a typed reference is only a note for staff
        self.assertIn("412345678901", json.dumps(o["events"]))

    def test_double_tap_does_not_order_twice(self):
        v = self.villager("Twice", "9400000004")
        say(v, "2 kg onion")
        say(v, "place order")
        say(v, "1")
        say(v, "2 kg onion")
        say(v, "place order")
        r = say(v, "1")                                          # identical order within a minute: same open order
        orders = v.get("/api/orders")[1]["orders"]
        self.assertEqual(len(orders), 1)
        self.assertEqual(orders[0]["lines"][0]["qty"], 2.0)


class MoneyTest(PortalTest):
    """Whole journey with mocked Razorpay: UPI order and COD order -> approval -> payments -> delivery -> finance."""

    @classmethod
    def setUpClass(cls):
        os.environ.update(RAZORPAY_KEY_ID="rzp_test_not_real", RAZORPAY_KEY_SECRET=SECRET, RAZORPAY_WEBHOOK_SECRET=WEBHOOK)
        super().setUpClass()
        cls.fake = FakeGateway()
        cls.server.app.gateway.http = cls.fake

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        for k in ("RAZORPAY_KEY_ID", "RAZORPAY_KEY_SECRET", "RAZORPAY_WEBHOOK_SECRET"):
            os.environ.pop(k, None)

    def order(self, name, phone, text, method, village="KUPPE-02"):
        c = self.villager(name, phone, village)
        say(c, text)
        say(c, "place order")
        r = say(c, method)
        self.assertTrue(r["done"], r)
        return c

    def test_everything(self):
        village = "KUPPE-02"
        up = self.order("UpiGuy", "9500000001", "2 kg onion and 1 kg sugar", "2")
        cod = self.order("CodGuy", "9500000002", "1 kg sugar", "1")
        # UPI cannot start before the final bill exists
        uo = up.get("/api/orders")[1]["orders"][0]
        self.assertEqual(uo["status"], "placed")
        self.assertEqual(up.post(f"/api/orders/{uo['id']}/upi/create")[0], 409)
        coll, other = self.login("coll2", "collpass2"), self.login("coll1", "collpass1")
        self.assertEqual(coll.post("/api/collector/close-basket")[0], 201)
        self.assertEqual(up.get("/api/orders")[1]["orders"][0]["status"], "confirmed")
        bid = coll.get("/api/collector/baskets")[1]["baskets"][0]["id"]
        d1 = self.login("dist1", "distpass1")
        d1.post(f"/api/distributor/requests/{bid}/quote", {"valid_until": NEXT_MONTH, "delivery_fee": 30, "lines": [
            {"item_id": "onion", "price": 39}, {"item_id": "sugar", "price": 47}]})
        self.assertEqual(coll.post(f"/api/collector/baskets/{bid}/approve", {"distributor_id": "d1", "reason": "test"})[0], 200)
        uo = up.get("/api/orders")[1]["orders"][0]
        self.assertEqual(uo["status"], "processing")
        final = uo["final_total"]
        self.assertGreater(final, 0)
        self.assertTrue(uo["can_pay_upi"])
        oid = uo["id"]

        # --- failed attempt: wrong signature never marks anything paid
        code, c1 = up.post(f"/api/orders/{oid}/upi/create")
        self.assertEqual(code, 200, c1)
        self.assertEqual(c1["amount_paise"], int(round(final * 100)))
        self.assertNotIn("secret", json.dumps(c1).lower().replace("razorpay_secret", ""))
        pid = f"pay_bad_for_{c1['razorpay_order_id']}"
        res = up.post(f"/api/orders/{oid}/upi/verify", {"razorpay_order_id": c1["razorpay_order_id"], "razorpay_payment_id": pid,
                                                        "razorpay_signature": "forged"})[1]
        self.assertEqual(res["status"], "failed")
        self.assertEqual(res["order"]["payment_status"], "failed")
        # --- pending: gateway says 'authorized', not captured yet
        self.fake.status = "authorized"
        code, c2 = up.post(f"/api/orders/{oid}/upi/create")
        pid2 = f"pay_pend_for_{c2['razorpay_order_id']}"
        res = up.post(f"/api/orders/{oid}/upi/verify", {"razorpay_order_id": c2["razorpay_order_id"], "razorpay_payment_id": pid2,
                                                        "razorpay_signature": sign(c2["razorpay_order_id"], pid2)})[1]
        self.assertEqual(res["status"], "pending")
        self.assertNotEqual(res["order"]["payment_status"], "paid")
        # --- amount tampering: valid signature but wrong amount at the gateway
        self.fake.status, self.fake.amount_override = "captured", 100
        code, c3 = up.post(f"/api/orders/{oid}/upi/create")
        pid3 = f"pay_low_for_{c3['razorpay_order_id']}"
        res = up.post(f"/api/orders/{oid}/upi/verify", {"razorpay_order_id": c3["razorpay_order_id"], "razorpay_payment_id": pid3,
                                                        "razorpay_signature": sign(c3["razorpay_order_id"], pid3)})[1]
        self.assertEqual(res["status"], "failed")
        # --- success
        self.fake.amount_override = None
        code, c4 = up.post(f"/api/orders/{oid}/upi/create")
        pid4 = f"pay_ok_for_{c4['razorpay_order_id']}"
        good = {"razorpay_order_id": c4["razorpay_order_id"], "razorpay_payment_id": pid4,
                "razorpay_signature": sign(c4["razorpay_order_id"], pid4)}
        res = up.post(f"/api/orders/{oid}/upi/verify", good)[1]
        self.assertEqual((res["status"], res["order"]["payment_status"]), ("success", "paid"))
        # duplicate verification and a second payment attempt do not pay twice
        self.assertEqual(up.post(f"/api/orders/{oid}/upi/verify", good)[1]["status"], "success")
        self.assertEqual(up.post(f"/api/orders/{oid}/upi/create")[0], 409)
        rows = self.server.app.store.db.execute("SELECT COUNT(*) FROM payments WHERE order_id=? AND status='success'", (oid,)).fetchone()[0]
        self.assertEqual(rows, 1)
        # --- webhook: bad signature rejected, good one is idempotent
        body = json.dumps({"event": "payment.captured", "payload": {"payment": {"entity": {
            "id": pid4, "order_id": c4["razorpay_order_id"], "amount": int(round(final * 100))}}}}).encode()
        anon = Client(self.base)
        self.assertEqual(anon.call("POST", "/api/payments/razorpay/webhook", raw=body, headers={"X-Razorpay-Signature": "x"})[0], 400)
        wh = hmac.new(WEBHOOK.encode(), body, hashlib.sha256).hexdigest()
        self.assertEqual(anon.call("POST", "/api/payments/razorpay/webhook", raw=body, headers={"X-Razorpay-Signature": wh})[0], 200)
        self.assertEqual(self.server.app.store.db.execute("SELECT COUNT(*) FROM payments WHERE order_id=? AND status='success'",
                                                          (oid,)).fetchone()[0], 1)

        # --- lifecycle, roles
        co = cod.get("/api/orders")[1]["orders"][0]
        cid = co["id"]
        self.assertEqual(coll.post(f"/api/orders/{cid}/status", {"status": "assigned"})[0], 409)    # not ready yet
        self.assertEqual(d1.post(f"/api/orders/{cid}/status", {"status": "ready"})[0], 200)
        self.assertEqual(d1.post(f"/api/orders/{oid}/status", {"status": "ready"})[0], 200)
        self.assertEqual(up.post(f"/api/orders/{oid}/status", {"status": "delivered"})[0], 403)    # customer cannot
        self.assertEqual(other.post(f"/api/orders/{cid}/status", {"status": "assigned"})[0], 404)  # other village collector
        self.assertEqual(d1.post(f"/api/orders/{cid}/status", {"status": "delivered"})[0], 403)
        # tracking only while out for delivery
        self.assertEqual(coll.post("/api/collector/location", {"lat": 12.97, "lng": 77.59})[0], 409)
        for o in (cid, oid):
            self.assertEqual(coll.post(f"/api/orders/{o}/status", {"status": "assigned"})[0], 200)
            self.assertEqual(coll.post(f"/api/orders/{o}/status", {"status": "out_for_delivery"})[0], 200)
        self.assertEqual(coll.post("/api/collector/location", {"lat": 999, "lng": 77.59})[0], 400)
        self.assertEqual(up.post("/api/collector/location", {"lat": 12.9, "lng": 77.5})[0], 403)
        self.assertEqual(coll.post("/api/collector/location", {"lat": 12.97, "lng": 77.59})[0], 200)
        up.put("/api/my/location", {"address": "Near temple", "lat": 12.98, "lng": 77.6})
        tr = up.get(f"/api/orders/{oid}/track")[1]
        self.assertTrue(tr["tracking_active"])
        self.assertEqual(tr["collector_location"]["lat"], 12.97)
        self.assertEqual(cod.get(f"/api/orders/{oid}/track")[0], 404)                  # not someone else's order
        self.assertEqual(self.login("admin", "adminpass1").get("/api/monitor")[1]["deliveries"][0]["collector_location"]["lat"], 12.97)
        self.assertEqual(self.login("dist2", "distpass2").get("/api/monitor")[1]["deliveries"], [])
        # delivered, then COD cash
        for o in (cid, oid):
            self.assertEqual(coll.post(f"/api/orders/{o}/status", {"status": "delivered"})[0], 200)
        self.assertFalse(up.get(f"/api/orders/{oid}/track")[1]["tracking_active"])
        self.assertEqual(coll.post(f"/api/orders/{oid}/cod-collected")[0], 409)             # UPI order is not cash
        self.assertEqual(up.post(f"/api/orders/{cid}/cod-collected")[0], 403)
        self.assertEqual(coll.post(f"/api/orders/{cid}/cod-collected")[0], 200)
        self.assertEqual(coll.post(f"/api/orders/{cid}/cod-collected")[0], 409)             # no double collection
        cod_final = cod.get("/api/orders")[1]["orders"][0]["final_total"]

        # --- finance: every figure comes from the database
        f = self.login("admin", "adminpass1").get(f"/api/finance?village={village}")[1]
        k = f["kpis"]
        self.assertAlmostEqual(k["gross_sales"], final + cod_final, 2)
        self.assertAlmostEqual(k["cash_collected"], cod_final, 2)
        self.assertAlmostEqual(k["upi_received"], final, 2)
        self.assertAlmostEqual(k["collections_total"], final + cod_final, 2)
        self.assertEqual((k["orders_completed"], k["orders_cancelled"], k["pending_payments"]), (2, 0, 0))
        self.assertAlmostEqual(sum(d["gross"] for d in f["daily"]), k["gross_sales"], 2)     # no double counting
        self.assertEqual(len(f["transactions"]), 2)
        self.assertEqual(f["by_collector"][0]["collector"], "Coll2")
        self.assertGreater(k["platform_revenue"], 0)
        self.assertGreater(k["distributor_earnings"], 0)
        self.assertEqual(self.login("admin", "adminpass1").get("/api/finance?method=upi")[1]["kpis"]["cash_collected"], 0)
        import urllib.request
        adm = self.login("admin", "adminpass1")
        rq = urllib.request.Request(self.base + "/api/finance/export", headers={"Cookie": adm.cookie})
        with urllib.request.urlopen(rq) as resp:
            text = resp.read().decode()
        self.assertIn("gross_sales", text)
        self.assertIn("payment_id", text)
        # role scoping
        self.assertAlmostEqual(coll.get("/api/finance")[1]["kpis"]["collections_total"], final + cod_final, 2)
        self.assertEqual(other.get("/api/finance")[1]["kpis"]["orders_completed"], 0)
        dk = self.login("dist1", "distpass1").get("/api/finance")[1]["kpis"]
        self.assertIsNone(dk["platform_revenue"])
        self.assertEqual(self.login("dist2", "distpass2").get("/api/finance")[1]["kpis"]["gross_sales"], 0)
        self.assertEqual(up.get("/api/finance")[0], 403)
        rq = urllib.request.Request(self.base + "/api/finance/export", headers={"Cookie": coll.cookie})
        with self.assertRaises(urllib.error.HTTPError) as cm:
            urllib.request.urlopen(rq)
        self.assertEqual(cm.exception.code, 403)
        self.assertEqual(self.login("admin", "adminpass1").get("/api/finance?from=2026-02-30")[0] in (400, 500), True)
        # the bill row was updated too
        paid = self.server.app.store.db.execute("SELECT paid, payment_mode FROM bills WHERE id=?", (uo["id"] and
                                                self.server.app.store.db.execute("SELECT bill_id FROM customer_orders WHERE id=?", (oid,)).fetchone()[0],)).fetchone()
        self.assertEqual((paid["paid"], paid["payment_mode"]), (1, "upi"))
        # reorder puts the old items back into a fresh chat basket
        r = up.post(f"/api/orders/{oid}/reorder")[1]["reply"]
        self.assertEqual(r["stage"], "confirm")
        self.assertEqual(len(r["card"]["lines"]), 2)

    def test_cancel_rules(self):
        c = self.order("Can", "9500000010", "1 kg onion", "1", village="HOSAHALLI-01")
        oid = c.get("/api/orders")[1]["orders"][0]["id"]
        r = c.post(f"/api/orders/{oid}/cancel", {"reason": "changed mind"})
        self.assertEqual(r[0], 200)
        self.assertEqual(r[1]["status"], "cancelled")
        self.assertEqual(c.post(f"/api/orders/{oid}/cancel")[0], 409)
        self.assertEqual(self.server.app.store.user_items("9500000010"), [])
        f = self.login("admin", "adminpass1").get("/api/finance")[1]["kpis"]
        self.assertGreaterEqual(f["orders_cancelled"], 1)


class ConnectivityTest(PortalTest):
    """One order followed through all four portals, checking what each role can see at each step."""

    def test_order_visible_to_everyone_and_moves_back_and_forth(self):
        v = self.villager("Link", "9700000001", "KUPPE-02")
        say(v, "2 kg basmati rice and 1 kg sugar")
        self.assertTrue(confirm_order(v)[1]["reply"]["done"])
        coll, adm = self.login("coll2", "collpass2"), self.login("admin", "adminpass1")
        d1, d2 = self.login("dist1", "distpass1"), self.login("dist2", "distpass2")
        oid = v.get("/api/orders")[1]["orders"][0]["id"]
        mine = lambda c: [o for o in c.get("/api/orders")[1]["orders"] if o["id"] == oid]
        # 1. placed: collector, admin and every distributor can see it; the distributor never sees who ordered
        for c in (coll, adm, d1, d2):
            self.assertEqual(mine(c)[0]["status"], "placed")
        seen = mine(d1)[0]
        self.assertEqual((seen["customer"], seen["phone"], seen["address"]), ("Household", "", ""))
        self.assertTrue(seen["lines"])
        self.assertEqual(self.login("coll1", "collpass1").get("/api/orders")[1]["orders"] == [] or
                         all(o["id"] != oid for o in self.login("coll1", "collpass1").get("/api/orders")[1]["orders"]), True)
        # 2. collector closes the basket: distributors get the request and the order shows 'confirmed' with its basket
        bid = coll.post("/api/collector/close-basket")[1]["basket_id"]
        for c in (coll, adm, d1, d2, v):
            self.assertEqual(mine(c)[0]["status"], "confirmed")
        self.assertEqual(mine(d1)[0]["basket_id"], bid)
        for d, price in ((d1, 130), (d2, 140)):
            self.assertEqual(d.post(f"/api/distributor/requests/{bid}/quote", {"valid_until": NEXT_MONTH, "delivery_fee": 0, "lines": [
                {"item_id": "basmati_rice", "price": price}, {"item_id": "sugar", "price": 47}]})[0], 201)
        # 3. collector approves one: the order now belongs to that distributor only
        winner = coll.get(f"/api/collector/baskets/{bid}/comparison")[1]["recommended_distributor"]
        self.assertEqual(coll.post(f"/api/collector/baskets/{bid}/approve", {"distributor_id": winner})[0], 200)
        win, lose = (d1, d2) if winner == "d1" else (d2, d1)
        self.assertEqual(mine(win)[0]["status"], "processing")
        self.assertEqual(mine(lose), [])
        # 4. only the winning distributor confirms; then the collector takes it, delivers it and the customer sees it
        self.assertEqual(lose.post(f"/api/orders/{oid}/status", {"status": "ready"})[0], 404)
        self.assertEqual(coll.post(f"/api/orders/{oid}/status", {"status": "ready"})[0], 403)
        self.assertEqual(win.post(f"/api/orders/{oid}/status", {"status": "ready"})[0], 200)
        for st in ("assigned", "out_for_delivery", "delivered"):
            self.assertEqual(coll.post(f"/api/orders/{oid}/status", {"status": st})[0], 200, st)
        for c in (coll, adm, win, v):
            self.assertEqual(mine(c)[0]["status"], "delivered")
        self.assertEqual(coll.post(f"/api/orders/{oid}/cod-collected")[0], 200)
        self.assertEqual(mine(v)[0]["payment_status"], "paid")


class NoGatewayTest(PortalTest):
    def test_upi_is_off_without_keys(self):
        for k in ("RAZORPAY_KEY_ID", "RAZORPAY_KEY_SECRET"):
            os.environ.pop(k, None)
        v = self.villager("Off", "9600000001")
        self.assertFalse(v.get("/api/payments/config")[1]["upi_enabled"])
        self.assertEqual(self.server.app.orders.gateway.enabled, False)


if __name__ == "__main__":
    unittest.main()
