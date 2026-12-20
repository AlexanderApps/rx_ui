"""Courier cash-up (rx_ui.api.cashup): who may, which couriers, a list that changed.
bench --site <test-site> run-tests --module rx_ui.tests.test_cashup
"""

import unittest
from unittest.mock import patch

import frappe

from rx_ui.api import cashup as C


class TestCashup(unittest.TestCase):
	def test_refused_without_the_right(self):
		with patch.object(C, "can_use", return_value=False), self.assertRaises(frappe.PermissionError):
			C.context("Rider")

	def test_only_couriers_of_my_branches(self):
		with patch.object(C, "can_use", return_value=True), patch(
			"rx_ui.api.deliveries._whs", return_value=["Adenta Retail"]
		):
			with patch.object(C.frappe.db, "exists", side_effect=lambda dt, f=None: dt == "Rx Courier"), patch.object(
				C.frappe.db, "sql", return_value=[]
			):
				with self.assertRaises(frappe.PermissionError):
					C.context("Rider")

	def test_changed_list_refused(self):
		doc = frappe._dict(lines=[1, 2, 3])
		with patch.object(C, "_check"), patch.object(C, "_filled", return_value=doc):
			with self.assertRaises(frappe.ValidationError):
				C.submit("Rider", 10, 0, expected_lines=2)
			with self.assertRaises(frappe.ValidationError):
				C.submit("Rider", -1, 0, expected_lines=3)
