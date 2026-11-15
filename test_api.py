"""Automated tests for Sprint 01 (maps to FR-AUTH, FR-LST, FR-SRCH, FR-BKG).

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


class TestAuth(Base):
    def test_fr_auth_01_register(self):  # FR-AUTH-01
        r = self.c.post("/api/register", json={"name": "Sara", "email": "sara@test.com",
                                               "password": "secret1", "role": "customer"})
        self.assertEqual(r.status_code, 201)

    def test_fr_auth_02_duplicate_and_invalid(self):  # FR-AUTH-02
        payload = {"name": "Bilal", "email": "bilal@test.com", "password": "secret1", "role": "provider"}
        self.assertEqual(self.c.post("/api/register", json=payload).status_code, 201)
        r = self.c.post("/api/register", json=payload)
        self.assertEqual(r.status_code, 409)
        self.assertIn("already registered", r.get_json()["error"])
        bad = self.c.post("/api/register", json={"name": "", "email": "x", "password": "12", "role": "admin"})
        self.assertEqual(bad.status_code, 400)
        self.assertEqual(set(bad.get_json()["fields"]), {"name", "email", "password", "role"})

    def test_fr_auth_03_login_each_role(self):  # FR-AUTH-03
        for email, pw, role in [("customer@travelease.com", "customer123", "customer"),
                                ("provider@travelease.com", "provider123", "provider"),
                                ("admin@travelease.com", "admin123", "admin")]:
            r = self.c.post("/api/login", json={"email": email, "password": pw})
            self.assertEqual(r.get_json()["user"]["role"], role)

    def test_fr_auth_04_wrong_password_and_logout(self):  # FR-AUTH-04
        r = self.c.post("/api/login", json={"email": "customer@travelease.com", "password": "nope"})
        self.assertEqual(r.status_code, 401)
        self.assertEqual(r.get_json()["error"], "Invalid email or password.")
        h = self.customer()
        self.assertEqual(self.c.get("/api/me", headers=h).status_code, 200)
        self.assertEqual(self.c.post("/api/logout", headers=h).status_code, 200)
        self.assertEqual(self.c.get("/api/me", headers=h).status_code, 401)


class TestListings(Base):
    good = {"title": "Test Inn", "destination": "Gwadar", "type": "hotel",
            "price": 5000, "capacity": 3, "description": "Sea view."}

    def test_fr_lst_01_only_provider_creates(self):  # FR-LST-01
        self.assertEqual(self.c.post("/api/provider/listings", json=self.good, headers=self.customer()).status_code, 403)
        self.assertEqual(self.c.post("/api/provider/listings", json=self.good).status_code, 401)
        r = self.c.post("/api/provider/listings", json=self.good, headers=self.provider())
        self.assertEqual(r.status_code, 201)

    def test_fr_lst_02_pending_and_validation(self):  # FR-LST-02
        h = self.provider()
        lid = self.c.post("/api/provider/listings", json=self.good, headers=h).get_json()["id"]
        mine = self.c.get("/api/provider/listings", headers=h).get_json()["listings"]
        self.assertEqual([x for x in mine if x["id"] == lid][0]["status"], "pending")
        bad = dict(self.good, title="", price=0)
        r = self.c.post("/api/provider/listings", json=bad, headers=h)
        self.assertEqual(r.status_code, 400)
        self.assertEqual(set(r.get_json()["fields"]), {"title", "price"})

    def test_fr_lst_03_edit_delete_own_only(self):  # FR-LST-03
        h = self.provider()
        lid = self.c.post("/api/provider/listings", json=self.good, headers=h).get_json()["id"]
        upd = dict(self.good, title="Renamed Inn")
        self.assertEqual(self.c.put(f"/api/provider/listings/{lid}", json=upd, headers=h).status_code, 200)
        # another provider cannot touch it
        self.c.post("/api/register", json={"name": "Other", "email": "other@test.com",
                                           "password": "secret1", "role": "provider"})
        other = self.login("other@test.com", "secret1")
        self.assertEqual(self.c.put(f"/api/provider/listings/{lid}", json=upd, headers=other).status_code, 403)
        self.assertEqual(self.c.delete(f"/api/provider/listings/{lid}", headers=other).status_code, 403)
        self.assertEqual(self.c.delete(f"/api/provider/listings/{lid}", headers=h).status_code, 200)

    def test_fr_lst_04_admin_approve_reject(self):  # FR-LST-04
        ph, ah = self.provider(), self.admin()
        lid = self.c.post("/api/provider/listings", json=dict(self.good, destination="Zhob"), headers=ph).get_json()["id"]
        self.assertEqual(self.c.get("/api/listings?destination=Zhob").get_json()["count"], 0)
        self.assertEqual(self.c.post(f"/api/admin/listings/{lid}/approve", headers=self.customer()).status_code, 403)
        self.assertEqual(self.c.post(f"/api/admin/listings/{lid}/approve", headers=ah).status_code, 200)
        self.assertEqual(self.c.get("/api/listings?destination=Zhob").get_json()["count"], 1)
        self.assertEqual(self.c.post(f"/api/admin/listings/{lid}/reject", headers=ah).status_code, 200)
        self.assertEqual(self.c.get("/api/listings?destination=Zhob").get_json()["count"], 0)
        pend = self.c.get("/api/admin/listings?status=pending", headers=ah).get_json()["listings"]
        self.assertTrue(all(x["status"] == "pending" for x in pend))


class TestSearch(Base):
    def test_fr_srch_01_destination_and_availability(self):  # FR-SRCH-01
        r = self.c.get("/api/listings?destination=hunza").get_json()
        self.assertEqual(r["count"], 1)
        self.assertEqual(r["listings"][0]["destination"], "Hunza")
        self.assertEqual(self.c.get("/api/listings?destination=Islamabad").get_json()["count"], 0)  # pending hidden

    def test_fr_srch_02_empty_and_bad_dates(self):  # FR-SRCH-02
        self.assertEqual(self.c.get("/api/listings?destination=Atlantis").get_json()["count"], 0)
        r = self.c.get(f"/api/listings?check_in={D(10)}&check_out={D(8)}")
        self.assertEqual(r.status_code, 400)
        self.assertIn("after check-in", r.get_json()["error"])

    def test_fr_srch_03_filters(self):  # FR-SRCH-03
        r = self.c.get("/api/listings?max_price=7000&min_rating=4.2").get_json()
        self.assertGreater(r["count"], 0)
        for x in r["listings"]:
            self.assertLessEqual(x["price"], 7000)
            self.assertGreaterEqual(x["rating"], 4.2)

    def test_fr_srch_04_details(self):  # FR-SRCH-04
        lid = self.c.get("/api/listings?destination=Skardu").get_json()["listings"][0]["id"]
        d = self.c.get(f"/api/listings/{lid}").get_json()["listing"]
        for key in ("title", "destination", "type", "price", "capacity", "rating", "description"):
            self.assertIn(key, d)
        self.assertEqual(self.c.get("/api/listings/9999").status_code, 404)


class TestBooking(Base):
    def listing_id(self, city):
        return self.c.get(f"/api/listings?destination={city}").get_json()["listings"][0]["id"]

    def test_fr_bkg_01_total_and_roles(self):  # FR-BKG-01
        lid = self.listing_id("Murree")  # 6000 per night, capacity 4
        body = {"listing_id": lid, "check_in": D(20), "check_out": D(23), "guests": 2}
        self.assertEqual(self.c.post("/api/bookings", json=body).status_code, 401)
        self.assertEqual(self.c.post("/api/bookings", json=body, headers=self.provider()).status_code, 403)
        r = self.c.post("/api/bookings", json=body, headers=self.customer())
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.get_json()["total"], 18000)
        self.assertEqual(r.get_json()["nights"], 3)

    def test_fr_bkg_02_overlap_and_capacity(self):  # FR-BKG-02
        lid = self.listing_id("Lahore")  # capacity 3
        h = self.customer()
        ok = {"listing_id": lid, "check_in": D(30), "check_out": D(33), "guests": 2}
        self.assertEqual(self.c.post("/api/bookings", json=ok, headers=h).status_code, 201)
        clash = dict(ok, check_in=D(32), check_out=D(35))
        r = self.c.post("/api/bookings", json=clash, headers=h)
        self.assertEqual(r.status_code, 409)
        # back-to-back is allowed (check-out day = next check-in day)
        self.assertEqual(self.c.post("/api/bookings", json=dict(ok, check_in=D(33), check_out=D(34)), headers=h).status_code, 201)
        too_many = dict(ok, check_in=D(60), check_out=D(61), guests=9)
        self.assertEqual(self.c.post("/api/bookings", json=too_many, headers=h).status_code, 400)
        past = dict(ok, check_in=D(-3), check_out=D(-1))
        self.assertEqual(self.c.post("/api/bookings", json=past, headers=h).status_code, 400)

    def test_search_hides_booked_dates(self):
        lid = self.listing_id("Naran")
        self.c.post("/api/bookings", json={"listing_id": lid, "check_in": D(40), "check_out": D(42), "guests": 2},
                    headers=self.customer())
        hidden = self.c.get(f"/api/listings?destination=Naran&check_in={D(41)}&check_out={D(43)}").get_json()
        self.assertEqual(hidden["count"], 0)
        shown = self.c.get(f"/api/listings?destination=Naran&check_in={D(45)}&check_out={D(47)}").get_json()
        self.assertEqual(shown["count"], 1)

    def test_fr_bkg_03_04_list_and_cancel(self):  # FR-BKG-03, FR-BKG-04
        lid = self.listing_id("Swat")
        h = self.customer()
        bid = self.c.post("/api/bookings", json={"listing_id": lid, "check_in": D(50), "check_out": D(52), "guests": 4},
                          headers=h).get_json()["id"]
        mine = self.c.get("/api/bookings", headers=h).get_json()["bookings"]
        self.assertIn(bid, [b["id"] for b in mine])
        self.assertEqual(self.c.post(f"/api/bookings/{bid}/cancel", headers=h).status_code, 200)
        self.assertEqual(self.c.post(f"/api/bookings/{bid}/cancel", headers=h).status_code, 409)
        # dates are free again
        again = self.c.post("/api/bookings", json={"listing_id": lid, "check_in": D(50), "check_out": D(52), "guests": 4}, headers=h)
        self.assertEqual(again.status_code, 201)
        # another customer cannot see or cancel it
        self.c.post("/api/register", json={"name": "Zed", "email": "zed@test.com", "password": "secret1", "role": "customer"})
        zed = self.login("zed@test.com", "secret1")
        self.assertEqual(self.c.get("/api/bookings", headers=zed).get_json()["bookings"], [])
        self.assertEqual(self.c.post(f"/api/bookings/{again.get_json()['id']}/cancel", headers=zed).status_code, 404)


if __name__ == "__main__":
    unittest.main(verbosity=2)
