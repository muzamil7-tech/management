"""Run from the project folder:  python -m unittest discover -s tests -v"""
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import db
from app import TIME_FORMAT, create_app, pickup_slots


class CcmsTest(unittest.TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix=".db")
        os.close(handle)
        self.app = create_app({"DATABASE": self.path, "SLOT_CAPACITY": 2, "TESTING": True})
        self.client = self.app.test_client()
        self.conn = db.connect(self.path)

    def tearDown(self):
        self.conn.close()
        os.remove(self.path)

    def item(self, name):
        return self.conn.execute("SELECT * FROM menu_items WHERE name = ?", (name,)).fetchone()

    def order(self, name="Chicken Biryani", quantity="2", slot=-1, **changes):
        form = {"student_id": "S2025065000", "student_name": "Test Student", "note": "",
                "pickup_time": pickup_slots(datetime.now(), False)[slot],
                "payment_method": "JazzCash", f"qty_{self.item(name)['id']}": quantity}
        return self.client.post("/orders", data={**form, **changes})

    def last_order(self):
        return self.conn.execute("SELECT * FROM orders ORDER BY id DESC").fetchone()

    # Menu management
    def test_create_read_update_delete_item(self):
        form = {"name": "Club Sandwich", "category": "Snacks", "price": "250",
                "stock": "12", "available": "1"}
        self.client.post("/admin/menu", data=form)
        self.assertIn(b"Club Sandwich", self.client.get("/").data)
        item_id = self.item("Club Sandwich")["id"]
        self.client.post(f"/admin/menu/{item_id}/edit", data={**form, "price": "270"})
        self.assertEqual(self.item("Club Sandwich")["price"], 270)
        self.client.post(f"/admin/menu/{item_id}/delete")
        self.assertIsNone(self.item("Club Sandwich"))

    def test_invalid_item_is_rejected(self):
        response = self.client.post("/admin/menu", data={"name": "X", "price": "-5", "stock": "a"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM menu_items").fetchone()[0], 10)

    def test_duplicate_item_name_is_rejected(self):
        response = self.client.post("/admin/menu", data={
            "name": "chai", "category": "Drinks", "price": "50", "stock": "5"})
        self.assertIn(b"already exists", response.data)

    # Ordering
    def test_order_saves_total_and_reduces_stock(self):
        self.assertEqual(self.order().status_code, 302)
        self.assertEqual(self.last_order()["total"], 560)
        self.assertRegex(self.last_order()["token"], r"^\d{4}$")
        self.assertEqual(self.item("Chicken Biryani")["stock"], 38)

    def test_invalid_order_is_rejected(self):
        for changes in ({"student_id": "123"}, {"student_name": ""}, {"pickup_time": "2020-01-01 10:00"},
                        {"payment_method": "Cash"}):
            self.assertEqual(self.order(**changes).status_code, 400, changes)
        self.assertEqual(self.order(quantity="0").status_code, 400)
        self.assertEqual(self.order(quantity="11").status_code, 400)
        self.assertIsNone(self.last_order())

    def test_out_of_stock_item_cannot_be_ordered(self):
        self.assertEqual(self.order("Chicken Karahi", "1").status_code, 409)
        self.assertIsNone(self.last_order())

    def test_full_slot_is_rejected(self):
        self.order()
        self.order()
        self.assertEqual(self.order().status_code, 409)
        self.assertEqual(self.item("Chicken Biryani")["stock"], 36)

    def test_cancel_restores_stock(self):
        self.order()
        self.client.post(f"/orders/{self.last_order()['pickup_code']}/cancel")
        self.assertEqual(self.last_order()["status"], "Cancelled")
        self.assertEqual(self.item("Chicken Biryani")["stock"], 40)

    def test_late_cancel_is_rejected(self):
        self.order()
        soon = (datetime.now() + timedelta(minutes=5)).strftime(TIME_FORMAT)
        self.conn.execute("UPDATE orders SET pickup_time = ?", (soon,))
        self.client.post(f"/orders/{self.last_order()['pickup_code']}/cancel")
        self.assertEqual(self.last_order()["status"], "Pending")

    # Kitchen and handover
    def test_kitchen_queue_is_sorted_by_pickup_time(self):
        self.order(slot=-1)
        self.order(slot=0)
        times = [o["pickup_time"] for o in db.kitchen_queue(self.conn)]
        self.assertEqual(times, sorted(times))

    def test_order_is_claimed_only_once(self):
        self.order()
        order = self.last_order()
        early = self.client.post("/kitchen/claim", data={"token": order["token"]}, follow_redirects=True)
        self.assertIn(b"cannot be handed over", early.data)
        self.client.post(f"/kitchen/{order['id']}/advance")
        self.client.post(f"/kitchen/{order['id']}/advance")
        self.client.post("/kitchen/claim", data={"token": order["pickup_code"]})
        self.assertEqual(self.last_order()["status"], "Claimed")
        again = self.client.post("/kitchen/claim", data={"token": order["token"]}, follow_redirects=True)
        self.assertIn(b"already been collected", again.data)

    def test_old_order_survives_item_deletion(self):
        self.order()
        self.client.post(f"/admin/menu/{self.item('Chicken Biryani')['id']}/delete")
        page = self.client.get(f"/orders/{self.last_order()['pickup_code']}")
        self.assertIn(b"Chicken Biryani", page.data)

    def test_opening_hours(self):
        self.assertEqual(pickup_slots(datetime(2026, 12, 22, 22, 0), True), [])
        self.assertEqual(pickup_slots(datetime(2026, 12, 22, 9, 0), True)[0], "2026-12-22 09:15")


if __name__ == "__main__":
    unittest.main()
