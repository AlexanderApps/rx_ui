"""Transfers (rx_ui.api.transfers): the checks on what the screen sends. The flow itself
(transit, receiving, write-off) is rx_setup's and tested there.
bench --site <test-site> run-tests --module rx_ui.tests.test_transfers
"""

import unittest
from unittest.mock import patch

import frappe

from rx_ui.api import transfers as T


class TestLines(unittest.TestCase):
	def test_lines_without_qty_dropped(self):
		got = T._lines('[{"mr_item": "a", "qty": 0}, {"mr_item": "b", "qty": 2}]')
		self.assertEqual([l.mr_item for l in got], ["b"])

	def test_nothing_to_send(self):
		with self.assertRaises(frappe.ValidationError):
			T._lines([{"mr_item": "a", "qty": 0}])

	def test_batch_needed_for_batch_items(self):
		row = frappe._dict()
		with self.assertRaises(frappe.ValidationError):
			T._set_batch(row, None, True, "Caps")
		T._set_batch(row, "B1", True, "Caps")
		self.assertEqual((row.batch_no, row.use_serial_batch_fields), ("B1", 1))
		plain = frappe._dict()
		T._set_batch(plain, None, False, "Gauze")
		self.assertNotIn("batch_no", plain)


class TestAccess(unittest.TestCase):
	def test_needs_rx_setup(self):
		with patch.object(T.frappe, "get_installed_apps", return_value=["frappe", "erpnext", "rx_ui"]):
			self.assertFalse(T.can_use())

	def test_mine(self):
		self.assertTrue(T._mine("Adenta", None))
		self.assertTrue(T._mine("Adenta", ["Adenta"]))
		self.assertFalse(T._mine("Kumasi", ["Adenta"]))
