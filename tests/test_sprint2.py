"""Sprint 02 API checks (payments, coupons, reviews, wishlist, admin, e-mail, password reset).

Run:  python -m unittest discover -s tests -v
"""
import os
import sys
import tempfile
import unittest
from datetime import date, timedelta

_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp.close()
os.environ["TRAVELEASE_DB"] = _tmp.name
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as travelease  # noqa: E402

D = lambda n: (date.today() + timedelta(days=n)).isoformat()  # noqa: E731
GOOD_CARD = {"method": "card", "card_number": "4242 4242 4242 4242", "expiry": "12/35", "cvv": "123", "card_name": "Ali"}


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        travelease.init_db()
        cls.c = travelease.app.test_client()

    def login(self, email, password):
        r = self.c.post("/api/login", json={"email": email, "password": password})
        self.assertEqual(r.status_code, 200, r.get_json())
        return {"Authorization": "Bearer " + r.get_json()["token"]}

    def customer(self):
        return self.login("customer@travelease.com", "customer123")

    def provider(self):
        return self.login("provider@travelease.com", "provider123")

    def admin(self):
        return self.login("admin@travelease.com", "admin123")

    def listing_id(self, city):
        return self.c.get(f"/api/listings?destination={city}").get_json()["listings"][0]["id"]

    def book(self, city, start, end, guests=2, headers=None, **extra):
        body = dict(listing_id=self.listing_id(city), check_in=D(start), check_out=D(end), guests=guests, **extra)
        return self.c.post("/api/bookings", json=body, headers=headers or self.customer())


class TestPayments(Base):
    def test_payment_flow_and_validation(self):  # US-11
        h = self.customer()
        bid = self.book("Chitral", 100, 102, headers=h).get_json()["id"]
        bad = self.c.post(f"/api/bookings/{bid}/pay", json={"method": "card", "card_number": "1234"}, headers=h)
        self.assertEqual(bad.status_code, 400)
        self.assertEqual(set(bad.get_json()["fields"]), {"card_number", "expiry", "cvv", "card_name"})
        ok = self.c.post(f"/api/bookings/{bid}/pay", json=GOOD_CARD, headers=h)
        self.assertEqual(ok.status_code, 200, ok.get_json())
        mine = {b["id"]: b for b in self.c.get("/api/bookings", headers=h).get_json()["bookings"]}
        self.assertEqual(mine[bid]["payment_status"], "paid")
        self.assertEqual(self.c.post(f"/api/bookings/{bid}/pay", json=GOOD_CARD, headers=h).status_code, 409)

    def test_wallet_payment(self):
        h = self.customer()
        bid = self.book("Karachi", 110, 111, headers=h).get_json()["id"]
        self.assertEqual(self.c.post(f"/api/bookings/{bid}/pay", json={"method": "jazzcash", "wallet_number": "123"},
                                     headers=h).status_code, 400)
        self.assertEqual(self.c.post(f"/api/bookings/{bid}/pay", json={"method": "jazzcash", "wallet_number": "03001234567"},
                                     headers=h).status_code, 200)

    def test_other_customer_cannot_pay(self):
        bid = self.book("Chitral", 120, 121).get_json()["id"]
        sara = self.login("sara@travelease.com", "customer123")
        self.assertEqual(self.c.post(f"/api/bookings/{bid}/pay", json=GOOD_CARD, headers=sara).status_code, 404)

    def test_refund_rules(self):  # US-19
        h = self.customer()
        far = self.book("Fairy", 130, 132, headers=h).get_json()["id"]
        self.c.post(f"/api/bookings/{far}/pay", json=GOOD_CARD, headers=h)
        r = self.c.post(f"/api/bookings/{far}/cancel", headers=h).get_json()
        self.assertEqual(r["refund"], 40000)
        pays = self.c.get("/api/payments", headers=h).get_json()["payments"]
        self.assertTrue(any(p["type"] == "refund" and p["booking_id"] == far for p in pays))
        near = self.book("Fairy", 1, 2, headers=h).get_json()["id"]
        self.c.post(f"/api/bookings/{near}/pay", json=GOOD_CARD, headers=h)
        r2 = self.c.post(f"/api/bookings/{near}/cancel", headers=h).get_json()
        self.assertEqual(r2["refund"], 0)
        self.assertIn("No refund", r2["message"])

    def test_admin_sees_all_payments(self):  # US-22
        r = self.c.get("/api/payments", headers=self.admin()).get_json()
        self.assertGreater(len(r["payments"]), 3)
        self.assertEqual(self.c.get("/api/payments").status_code, 401)


