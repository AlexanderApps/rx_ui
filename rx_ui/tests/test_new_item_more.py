"""New item: other units, generic suggestions, alternatives (rx_ui.api.items).
bench --site <test-site> run-tests --module rx_ui.tests.test_new_item_more
"""

import json
import unittest

import frappe

from rx_ui.api import items as I


def _group():
	return frappe.get_all("Item Group", {"is_group": 0}, pluck="name", limit=1)[0]


def _uom(*names):
	for n in names:
		if not frappe.db.exists("UOM", n):
			frappe.get_doc({"doctype": "UOM", "uom_name": n}).insert(ignore_permissions=True)


class TestNewItemMore(unittest.TestCase):
	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_units_and_alternatives_saved(self):
		_uom("Box", "Strip", "Tablet")
		other = frappe.get_all("Item", {"disabled": 0, "has_variants": 0}, pluck="name", limit=1)[0]
		r = I.create(json.dumps({"item_name": "_RxUI More 10mg tab", "item_group": _group(), "item_code": "_RXUI-MORE", "stock_uom": "Tablet", "uoms": [{"uom": "Box", "factor": 100}, {"uom": "Strip", "factor": 10}], "alternatives": [other, other]}))
		d = frappe.get_doc("Item", r["item_code"])
		self.assertEqual({(u.uom, u.conversion_factor) for u in d.uoms}, {("Box", 100), ("Strip", 10), ("Tablet", 1)})
		if d.meta.has_field("rx_alternatives"):
			self.assertEqual([a.item for a in d.rx_alternatives], [other])

	def test_bad_units_refused(self):
		_uom("Box", "Tablet")
		for uoms in ([{"uom": "Tablet", "factor": 2}], [{"uom": "Box", "factor": 0}], [{"uom": "Box", "factor": 2}, {"uom": "Box", "factor": 3}], [{"uom": "_Nope", "factor": 2}]):
			with self.assertRaises(frappe.ValidationError):
				I.create(json.dumps({"item_name": "_RxUI Bad", "item_group": _group(), "item_code": "_RXUI-BAD", "stock_uom": "Tablet", "uoms": uoms}))

	def test_generic_suggested_and_picked(self):
		if "rx_care" not in frappe.get_installed_apps() or not frappe.db.count("Rx ATC Code"):
			self.skipTest("rx_care / WHO list not here")
		s = I.generic_suggestions("Zzz Gliclazide 80mg tab")
		self.assertEqual(s[0]["generic"], "Gliclazide 80mg")
		g = I.pick_generic("Gliclazide 80mg", "Zzz Gliclazide 80mg tab")
		self.assertEqual((g["dosage_form"], g["atc_code"]), ("Tablet", "A10BB09"))

	def test_alternatives_by_generic(self):
		if not frappe.get_meta("Item").has_field("rx_generic_name"):
			self.skipTest("no generic field")
		from rx_setup.item_generic import ensure_generic

		g = ensure_generic("_Rxuizz 5mg")
		code = frappe.get_all("Item", {"disabled": 0, "has_variants": 0, "is_sales_item": 1}, pluck="name", limit=1)[0]
		frappe.db.set_value("Item", code, "rx_generic_name", g)
		self.assertIn(code, [a["value"] for a in I.alternative_suggestions(g)])
