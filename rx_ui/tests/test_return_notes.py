"""Returns made (rx_ui.api.return_notes). Rolled back after each test.
bench --site <test-site> run-tests --module rx_ui.tests.test_return_notes
"""

import json
import unittest

import frappe

from rx_ui.api import return_notes as R


class TestReturnNotes(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_customer_returns(self):
		o = R.overview("customers", "all")
		self.assertEqual(o["kind"], "customers")
		for r in o["rows"]:
			self.assertEqual(r["doctype"], "Sales Invoice")
			self.assertGreaterEqual(r["amount"], 0)
			self.assertTrue(frappe.db.get_value("Sales Invoice", r["name"], "is_return"))
		dates = [r["date"] for r in o["rows"]]
		self.assertEqual(dates, sorted(dates, reverse=True))
		self.assertGreaterEqual(o["totals"][0]["count"], len([r for r in o["rows"] if not r["draft"]]))

	def test_a_supplier_return_shows(self):
		from rx_ui.api import supplier_returns as S

		sup = next((s["name"] for s in S.suppliers("") if S.returnable(s["name"])["lines"]), None)
		if not sup:
			self.skipTest("test data: a supplier with returnable stock")
		l = S.returnable(sup)["lines"][0]
		made = S.make(sup, json.dumps([{"item_code": l["item_code"], "batch_no": l["batch_no"], "warehouse": l["warehouse"], "qty": 1}]), "Damaged")["made"][0]
		o = R.overview("suppliers", "30", txt=made["name"])
		self.assertEqual([r["name"] for r in o["rows"]], [made["name"]])
		self.assertEqual(o["rows"][0]["reason"], "Damaged")
		self.assertEqual(o["rows"][0]["against"], made["against"])
		self.assertGreaterEqual(sum(t["count"] for t in o["totals"]), 1)

	def test_search_and_period(self):
		self.assertEqual(R.overview("customers", "30", txt="no-such-thing-xyz")["rows"], [])
		with self.assertRaises(frappe.ValidationError):
			R.overview("customers", "7")

	def test_rights(self):
		clerk = "rxui-returns-clerk@example.com"
		if not frappe.db.exists("User", clerk):
			frappe.get_doc({"doctype": "User", "email": clerk, "first_name": "Clerk", "send_welcome_email": 0}).insert(ignore_permissions=True)
		frappe.set_user(clerk)
		self.assertFalse(R.can_use())
		with self.assertRaises(frappe.PermissionError):
			R.overview()
