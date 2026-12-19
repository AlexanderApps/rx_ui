"""Item names (rx_ui.api.item_names), on rx_stock's Rx Supplier Item Alias.
bench --site <test-site> run-tests --module rx_ui.tests.test_item_names
"""

import json
import unittest

import frappe

from rx_ui.api import item_names as A


def _first(dt):
	return frappe.get_all(dt, {"disabled": 0}, pluck="name", limit=1)[0]


class TestItemNames(unittest.TestCase):
	def setUp(self):
		self.sup, self.item = _first("Supplier"), frappe.get_all("Item", {"disabled": 0, "has_variants": 0}, pluck="name", limit=2)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_add_normalizes_like_the_import(self):
		r = A.save(json.dumps({"kind": "supplier", "party": self.sup, "text": "_ZZ PARA-500MG (1x100)!", "item_code": self.item[0]}))
		from rx_stock.invoice_import.pipeline import norm

		self.assertEqual(r["text"], norm("_ZZ PARA-500MG (1x100)!"))
		self.assertIn(r["text"], [x["text"] for x in A.overview("supplier", party=self.sup)["rows"]])

	def test_same_words_twice_refused(self):
		A.save(json.dumps({"kind": "supplier", "party": self.sup, "text": "_zz twice", "item_code": self.item[0]}))
		with self.assertRaises(frappe.ValidationError):
			A.save(json.dumps({"kind": "supplier", "party": self.sup, "text": "_ZZ  TWICE", "item_code": self.item[0]}))

	def test_change_and_remove(self):
		r = A.save(json.dumps({"kind": "supplier", "party": self.sup, "text": "_zz change", "item_code": self.item[0]}))
		A.save(json.dumps({"item_code": self.item[-1]}), r["name"])
		self.assertEqual(frappe.db.get_value("Rx Supplier Item Alias", r["name"], "item_code"), self.item[-1])
		A.remove(r["name"])
		self.assertFalse(frappe.db.exists("Rx Supplier Item Alias", r["name"]))

	def test_needs_an_item(self):
		with self.assertRaises(frappe.ValidationError):
			A.save(json.dumps({"kind": "supplier", "party": self.sup, "text": "x", "item_code": "_nope"}))