class TestCoupons(Base):
    def test_coupon_applies_and_rejects(self):  # US-17
        r = self.book("Chitral", 140, 142, 2, coupon_code="welcome10")
        d = r.get_json()
        self.assertEqual(r.status_code, 201)
        self.assertEqual(d["subtotal"], 32000)
        self.assertEqual(d["discount"], 3200)
        self.assertEqual(d["total"], 28800)
        bad = self.book("Chitral", 150, 152, coupon_code="SUMMER2025")
        self.assertEqual(bad.status_code, 400)
        self.assertIn("expired", bad.get_json()["error"])
        self.assertEqual(self.book("Chitral", 160, 162, coupon_code="NOPE").status_code, 400)
        self.assertEqual(self.book("Chitral", 170, 172, coupon_code="STAFF50").status_code, 400)  # inactive

    def test_coupon_check_endpoint(self):
        r = self.c.post("/api/coupons/check", json={"code": "SAVE1000", "subtotal": 5000}, headers=self.customer())
        self.assertEqual(r.get_json()["total"], 4000)

    def test_admin_coupon_crud(self):  # US-21
        h = self.admin()
        body = {"code": "test20", "discount_type": "percent", "value": 20, "expires_on": D(30), "max_uses": 3}
        r = self.c.post("/api/admin/coupons", json=body, headers=h)
        self.assertEqual(r.status_code, 201, r.get_json())
        cid = r.get_json()["id"]
        self.assertEqual(self.c.post("/api/admin/coupons", json=body, headers=h).status_code, 400)  # duplicate
        self.assertEqual(self.c.post("/api/admin/coupons", json=dict(body, code="X", value=500), headers=h).status_code, 400)
        self.assertEqual(self.c.put(f"/api/admin/coupons/{cid}", json=dict(body, value=25), headers=h).status_code, 200)
        self.assertEqual(self.c.post("/api/admin/coupons", json=body, headers=self.customer()).status_code, 403)
        self.assertEqual(self.c.delete(f"/api/admin/coupons/{cid}", headers=h).status_code, 200)

    def test_usage_limit(self):
        h = self.admin()
        cid = self.c.post("/api/admin/coupons", json={"code": "ONCE", "discount_type": "fixed", "value": 500,
                                                      "max_uses": 1}, headers=h).get_json()["id"]
        self.assertEqual(self.book("Karachi", 180, 181, coupon_code="ONCE").status_code, 201)
        self.assertEqual(self.book("Karachi", 190, 191, coupon_code="ONCE").status_code, 400)
        self.c.delete(f"/api/admin/coupons/{cid}", headers=h)


