"""Batches (rx_ui.api.batches). Rolled back after each test.
bench --site <test-site> run-tests --module rx_ui.tests.test_batches
"""

import unittest

import frappe
from frappe.utils import add_days, flt, getdate, nowdate

from rx_ui import scope
from rx_ui.api import batches as B


class TestBatches(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_stock_matches_erpnext(self):
		from erpnext.stock.doctype.batch.batch import get_batch_qty

		mine = [w["name"] for w in scope.my_warehouses()]
		got = B.stock(mine)
		self.assertTrue(got, "test data: batches with stock")
		for (b, w), q in list(got.items())[:40]:
			self.assertAlmostEqual(q, flt(get_batch_qty(batch_no=b, warehouse=w, for_stock_levels=True)), places=3, msg=f"{b} {w}")

	def test_lists(self):
		here = B.overview("here")
		self.assertEqual(len(here["rows"]), min(here["counts"]["here"], B.PAGE))
		self.assertTrue(all(r["qty"] > 0 for r in here["rows"]))
		exp = B.overview("expiring")
		self.assertTrue(all(r["soon"] for r in exp["rows"]))
		gone = B.overview("expired")
		self.assertTrue(all(r["expired"] and r["days"] < 0 for r in gone["rows"]))
		dates = [r["expiry_date"] for r in here["rows"] if r["expiry_date"]]
		self.assertEqual(dates, sorted(dates))  # soonest first
		every = B.overview("all")
		self.assertTrue(every["rows"])
		one = here["rows"][0]
		self.assertIn(one["batch_no"], [r["batch_no"] for r in B.overview("here", txt=one["batch_no"])["rows"]])

	def test_one_batch_and_its_dates(self):
		b = B.overview("here")["rows"][0]["batch_no"]
		got = B.get(b)
		self.assertAlmostEqual(got["qty"], sum(w["qty"] for w in got["here"]), places=3)
		self.assertTrue(got["moves"])
		exp = str(add_days(nowdate(), 400))
		after = B.save(b, expiry_date=exp, manufacturing_date=str(add_days(nowdate(), -30)))
		self.assertEqual(after["expiry_date"], exp)
		self.assertTrue(frappe.db.exists("Comment", {"reference_doctype": "Batch", "reference_name": b, "content": ("like", "%Dates corrected%")}))
		with self.assertRaises(frappe.ValidationError):
			B.save(b, expiry_date=str(add_days(nowdate(), 10)), manufacturing_date=str(add_days(nowdate(), 20)))
		self.assertEqual(B.toggle(b, 1)["disabled"], 1)

	def test_expired_with_stock_offers_write_off(self):
		gone = B.overview("expired")["rows"]
		if gone:
			self.assertTrue(B.get(gone[0]["batch_no"])["can_write_off"])

	def test_rights(self):
		clerk = "rxui-batch-clerk@example.com"
		if not frappe.db.exists("User", clerk):
			frappe.get_doc({"doctype": "User", "email": clerk, "first_name": "Clerk", "send_welcome_email": 0, "roles": [{"role": "Accounts User"}]}).insert(ignore_permissions=True)
		frappe.set_user(clerk)
		if not B.can_edit():
			b = frappe.get_all("Batch", pluck="name", limit=1)[0]
			with self.assertRaises(frappe.PermissionError):
				B.save(b, expiry_date=nowdate())

	def test_callable(self):
		for fn in (B.overview, B.get, B.save, B.toggle):
			self.assertIn(fn, frappe.whitelisted)
