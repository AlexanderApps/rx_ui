"""Payments by method (rx_ui.api.payment_report): who may open it, the choices it sends, a
cashier's own takings only. The figures are rx_setup's (tests there)."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import nowdate

from rx_ui.api import payment_report as P


class TestPaymentReport(IntegrationTestCase):
	def tearDown(self):
		frappe.set_user("Administrator")

	def test_open_and_choices(self):
		if not P.can_use("Administrator"):
			self.skipTest("rx_setup's report not installed")
		frappe.set_user("Administrator")
		d = P.get({"from_date": nowdate(), "to_date": nowdate()}, first=1)
		self.assertIn("Mobile Money", [m["value"] for m in d["methods"]])
		self.assertTrue(d["branches"])
		self.assertIn("cashiers", d)  # a manager filters by cashier
		self.assertEqual(set(d["totals"]), {"amount_in", "amount_out", "net", "count"})
		later = P.get({"from_date": nowdate(), "to_date": nowdate()})
		self.assertNotIn("methods", later)  # the choices come once

	def test_cashier_sees_own(self):
		if not frappe.db.exists("User", "pk@rxtest.com") or not P.can_use("pk@rxtest.com"):
			self.skipTest("no cashier")
		frappe.set_user("pk@rxtest.com")
		d = P.get({"from_date": nowdate(), "to_date": nowdate(), "cashier": "Administrator"}, first=1)
		self.assertEqual(d["cashier"], "pk@rxtest.com")  # asking for someone else's: still their own
		self.assertNotIn("cashiers", d)
		self.assertFalse(d["manager"])

	def test_no_role_refused(self):
		u = "rx-noreport@example.com"
		if not frappe.db.exists("User", u):
			frappe.get_doc({"doctype": "User", "email": u, "first_name": "No", "send_welcome_email": 0, "roles": [{"role": "Stock User"}]}).insert(ignore_permissions=True)
		self.assertFalse(P.can_use(u))
		frappe.set_user(u)
		with self.assertRaises(frappe.PermissionError):
			P.get({})
		frappe.set_user("Administrator")
		frappe.db.rollback()
