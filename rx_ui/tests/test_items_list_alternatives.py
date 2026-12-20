"""The item list, alternatives on the item card (rx_ui.api.stock), the update check (boot).
bench --site <test-site> run-tests --module rx_ui.tests.test_items_list_alternatives
"""

import os
import unittest
from unittest.mock import patch

import frappe

from rx_ui.api import boot as B
from rx_ui.api import stock as S


class TestItemsList(unittest.TestCase):
	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_pages_and_filters(self):
		o = S.items_list()
		self.assertLessEqual(len(o["rows"]), 50)
		self.assertIsNotNone(o["groups"])
		self.assertIsNone(S.items_list(start=1)["groups"])
		for r in S.items_list(show="disabled")["rows"]:
			self.assertEqual(r["disabled"], 1)

	def test_search(self):
		code = frappe.get_all("Item", {"disabled": 0, "has_variants": 0}, pluck="name", limit=1)[0]
		self.assertIn(code, [r["item_code"] for r in S.items_list(txt=code)["rows"]])


class TestAlternatives(unittest.TestCase):
	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_same_generic_found(self):
		if "rx_setup" not in frappe.get_installed_apps():
			self.skipTest("no rx_setup")
		from rx_setup.item_generic import ensure_generic

		codes = frappe.get_all("Item", {"disabled": 0, "has_variants": 0, "is_sales_item": 1}, pluck="name", limit=2)
		if len(codes) < 2:
			self.skipTest("two items needed")
		g = ensure_generic("_Rxuialt 7mg")
		for c in codes:
			frappe.db.set_value("Item", c, {"rx_generic_name": g, "rx_dosage_form": "Tablet"})
		r = S.alternatives(codes[0])
		self.assertIn(codes[1], [x["item_code"] for x in r["rows"]])
		self.assertTrue(r["disclaimer"])

	def test_other_warehouse_refused(self):
		code = frappe.get_all("Item", {"disabled": 0}, pluck="name", limit=1)[0]
		with self.assertRaises(frappe.PermissionError):
			S.alternatives(code, warehouse="_Nowhere")


class TestVersion(unittest.TestCase):
	def test_changes_with_the_build(self):
		before = B.build_id()
		self.assertEqual(B.version()["build"], before)
		with patch.object(os, "stat", side_effect=OSError):
			self.assertNotEqual(B.build_id(), before)
