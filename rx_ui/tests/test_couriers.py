"""Couriers and zones (rx_ui.api.couriers), on rx_delivery.
bench --site <test-site> run-tests --module rx_ui.tests.test_couriers
"""

import json
import unittest
from unittest.mock import patch

import frappe

from rx_ui.api import couriers as C


class TestCouriers(unittest.TestCase):
	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_add_courier_gets_driver_and_vehicle(self):
		r = C.save_courier(json.dumps({"courier_name": "_RxUI Rider", "kind": "External rider", "phone": "0244000999", "plate": "gr 9-26"}))
		d = frappe.get_doc("Rx Courier", r["name"])
		self.assertEqual(d.records, "Driver page")
		self.assertTrue(d.driver)
		self.assertEqual(d.vehicle, "GR 9-26")

	def test_twice_refused(self):
		C.save_courier(json.dumps({"courier_name": "_RxUI Twice", "kind": "External rider"}))
		with self.assertRaises(frappe.ValidationError):
			C.save_courier(json.dumps({"courier_name": "_RxUI Twice", "kind": "External rider"}))

	def test_paid_per_run_needs_a_supplier(self):
		r = C.save_courier(json.dumps({"courier_name": "_RxUI Paid", "kind": "External rider"}))
		with self.assertRaises(frappe.ValidationError):
			C.save_courier(json.dumps({"pay_basis": "Per delivery", "pay_rate": 5}), r["name"])

	def test_zone_areas_tidied(self):
		z = C.save_zone(json.dumps({"zone_name": "_RxUI Zone", "fee": 12, "areas": " Madina \n\n Adenta "}))
		self.assertEqual(frappe.db.get_value("Rx Delivery Zone", z["name"], "areas"), "Madina\nAdenta")
		with self.assertRaises(frappe.ValidationError):
			C.save_zone(json.dumps({"fee": -1}), z["name"])

	def test_settings_round_trip(self):
		s = C.save_settings(json.dumps({"city": "_Kumasi", "run_link_hours": 0}))
		self.assertEqual((s["values"]["city"], s["values"]["run_link_hours"]), ("_Kumasi", 1))

	def test_cashiers_kept_out(self):
		with patch.object(C.frappe, "get_roles", return_value=["Sales User"]):
			self.assertFalse(C.can_use("someone@example.com"))
