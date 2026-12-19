"""Stock advice (rx_ui.api.advice): only the person's branches, Rx Stock's deciders.
bench --site <test-site> run-tests --module rx_ui.tests.test_advice
"""

import unittest
from unittest.mock import patch

import frappe

from rx_ui.api import advice as A


class TestMine(unittest.TestCase):
	def test_to_or_from_my_warehouses(self):
		whs = {"Adenta Retail"}
		self.assertTrue(A._mine(frappe._dict(warehouse="Adenta Retail", source_warehouse="Kumasi Retail"), whs))
		self.assertTrue(A._mine(frappe._dict(warehouse="Kumasi Retail", source_warehouse="Adenta Retail"), whs))
		self.assertFalse(A._mine(frappe._dict(warehouse="Kumasi Retail", source_warehouse="Osu Retail"), whs))


class TestDecide(unittest.TestCase):
	def test_not_mine_refused(self):
		row = frappe._dict(name="a", item_name="X", advice_type="Transfer", warehouse="Kumasi Retail", source_warehouse="Osu Retail", branch="Kumasi")
		with patch.object(A, "_whs", return_value={"Adenta Retail"}), patch.object(A.scope, "my_branches", return_value=["Adenta"]), patch.object(A, "may_decide", return_value=True), patch.object(A.frappe, "get_all", return_value=[row]):
			with self.assertRaises(frappe.PermissionError):
				A._check(["a"])

	def test_kind_refused(self):
		row = frappe._dict(name="a", item_name="X", advice_type="Expiry", warehouse="Adenta Retail", source_warehouse=None, branch="Adenta")
		with patch.object(A, "_whs", return_value={"Adenta Retail"}), patch.object(A.scope, "my_branches", return_value=["Adenta"]), patch.object(A, "may_decide", return_value=False), patch.object(A.frappe, "get_all", return_value=[row]):
			with self.assertRaises(frappe.PermissionError):
				A._check(["a"])

	def test_nothing_picked(self):
		with self.assertRaises(frappe.ValidationError):
			A._check([])
