"""Payment methods (rx_ui.api.payment_methods), on rx_setup's Rx Payment Method.
bench --site <test-site> run-tests --module rx_ui.tests.test_payment_methods
"""

import json
import unittest
from unittest.mock import patch

import frappe

from rx_ui.api import payment_methods as P


class TestPayments(unittest.TestCase):
	def setUp(self):
		self.apply = patch("rx_setup.ui_api.api.apply", return_value={"queued": True}).start()

	def tearDown(self):
		patch.stopall()
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_overview_lists_modes(self):
		for r in P.overview()["rows"]:
			self.assertIn("modes", r)

	def test_add_goes_last_and_applies(self):
		r = P.add(json.dumps({"method_name": "_RxUI Pay", "type": "Phone"}))
		self.apply.assert_called_once_with()
		self.assertEqual(P.overview()["rows"][-1]["name"], r["name"])

	def test_bad_name_and_type_refused(self):
		with self.assertRaises(frappe.ValidationError):
			P.add(json.dumps({"method_name": "Bad/Name", "type": "Cash"}))
		with self.assertRaises(frappe.ValidationError):
			P.add(json.dumps({"method_name": "_RxUI X", "type": "Gold"}))

	def test_reorder(self):
		names = [r["name"] for r in P.overview()["rows"]][::-1]
		P.reorder(json.dumps(names))
		self.assertEqual([r["name"] for r in P.overview()["rows"]], names)
		with self.assertRaises(frappe.ValidationError):
			P.reorder(json.dumps(names[:1]))

	def test_no_apply_without_a_manager(self):
		with patch.object(P, "_can_apply", return_value=False):
			self.assertFalse(P.add(json.dumps({"method_name": "_RxUI Y", "type": "Bank"}))["applying"])
		self.apply.assert_not_called()

	def test_bank_accounts(self):
		if not frappe.db.exists("DocType", P.BANK):
			self.skipTest("rx_setup without bank accounts")
		first = not frappe.db.count(P.BANK)
		r = P.add_bank(json.dumps({"account_name": "_RxUI GCB Current", "bank": "_RxUI GCB", "account_no": " 001 234 "}))
		self.apply.assert_called_once_with()
		k = next(b for b in P.overview()["banks"] if b["name"] == r["name"])
		self.assertEqual((k["bank"], k["account_no"], k["default"], k["made"]), ("_RxUI GCB", "001 234", 1 if first else 0, False))
		# one default at a time
		P.add_bank(json.dumps({"account_name": "_RxUI Eco", "bank": "_RxUI Eco", "is_default": 1}))
		banks = {b["name"]: b for b in P.overview()["banks"]}
		self.assertEqual((banks["_RxUI Eco"]["default"], banks["_RxUI GCB Current"]["default"]), (1, 0))
		with self.assertRaises(frappe.ValidationError):  # same name
			P.add_bank(json.dumps({"account_name": "_RxUI Eco", "bank": "X"}))
		with self.assertRaises(frappe.ValidationError):  # a payment method's name
			P.add_bank(json.dumps({"account_name": P.overview()["rows"][0]["name"], "bank": "X"}))
		with self.assertRaises(frappe.ValidationError):
			P.add_bank(json.dumps({"account_name": "_RxUI Z"}))
