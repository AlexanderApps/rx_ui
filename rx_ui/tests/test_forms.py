"""The simple-form engine (rx_ui.forms): field rules, Quick View extras, registry.
bench --site <test-site> run-tests --module rx_ui.tests.test_forms
"""

import unittest
from unittest.mock import patch

import frappe

from rx_ui.forms import REGISTRY, get
from rx_ui.forms import base as B


class TestFieldRules(unittest.TestCase):
	def test_shown(self):
		f = B.Field("x", "X", show_if={"field": "t", "in": ["A"]})
		self.assertTrue(B._shown(f, {"t": "A"}))
		self.assertFalse(B._shown(f, {"t": "B"}))
		g = B.Field("y", "Y", show_if={"field": "r", "set": False})
		self.assertTrue(B._shown(g, {"r": None}))
		self.assertFalse(B._shown(g, {"r": "PR-1"}))

	def test_coerce(self):
		self.assertEqual(B._coerce(B.Field("a", "A", "check"), "1"), 1)
		self.assertEqual(B._coerce(B.Field("a", "A", "currency"), ""), 0)
		self.assertIsNone(B._coerce(B.Field("a", "A", "date"), ""))
		self.assertEqual(B._coerce(B.Field("a", "A", "float"), "2.5"), 2.5)

	def test_required_and_lines_checked(self):
		d = get("material_request")
		with self.assertRaises(frappe.ValidationError):
			d.check({"material_request_type": "Purchase"}, [])  # no warehouse, no items

	def test_hidden_required_field_not_asked(self):
		d = get("material_request")
		vals = {"material_request_type": "Purchase", "set_warehouse": "W", "schedule_date": "2099-01-01"}
		d.check(vals, [frappe._dict(item_code="I", qty=1)])  # 'From' is hidden for a purchase


class TestExtras(unittest.TestCase):
	def test_behaviour_fields_never_offered(self):
		d = get("supplier_invoice")
		with patch.object(B, "quick_view_names", return_value=["update_stock", "is_return", "due_date", "set_warehouse", "currency"]):
			names = [f.fieldname for f in d.quick_view()]
		self.assertEqual(names, ["due_date"])


class TestRegistry(unittest.TestCase):
	def test_every_definition_draws(self):
		frappe.set_user("Administrator")
		for key, d in REGISTRY.items():
			out = d.as_dict()
			self.assertEqual(out["key"], key)
			self.assertTrue(out["fields"])
			for f in out["fields"]:
				self.assertIn(f["type"], B.TYPES, f"{key}.{f['fieldname']}")

	def test_unknown_form(self):
		with self.assertRaises(frappe.DoesNotExistError):
			get("nope")
