"""Generics and ATC codes (rx_ui.api.generics), on rx_setup's Rx Generic and WHO ATC list.
bench --site <test-site> run-tests --module rx_ui.tests.test_generics
"""

import json
import unittest
from unittest.mock import patch

import frappe

from rx_ui.api import generics as G


def _loaded():
	return bool(frappe.db.count("Rx ATC Code"))


class TestGenerics(unittest.TestCase):
	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_add_tidies_name_and_strength(self):
		r = G.save(json.dumps({"active_ingredient": "_Rxuitestamine", "strength": "10 mg", "dosage_form": "Tablet"}))
		self.assertEqual(r["name"], "_Rxuitestamine 10mg")
		self.assertEqual(frappe.db.get_value("Rx Generic", r["name"], "strength"), "10mg")

	def test_same_generic_twice_refused(self):
		G.save(json.dumps({"active_ingredient": "_Rxuitestamine", "strength": "10mg"}))
		with self.assertRaises(frappe.ValidationError):
			G.save(json.dumps({"active_ingredient": "_rxuitestamine", "strength": "10 mg"}))

	def test_unknown_code_warns(self):
		if not _loaded():
			self.skipTest("WHO list not loaded")
		r = G.save(json.dumps({"active_ingredient": "_Rxuiother", "strength": "1mg", "atc_code": "Z99ZZ99"}))
		self.assertTrue(r["warnings"])

	def test_suggest_and_fill(self):
		if not _loaded():
			self.skipTest("WHO list not loaded")
		s = G.suggest("Metformin", "Tablet", "500mg")
		self.assertEqual(s["codes"], ["A10BA02"])
		r = G.save(json.dumps({"active_ingredient": "Metformin", "strength": "_850mg"}))
		self.assertGreaterEqual(G.to_fill()["total"], 1)
		G.set_codes(json.dumps({r["name"]: "A10BA02"}))
		self.assertEqual(frappe.db.get_value("Rx Generic", r["name"], "atc_code"), "A10BA02")

	def test_lookup(self):
		if not _loaded():
			self.skipTest("WHO list not loaded")
		self.assertTrue(G.lookup(group="C")["subgroups"])
		self.assertTrue(all(r["code"].startswith("C08") for r in G.lookup(group="C08")["rows"]))
		self.assertEqual(G.code("C08CA01")["code"]["substance"], "amlodipine")

	def test_editing_needs_write(self):
		with patch.object(G, "can_edit", return_value=False):
			with self.assertRaises(frappe.PermissionError):
				G.save(json.dumps({"active_ingredient": "X"}))
