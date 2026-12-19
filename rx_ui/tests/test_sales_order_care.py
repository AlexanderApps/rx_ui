"""Sales order (rx_ui.forms.sales_order), new supplier (rx_ui.api.suppliers), Rx Care's
medication and referrals (rx_ui.api.care_more).
bench --site <test-site> run-tests --module rx_ui.tests.test_sales_order_care
"""

import unittest
from unittest.mock import patch

import frappe

from rx_ui.api import care_more as M
from rx_ui.api import suppliers as S
from rx_ui.forms import REGISTRY
from rx_ui.forms import sales_order as SO


class TestSalesOrder(unittest.TestCase):
	def test_registered_and_priced(self):
		d = REGISTRY["sales_order"]
		self.assertTrue(d.lines.priced)
		pl = next(f for f in d.fields() if f.fieldname == "selling_price_list")
		self.assertTrue(pl.reprices)

	def test_rates_from_the_list_in_the_stock_unit(self):
		def get_all(doctype, *a, **k):
			if doctype == "Item":
				return [("A", "Nos"), ("B", "Box")]
			return [frappe._dict(item_code="A", uom="Nos", price_list_rate=2.5), frappe._dict(item_code="B", uom="Nos", price_list_rate=9)]

		with patch.object(SO.frappe, "get_all", side_effect=get_all):
			self.assertEqual(SO.DEF.item_rates(["A", "B"], {"selling_price_list": "Wholesale"}), {"A": 2.5})

	def test_no_items_no_rates(self):
		self.assertEqual(SO.DEF.item_rates([], {"selling_price_list": "X"}), {})


class TestSupplier(unittest.TestCase):
	def test_rights_and_name(self):
		with patch.object(S, "can_create", return_value=False), self.assertRaises(frappe.PermissionError):
			S.create_supplier({"supplier_name": "X"})
		with patch.object(S, "can_create", return_value=True), self.assertRaises(frappe.ValidationError):
			S.create_supplier({"supplier_name": " "})


class TestCare(unittest.TestCase):
	def test_rights(self):
		with patch.object(M, "can_medication", return_value=False), self.assertRaises(frappe.PermissionError):
			M.medication_list()
		with patch.object(M, "can_refer", return_value=False), self.assertRaises(frappe.PermissionError):
			M.referral_list()

	def test_status_checked(self):
		with patch.object(M, "can_medication", return_value=True), self.assertRaises(frappe.ValidationError):
			M.set_medication_status("CM-1", "Gone")

	def test_record_url(self):
		u = M.record_url("Ama Mensah")
		self.assertIn("patient=Ama%20Mensah", u)
		self.assertIn("medications=1", u)
