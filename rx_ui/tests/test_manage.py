"""Manage: tills and shifts (rx_ui.api.shifts), offline sales (rx_ui.api.offline).
bench --site <test-site> run-tests --module rx_ui.tests.test_manage
"""

import json
import unittest
from unittest.mock import patch

import frappe

from rx_ui.api import offline as O
from rx_ui.api import shifts as S


class TestShifts(unittest.TestCase):
	def test_managers_only(self):
		with patch.object(S.frappe, "get_installed_apps", return_value=["frappe", "pos_next"]), patch.object(S.frappe.db, "exists", return_value=True), patch.object(S.frappe, "has_permission", return_value=True):
			with patch.object(S.frappe, "get_roles", return_value=["POSNext Cashier"]):
				self.assertFalse(S.can_use("c@x.y"))
			with patch.object(S.frappe, "get_roles", return_value=["Sales Manager"]):
				self.assertTrue(S.can_use("m@x.y"))

	def test_refused_without_the_right(self):
		with patch.object(S, "can_use", return_value=False), self.assertRaises(frappe.PermissionError):
			S.overview()
		with patch.object(S, "can_close", return_value=False), self.assertRaises(frappe.PermissionError):
			S.close("X", "{}")

	def test_every_way_of_payment_counted(self):
		draft = {"payment_reconciliation": [frappe._dict(mode_of_payment="Cash", expected_amount=100), frappe._dict(mode_of_payment="Mobile Money", expected_amount=50)]}
		with patch.object(S, "can_close", return_value=True), patch.object(S, "_opening", return_value=frappe._dict()), patch.object(S, "_draft", return_value=draft):
			with self.assertRaises(frappe.ValidationError):
				S.close("X", json.dumps({"Cash": 100}))
			with self.assertRaises(frappe.ValidationError):
				S.close("X", json.dumps({"Cash": -1, "Mobile Money": 50}))


class TestOffline(unittest.TestCase):
	def test_cart_read(self):
		c = O._cart(json.dumps({"items": [{"item_code": "A", "qty": 2, "rate": 5, "batch_no": "B1"}], "payments": [{"mode_of_payment": "Cash", "amount": 10}]}))
		self.assertEqual(c["items"][0]["item_name"], "A")
		self.assertEqual(c["payments"], [{"mode": "Cash", "amount": 10}])
		self.assertEqual(O._cart("not json"), {})

	def test_refused_without_the_right(self):
		with patch.object(O, "can_use", return_value=False), self.assertRaises(frappe.PermissionError):
			O.listing()
