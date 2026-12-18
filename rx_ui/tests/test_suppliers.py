"""Suppliers (rx_ui.api.suppliers): who may look, and the price change on the card.
bench --site <test-site> run-tests --module rx_ui.tests.test_suppliers
"""

import unittest
from unittest.mock import patch

import frappe

from rx_ui.api import suppliers as S


class TestAccess(unittest.TestCase):
	def test_needs_supplier_and_buying_read(self):
		with patch.object(S.frappe, "has_permission", side_effect=lambda dt, *a, **k: dt == "Supplier"):
			self.assertFalse(S.can_use("x@y.z"))
		with patch.object(S.frappe, "has_permission", side_effect=lambda dt, *a, **k: dt in ("Supplier", "Purchase Invoice")):
			self.assertTrue(S.can_use("x@y.z"))

	def test_refused(self):
		with patch.object(S, "can_use", return_value=False):
			with self.assertRaises(frappe.PermissionError):
				S.search("a")
			with self.assertRaises(frappe.PermissionError):
				S.card("QA")


class TestPrices(unittest.TestCase):
	def prices(self, rates):
		top = [frappe._dict(item_code="A", item_name="A", uom="Nos", amount=100, qty=10)]
		hist = [frappe._dict(d="2026-12-0%d" % (9 - i), rate=r) for i, r in enumerate(rates)]  # newest first
		calls = iter([top, hist])
		with patch.object(S, "nowdate", return_value="2026-12-18"), patch.object(S.frappe, "has_permission", return_value=True), patch.object(S.frappe.db, "sql", side_effect=lambda *a, **k: next(calls)):
			return S._prices("SUP")[0]

	def test_change_from_the_last_different_price(self):
		p = self.prices([12, 12, 10, 9])
		self.assertEqual((p["last"], p["before"], p["change"]), (12, 10, 20.0))

	def test_unchanged(self):
		p = self.prices([5, 5, 5])
		self.assertIsNone(p["change"])
		self.assertEqual(p["history"], [5, 5, 5])
