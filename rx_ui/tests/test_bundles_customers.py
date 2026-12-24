"""Product bundles (rx_ui.api.bundles) and new customers (rx_ui.api.customers).
bench --site <test-site> run-tests --module rx_ui.tests.test_bundles_customers
"""

import json
import unittest
from unittest.mock import patch

import frappe

from rx_ui.api import bundles as B
from rx_ui.api import customers as C


class TestBundleRows(unittest.TestCase):
	def setUp(self):
		self.p = [patch.object(B.frappe.db, "exists", return_value=False), patch.object(B.frappe, "get_cached_value", return_value="Nos")]
		for p in self.p:
			p.start()

	def tearDown(self):
		for p in self.p:
			p.stop()

	def test_rows_kept(self):
		got = B._rows(json.dumps([{"item_code": "A", "qty": 2}, {"item_code": "B", "qty": 1}]))
		self.assertEqual([(r["item_code"], r["qty"], r["uom"]) for r in got], [("A", 2, "Nos"), ("B", 1, "Nos")])

	def test_refused(self):
		for bad in ([], [{"item_code": "A", "qty": 1}], [{"item_code": "A", "qty": 0}, {"item_code": "B", "qty": 1}], [{"item_code": "A", "qty": 1}, {"item_code": "A", "qty": 2}]):
			with self.assertRaises(frappe.ValidationError, msg=bad):
				B._rows(bad)

	def test_one_item_several_times_is_a_bundle(self):
		self.assertEqual(len(B._rows([{"item_code": "A", "qty": 3}])), 1)

	def test_rights(self):
		with patch.object(B, "can_use", return_value=False), self.assertRaises(frappe.PermissionError):
			B.listing()


class TestNewCustomer(unittest.TestCase):
	def test_rights(self):
		with patch.object(C, "can_create", return_value=False), self.assertRaises(frappe.PermissionError):
			C.create_customer({"customer_name": "X"})

	def test_name_needed(self):
		with patch.object(C, "can_create", return_value=True), self.assertRaises(frappe.ValidationError):
			C.create_customer({"customer_name": "  "})

	def test_same_phone_asks_first(self):
		with patch.object(C, "can_create", return_value=True), patch.object(C, "by_phone", return_value=["Ama"]) as bp, patch.object(
			C.frappe, "get_all", return_value=[frappe._dict(name="Ama", customer_name="Ama Mensah")]
		):
			r = C.create_customer({"customer_name": "Ama M", "mobile_no": "+233 24 555 1234"})
			self.assertEqual(r["same_phone"][0]["name"], "Ama")
			bp.assert_called_with("245551234", 3)


class TestNewCustomerAddress(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.db.rollback()

	def test_address_becomes_the_primary(self):
		r = C.create_customer({"customer_name": "QA Address Customer", "address_line1": "12 Ring Road, near the post office", "city": "Accra"})
		c = frappe.get_doc("Customer", r["name"])
		self.assertTrue(c.customer_primary_address)
		a = frappe.get_doc("Address", c.customer_primary_address)
		self.assertEqual((a.address_line1, a.city, a.is_primary_address), ("12 Ring Road, near the post office", "Accra", 1))
		self.assertTrue(a.country)
		self.assertIn(r["name"], [l.link_name for l in a.links])

	def test_address_needs_both_parts(self):
		with self.assertRaises(frappe.ValidationError):
			C.create_customer({"customer_name": "QA Half Address", "address_line1": "12 Ring Road"})
		with self.assertRaises(frappe.ValidationError):
			C.create_customer({"customer_name": "QA Half Address", "city": "Accra"})

	def test_no_address_none_made(self):
		r = C.create_customer({"customer_name": "QA No Address"})
		self.assertFalse(frappe.db.get_value("Customer", r["name"], "customer_primary_address"))
