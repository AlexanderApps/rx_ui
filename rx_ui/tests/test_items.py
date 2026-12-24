"""Items (rx_ui.api.items): who may price, which lists, which shelves.
bench --site <test-site> run-tests --module rx_ui.tests.test_items
"""

import unittest
from unittest.mock import patch

import frappe

from rx_ui.api import items as I


class TestWhoPrices(unittest.TestCase):
	def test_price_roles_or_desk_access(self):
		with patch.object(I.frappe, "get_roles", return_value=["Rx Price Manager"]), patch.object(I.frappe, "has_permission", return_value=False):
			self.assertTrue(I.can_price("x@y.z"))
		with patch.object(I.frappe, "get_roles", return_value=["Pharmacist"]), patch.object(I.frappe, "has_permission", return_value=True):
			self.assertTrue(I.can_price("x@y.z"))
		with patch.object(I.frappe, "get_roles", return_value=["Pharmacist"]), patch.object(I.frappe, "has_permission", return_value=False):
			self.assertFalse(I.can_price("x@y.z"))


class TestSetPrice(unittest.TestCase):
	def test_only_the_tills_lists(self):
		with patch.object(I, "can_price", return_value=True), patch("rx_ui.api.stock._price_lists", return_value=["Adenta Selling"]):
			with self.assertRaises(frappe.PermissionError):
				I.set_price("X", "Wholesale", "Nos", 5)

	def test_above_zero(self):
		with patch.object(I, "can_price", return_value=True), patch("rx_ui.api.stock._price_lists", return_value=["Adenta Selling"]):
			with self.assertRaises(frappe.ValidationError):
				I.set_price("X", "Adenta Selling", "Nos", 0)

	def test_refused_without_the_right(self):
		with patch.object(I, "can_price", return_value=False), self.assertRaises(frappe.PermissionError):
			I.set_price("X", "Adenta Selling", "Nos", 5)


class TestShelf(unittest.TestCase):
	def test_only_my_warehouses(self):
		with patch.object(I, "can_shelf", return_value=True), patch.object(I.scope, "my_warehouses", return_value=[{"name": "Adenta Retail", "label": "Adenta"}]):
			with self.assertRaises(frappe.PermissionError):
				I.shelf_context("X", "Kumasi Retail")


class TestCreate(unittest.TestCase):
	def test_needs_name_and_group(self):
		with patch.object(I, "can_create", return_value=True):
			with self.assertRaises(frappe.ValidationError):
				I.create({"item_name": " ", "item_group": "Medication"})
			with self.assertRaises(frappe.ValidationError):
				I.create({"item_name": "X"})

	def test_refused_without_the_right(self):
		with patch.object(I, "can_create", return_value=False), self.assertRaises(frappe.PermissionError):
			I.create({"item_name": "X", "item_group": "Medication"})


class TestStockItemSearch(unittest.TestCase):
	"""The items a stock count can list: stock items only, without serial numbers."""

	def test_stock_items_only(self):
		from rx_ui.api import items

		frappe.set_user("Administrator")
		rows = items.search("stock_item", "")
		self.assertTrue(rows)
		for r in rows:
			it = frappe.db.get_value("Item", r["value"], ["is_stock_item", "has_serial_no", "disabled"], as_dict=True)
			self.assertEqual((it.is_stock_item, it.has_serial_no, it.disabled), (1, 0, 0))