class TestReviews(Base):
    def test_review_only_after_trip(self):  # US-13
        h = self.customer()
        future = self.book("Karachi", 200, 201, headers=h).get_json()["id"]
        r = self.c.post("/api/reviews", json={"booking_id": future, "rating": 5, "comment": "Great"}, headers=h)
        self.assertEqual(r.status_code, 409)
        done = [b for b in self.c.get("/api/bookings", headers=h).get_json()["bookings"] if b["can_review"]][0]
        bad = self.c.post("/api/reviews", json={"booking_id": done["id"], "rating": 9, "comment": ""}, headers=h)
        self.assertEqual(set(bad.get_json()["fields"]), {"rating", "comment"})
        ok = self.c.post("/api/reviews", json={"booking_id": done["id"], "rating": 4, "comment": "Nice stay"}, headers=h)
        self.assertEqual(ok.status_code, 201)
        self.assertEqual(self.c.post("/api/reviews", json={"booking_id": done["id"], "rating": 4, "comment": "again"},
                                     headers=h).status_code, 409)
        detail = self.c.get(f"/api/listings/{done['listing_id']}").get_json()["listing"]
        self.assertTrue(any(x["comment"] == "Nice stay" for x in detail["reviews"]))

    def test_edit_delete_and_moderation(self):  # US-27, US-28, US-25
        h = self.customer()
        mine = self.c.get("/api/my/reviews", headers=h).get_json()["reviews"]
        rid = mine[0]["id"]
        self.assertEqual(self.c.put(f"/api/reviews/{rid}", json={"rating": 3, "comment": "Changed my mind"}, headers=h).status_code, 200)
        sara = self.login("sara@travelease.com", "customer123")
        self.assertEqual(self.c.delete(f"/api/reviews/{rid}", headers=sara).status_code, 404)
        self.assertEqual(self.c.delete(f"/api/reviews/{rid}", headers=self.admin()).status_code, 200)
        self.assertEqual(self.c.get("/api/provider/reviews", headers=self.provider()).status_code, 200)

    def test_rating_blend(self):
        lid = self.listing_id("Skardu")  # base rating 4.8 blended with Sara's 4-star review: (4.8*3 + 4) / 4
        d = self.c.get(f"/api/listings/{lid}").get_json()["listing"]
        self.assertEqual(d["review_count"], 1)
        self.assertEqual(d["rating"], 4.6)


class TestWishlist(Base):
    def test_wishlist_crud(self):  # US-14
        h = self.login("sara@travelease.com", "customer123")
        lid = self.listing_id("Swat")
        self.assertEqual(self.c.post("/api/wishlist", json={"listing_id": lid}, headers=h).status_code, 201)
        self.assertEqual(self.c.post("/api/wishlist", json={"listing_id": lid}, headers=h).status_code, 409)
        self.assertEqual(self.c.post("/api/wishlist", json={"listing_id": 99999}, headers=h).status_code, 404)
        self.assertEqual(len(self.c.get("/api/wishlist", headers=h).get_json()["listings"]), 1)
        res = self.c.get("/api/listings?destination=Swat", headers=h).get_json()["listings"][0]
        self.assertTrue(res["wishlisted"])
        self.assertEqual(self.c.delete(f"/api/wishlist/{lid}", headers=h).status_code, 200)
        self.assertEqual(self.c.delete(f"/api/wishlist/{lid}", headers=h).status_code, 404)
        self.assertEqual(self.c.get("/api/wishlist", headers=self.provider()).status_code, 403)


class TestProviderAndEmails(Base):
    def test_provider_bookings_are_isolated(self):  # US-15, US-26
        self.book("Hunza", 210, 212)
        p1 = self.c.get("/api/provider/bookings", headers=self.provider()).get_json()
        self.assertTrue(p1["bookings"])
        self.assertTrue(all(b["title"] != "Chitral Kalash Valley Tour" for b in p1["bookings"]))
        self.assertIn("net", p1["summary"])
        p2 = self.login("provider2@travelease.com", "provider123")
        titles = {b["title"] for b in self.c.get("/api/provider/bookings", headers=p2).get_json()["bookings"]}
        self.assertNotIn("Hunza Serene Inn", titles)
        self.assertEqual(self.c.get("/api/provider/bookings", headers=self.customer()).status_code, 403)

    def test_confirmation_email(self):  # US-12
        h = self.customer()
        self.book("Murree", 220, 221, headers=h)
        mails = self.c.get("/api/emails", headers=h).get_json()["emails"]
        self.assertTrue(any(m["subject"].startswith("Booking confirmed - Murree") for m in mails))
        mid = mails[0]["id"]
        self.assertEqual(self.c.delete(f"/api/emails/{mid}", headers=h).status_code, 200)
        self.assertEqual(self.c.delete(f"/api/emails/{mid}", headers=h).status_code, 404)

    def test_delete_cancelled_unpaid_booking(self):
        h = self.customer()
        bid = self.book("Murree", 230, 231, headers=h).get_json()["id"]
        self.assertEqual(self.c.delete(f"/api/bookings/{bid}", headers=h).status_code, 409)  # still active
        self.c.post(f"/api/bookings/{bid}/cancel", headers=h)
        self.assertEqual(self.c.delete(f"/api/bookings/{bid}", headers=h).status_code, 200)


