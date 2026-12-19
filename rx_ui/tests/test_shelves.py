"""Shelves and areas (rx_ui.api.shelves), on rx_setup's shelf locations and logistic areas.
bench --site <test-site> run-tests --module rx_ui.tests.test_shelves
"""

import json
import unittest
from unittest.mock import patch

import frappe

from rx_ui.api import shelves as S


class TestShelves(unittest.TestCase):
	def setUp(self):
		self.wh = S.warehouses()[0]["value"]

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_codes(self):
		self.assertEqual(S._codes("A-B", 2, 0, 2), ["A-01", "A-02", "B-01", "B-02"])
		self.assertEqual(S._codes("1,3", 1, 2, 2), ["1-01-1", "1-01-2", "3-01-1", "3-01-2"])

	def test_block_preview_then_make(self):
		p = S.make_block(self.wh, "_Q", 3, 0, preview=1)
		self.assertEqual((p["new"], p["kept"]), (3, 0))
		self.assertEqual(S.make_block(self.wh, "_Q", 3, 0, zone="Back", preview=0)["made"], 3)
		self.assertEqual(S.make_block(self.wh, "_Q", 3, 0, preview=1)["new"], 0)
		rows = S.locations(self.wh, txt="_Q-")["rows"]
		self.assertEqual([r.code for r in rows], ["_Q-01", "_Q-02", "_Q-03"])
		self.assertEqual({r.zone for r in rows}, {"Back"})

	def test_too_many(self):
		with self.assertRaises(frappe.ValidationError):
			S.make_block(self.wh, "A-Z", 99, 9)

	def test_add_change_and_same_code_refused(self):
		r = S.save_location(json.dumps({"warehouse": self.wh, "code": "_rxui fridge"}))
		self.assertEqual(r["code"], "_RXUI FRIDGE")
		S.save_location(json.dumps({"zone": "Fridge", "active": 0}), r["name"])
		self.assertEqual(frappe.db.get_value("Rx Shelf Location", r["name"], ["zone", "active"]), ("Fridge", 0))
		with self.assertRaises(frappe.ValidationError):
			S.save_location(json.dumps({"warehouse": self.wh, "code": "_RXUI FRIDGE"}))

	def test_other_warehouse_refused(self):
		with patch.object(S, "warehouses", return_value=[{"value": "Elsewhere", "label": "Elsewhere", "areas": 0}]):
			with self.assertRaises(frappe.PermissionError):
				S.locations(self.wh)

	def test_areas_need_their_roles(self):
		with patch.object(S, "can_areas", return_value=False):
			with self.assertRaises(frappe.PermissionError):
				S.turn_on_areas(self.wh, json.dumps([{"area_name": "X"}]), 1)

	def test_turn_on_preview(self):
		r = S.turn_on_areas(self.wh, json.dumps([{"area_name": "_Cold", "area_type": "Cold room", "slots": 4}]), 1)
		self.assertTrue(any("_Cold" in s for s in r["steps"]))
