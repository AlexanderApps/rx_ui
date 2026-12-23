"""Cheques in Rx UI (rx_ui.api.cheques, Receive payment's Cheque): who, branch limits, the way
to pay offered for customers only, deposit and bounce through rx_setup. The rules are
rx_setup's (tests there)."""

import json

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, nowdate

from rx_ui.api import cheques as Q
from rx_ui.api import funds, payments


class TestCheques(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		try:
			from rx_setup import cheques as C
		except ImportError:
			self.skipTest("rx_setup without cheques")
		if not frappe.db.exists("Rx Branch", "Adenta") or not frappe.get_meta("Payment Entry").has_field("rx_cheque"):
			self.skipTest("needs the test site")
		frappe.db.set_single_value(C.SETTINGS, {"cheques_enabled": 1, "cheques_account": None})
		from rx_setup.engine.base import Context
		from rx_setup.steps.cheques import ChequesStep
		from rx_setup.store import load_from_site

		ctx = Context(loaded=load_from_site(), mode="apply")
		ChequesStep().apply(ctx, ChequesStep().plan(ctx))
		self.C = C

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_way_to_pay_for_customers_only(self):
		ctx = payments.context()
		adenta = next(b for b in ctx["branches"] if b["name"] == "Adenta")
		cheque = next(m for m in adenta["modes"] if m.get("cheque"))
		self.assertEqual((cheque["mode"], cheque["needs_ref"]), ("Cheque", True))
		# not moved as a lump in Transfer funds, and Cheques in Hand isn't a destination there
		f = next(b for b in funds.context()["branches"] if b["name"] == "Adenta")
		self.assertFalse(any(m.get("cheque") for m in f["from"]))
		self.assertNotIn(cheque["account"], [d["account"] for d in f["to"]])

	def test_receive_deposit_bounce(self):
		cust = frappe.db.get_value("Customer", {"disabled": 0, "name": ("not like", "%Walk%")})
		r = payments.record("in", cust, "Adenta", "Cheque", 25, invoices=json.dumps([]), reference_no="CHQ-77", reference_date=add_days(nowdate(), 5))
		pe = r["name"]
		o = Q.overview("In hand", "Adenta")
		row = next(x for x in o["rows"] if x["name"] == pe)
		self.assertEqual((row["cheque_no"], row["due_in"], row["branch"]), ("CHQ-77", 5, "Adenta"))
		self.assertGreaterEqual(o["counts"]["In hand"], 1)
		self.assertEqual(Q.badge(), sum(1 for x in Q.overview("In hand")["rows"] if (x["due_in"] or 0) <= 0))  # post-dated not counted
		bank = next(iter(next(iter(o["banks"].values()))), None)
		if bank:
			with self.assertRaises(frappe.ValidationError):  # post-dated
				Q.deposit(json.dumps([pe]), bank["account"], "S1")
		Q.bounce(pe, "Stopped by the drawer")
		self.assertTrue(any(x["name"] == pe for x in Q.overview("Bounced")["rows"]))
		with self.assertRaises(frappe.ValidationError):  # paying a supplier with Cheque
			sup = frappe.db.get_value("Supplier", {})
			payments.record("out", sup, "Adenta", "Cheque", 5, invoices=json.dumps([]), reference_no="X")

	def test_access(self):
		if frappe.db.exists("User", "pk@rxtest.com"):
			self.assertEqual(Q.can_use("pk@rxtest.com"), bool(frappe.has_permission("Payment Entry", "create", user="pk@rxtest.com")))
		frappe.db.set_single_value(self.C.SETTINGS, "cheques_enabled", 0)
		self.assertFalse(Q.can_use("Administrator"))