class TestAdmin(Base):
    def test_block_unblock(self):  # US-16
        a = self.admin()
        self.c.post("/api/register", json={"name": "Tmp", "email": "tmp@test.com", "password": "secret1", "role": "customer"})
        tmp = self.login("tmp@test.com", "secret1")
        users = self.c.get("/api/admin/users?q=tmp@test", headers=a).get_json()["users"]
        uid = users[0]["id"]
        self.assertEqual(self.c.post(f"/api/admin/users/{uid}/block", headers=a).status_code, 200)
        self.assertEqual(self.c.get("/api/me", headers=tmp).status_code, 401)  # session ended
        r = self.c.post("/api/login", json={"email": "tmp@test.com", "password": "secret1"})
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.c.post(f"/api/admin/users/{uid}/unblock", headers=a).status_code, 200)
        self.assertEqual(self.c.post("/api/login", json={"email": "tmp@test.com", "password": "secret1"}).status_code, 200)
        admin_id = self.c.get("/api/admin/users?role=admin", headers=a).get_json()["users"][0]["id"]
        self.assertEqual(self.c.post(f"/api/admin/users/{admin_id}/block", headers=a).status_code, 409)
        self.assertEqual(self.c.post(f"/api/admin/users/{uid}/block", headers=self.customer()).status_code, 403)

    def test_user_crud(self):  # US-23
        a = self.admin()
        body = {"name": "New Provider", "email": "newp@test.com", "password": "secret1", "role": "provider"}
        r = self.c.post("/api/admin/users", json=body, headers=a)
        self.assertEqual(r.status_code, 201, r.get_json())
        uid = r.get_json()["id"]
        self.assertEqual(self.c.post("/api/admin/users", json=body, headers=a).status_code, 400)
        self.assertEqual(self.c.put(f"/api/admin/users/{uid}", json=dict(body, name="Renamed", password=""), headers=a).status_code, 200)
        self.assertEqual(self.c.delete(f"/api/admin/users/{uid}", headers=a).status_code, 200)
        ali = [u for u in self.c.get("/api/admin/users?q=ali", headers=a).get_json()["users"]][0]
        self.assertEqual(self.c.delete(f"/api/admin/users/{ali['id']}", headers=a).status_code, 409)  # has bookings

    def test_dashboard(self):  # US-18
        d = self.c.get("/api/admin/dashboard", headers=self.admin()).get_json()
        for key in ("users", "listings", "bookings", "revenue", "reviews", "top_destinations", "monthly", "recent"):
            self.assertIn(key, d)
        self.assertGreater(d["revenue"]["gross"], 0)
        self.assertEqual(self.c.get("/api/admin/dashboard", headers=self.customer()).status_code, 403)


