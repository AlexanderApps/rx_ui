"""Transfer funds (rx_ui.api.funds): an Internal Transfer payment entry from one of the
branch's ways to pay to another bank or cash account, with the rules around it; Payments by
Method shows it as a Transfer."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, nowdate

from rx_ui.api import funds as F


class TestFunds(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.ctx = F.context()
		self.b = next((b for b in self.ctx["branches"] if b["name"] == "Adenta"), None)
		if not self.b or not self.b["from"]:
			self.skipTest("needs Adenta's ways to pay")
		self.momo = next((m for m in self.b["from"] if m["mode"] == "Mobile Money"), None)
		self.bank = next((d for d in self.b["to"] if d["type"] == "Bank" and d["account"] != (self.momo or {}).get("account")), None)
		if not self.momo or not self.bank:
			self.skipTest("needs Mobile Money and a bank account")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_context(self):
		self.assertIn("balance", self.momo)
		self.assertEqual([d["type"] for d in self.b["to"]], sorted((d["type"] for d in self.b["to"]), key=lambda t: t != "Bank"))  # banks first

	def test_transfer_and_report(self):
		before = self.momo["balance"]
		r = F.transfer("Adenta", "Mobile Money", self.bank["account"], 12.5, reference_no="BANK-SLIP-7", note="Banking")
		self.assertTrue(r["submitted"])
		pe = frappe.get_doc("Payment Entry", r["name"])
		self.assertEqual((pe.payment_type, pe.paid_from, pe.paid_to, pe.paid_amount, pe.reference_no, pe.cost_center), ("Internal Transfer", self.momo["account"], self.bank["account"], 12.5, "BANK-SLIP-7", frappe.db.get_value("Rx Branch", "Adenta", "cost_center")))
		self.assertAlmostEqual(r["balance"], before - 12.5, places=2)
		from rx_setup.payments_by_method import data

		row = next(x for x in data({"method": "Mobile Money", "branch": "Adenta", "from_date": nowdate(), "to_date": nowdate()})["rows"] if x["voucher"] == pe.name)
		self.assertEqual((row["kind"], row["amount_out"], row["reference"]), ("Transfer", 12.5, "BANK-SLIP-7"))

	def test_rules(self):
		with self.assertRaises(frappe.ValidationError):  # a bank needs its reference
			F.transfer("Adenta", "Mobile Money", self.bank["account"], 5)
		with self.assertRaises(frappe.ValidationError):
			F.transfer("Adenta", "Mobile Money", self.bank["account"], 0, reference_no="X")
		with self.assertRaises(frappe.ValidationError):  # not to itself
			F.transfer("Adenta", "Mobile Money", self.momo["account"], 5, reference_no="X")
		with self.assertRaises(frappe.ValidationError):  # not a way to pay here
			F.transfer("Adenta", "Kumasi Cash", self.bank["account"], 5, reference_no="X")
		with self.assertRaises(frappe.ValidationError):  # not a bank or cash account
			F.transfer("Adenta", "Mobile Money", frappe.db.get_value("Account", {"company": self.b["company"], "root_type": "Income", "is_group": 0}), 5, reference_no="X")
		with self.assertRaises(frappe.ValidationError):
			F.transfer("Adenta", "Mobile Money", self.bank["account"], 5, reference_no="X", reference_date=add_days(nowdate(), 3))

	def test_branch_and_role(self):
		if frappe.db.exists("User", "pk@rxtest.com"):
			self.assertEqual(F.can_use("pk@rxtest.com"), bool(frappe.has_permission("Payment Entry", "create", user="pk@rxtest.com")))
			if not F.can_use("pk@rxtest.com"):
				frappe.set_user("pk@rxtest.com")
				with self.assertRaises(frappe.PermissionError):
					F.context()
