"""Stock screens (rx_ui.api.stock): lookup and write-off checks.
bench --site <test-site> run-tests --module rx_ui.tests.test_stock
"""

import unittest
from unittest.mock import patch

import frappe

from rx_ui.api import stock as S


class TestFind(unittest.TestCase):
	def test_nothing_typed(self):
		self.assertEqual(S.find_items("  "), [])


class TestWriteOff(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def test_reason(self):
		with patch.object(S, "can_write_off", return_value=True):
			with self.assertRaises(frappe.ValidationError):
				S.write_off("W", "Lost", [])

	def test_not_my_warehouse(self):
		with patch.object(S, "can_write_off", return_value=True), patch.object(S, "_sellable", return_value=[{"name": "Mine"}]):
			with self.assertRaises(frappe.PermissionError):
				S.write_off("Theirs", "Expired", [{"item_code": "X", "qty": 1}])

	def test_needs_rx_stock(self):
		with patch.object(S.frappe, "get_installed_apps", return_value=["frappe", "erpnext", "rx_ui"]):
			self.assertFalse(S.can_write_off())
			self.assertFalse(S.can_count())