class TestAccount(Base):
    def test_password_reset(self):  # US-20
        self.c.post("/api/register", json={"name": "Reset Me", "email": "reset@test.com", "password": "oldpass1", "role": "customer"})
        r = self.c.post("/api/forgot-password", json={"email": "reset@test.com"}).get_json()
        token = r["demo_link"].split("token=")[1]
        unknown = self.c.post("/api/forgot-password", json={"email": "nobody@test.com"}).get_json()
        self.assertNotIn("demo_link", unknown)
        self.assertEqual(unknown["message"], r["message"])
        self.assertEqual(self.c.post("/api/reset-password", json={"token": token, "password": "123"}).status_code, 400)
        self.assertEqual(self.c.post("/api/reset-password", json={"token": token, "password": "newpass1"}).status_code, 200)
        self.assertEqual(self.c.post("/api/reset-password", json={"token": token, "password": "newpass2"}).status_code, 400)  # used
        self.assertEqual(self.c.post("/api/login", json={"email": "reset@test.com", "password": "newpass1"}).status_code, 200)
        self.assertEqual(self.c.post("/api/login", json={"email": "reset@test.com", "password": "oldpass1"}).status_code, 401)

    def test_profile_and_password_change(self):  # US-24
        self.c.post("/api/register", json={"name": "Prof", "email": "prof@test.com", "password": "secret1", "role": "customer"})
        h = self.login("prof@test.com", "secret1")
        self.assertEqual(self.c.put("/api/me", json={"name": "", "phone": "12"}, headers=h).status_code, 400)
        ok = self.c.put("/api/me", json={"name": "Prof Updated", "phone": "03001234567"}, headers=h)
        self.assertEqual(ok.get_json()["user"]["name"], "Prof Updated")
        bad = self.c.post("/api/me/password", json={"current_password": "wrong", "new_password": "abcdef"}, headers=h)
        self.assertEqual(bad.status_code, 400)
        self.assertEqual(self.c.post("/api/me/password", json={"current_password": "secret1", "new_password": "abcdef"},
                                     headers=h).status_code, 200)

    def test_sprint01_database_is_upgraded(self):
        """A database created in Sprint 01 gets the new columns and demo data."""
        import sqlite3
        path = tempfile.NamedTemporaryFile(suffix=".db", delete=False).name
        db = sqlite3.connect(path)
        db.executescript("""CREATE TABLE users (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL, role TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE listings (id INTEGER PRIMARY KEY AUTOINCREMENT, provider_id INTEGER NOT NULL, title TEXT NOT NULL,
            destination TEXT NOT NULL, type TEXT NOT NULL, price REAL NOT NULL, capacity INTEGER NOT NULL, rating REAL NOT NULL DEFAULT 0,
            description TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'pending', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE bookings (id INTEGER PRIMARY KEY AUTOINCREMENT, listing_id INTEGER NOT NULL, customer_id INTEGER NOT NULL,
            check_in TEXT NOT NULL, check_out TEXT NOT NULL, guests INTEGER NOT NULL, total REAL NOT NULL,
            status TEXT NOT NULL DEFAULT 'confirmed', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
            INSERT INTO users (name,email,password_hash,role) VALUES ('Old','customer@travelease.com','x','customer'),
              ('Prov','provider@travelease.com','x','provider');
            INSERT INTO listings (provider_id,title,destination,type,price,capacity,rating,status) VALUES (2,'Hunza Serene Inn','Hunza','hotel',8500,4,4.6,'approved'),
              (2,'Skardu Lakes Package','Skardu','package',22000,6,4.8,'approved'),(2,'Murree Hills Resort','Murree','hotel',6000,4,4.2,'approved'),
              (2,'Swat Valley Tour','Swat','package',15000,8,4.4,'approved'),(2,'Lahore Heritage Stay','Lahore','hotel',4500,3,4.1,'approved'),
              (2,'Naran Kaghan Adventure','Naran','package',18000,6,4.7,'approved');
            INSERT INTO bookings (listing_id,customer_id,check_in,check_out,guests,total) VALUES (1,1,'2030-01-01','2030-01-03',2,17000);""")
        db.commit()
        db.close()
        old_path = travelease.DB_PATH
        travelease.DB_PATH = path
        try:
            travelease.init_db()
            db = sqlite3.connect(path)
            cols = [r[1] for r in db.execute("PRAGMA table_info(bookings)")]
            self.assertIn("payment_status", cols)
            self.assertEqual(db.execute("SELECT payment_status, subtotal FROM bookings").fetchone(), ("unpaid", 17000.0))
            self.assertGreater(db.execute("SELECT COUNT(*) FROM coupons").fetchone()[0], 0)
            db.close()
        finally:
            travelease.DB_PATH = old_path


if __name__ == "__main__":
    unittest.main(verbosity=2)
