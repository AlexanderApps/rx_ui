"""Item lookup → Duplicate (rx_ui.api.items.duplicate): the whole item copied as the desk's
Duplicate, under a new code from rx_setup's item codes. Rolled back after each test.
bench --site <test-site> run-tests --module rx_ui.tests.test_item_duplicate
"""

import unittest

import frappe

from rx_ui.api import items as I
from rx_ui.api import stock


def _item():
	return frappe.get_all("Item", {"disabled": 0, "has_variants": 0, "variant_of": ("is", "not set"), "is_stock_item": 1}, pluck="name", order_by="creation desc", limit=1)[0]


class TestItemDuplicate(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_copy_with_a_new_code(self):
		code = _item()
		src = frappe.get_doc("Item", code)
		ctx = I.duplicate_context(code)
		self.assertEqual((ctx["item_code"], ctx["item_name"], ctx["item_group"]), (code, src.item_name, src.item_group))
		mode = ctx["code"]["mode"]
		r = I.duplicate(code, "QA Copy of " + src.item_name, code=ctx["code"].get("code") if mode == "Typed" else None)
		new = frappe.get_doc("Item", r["item_code"])
		self.assertNotEqual(new.name, code)
		self.assertEqual(new.item_name, "QA Copy of " + src.item_name)
		self.assertEqual((new.item_group, new.stock_uom, new.is_stock_item), (src.item_group, src.stock_uom, src.is_stock_item))
		self.assertEqual([u.uom for u in new.uoms], [u.uom for u in src.uoms])
		self.assertFalse(new.barcodes)  # barcodes are the original's alone
		for f in ("rx_generic_name", "rx_dosage_form", "rx_storage"):
			if src.meta.has_field(f):
				self.assertEqual(new.get(f), src.get(f))

	def test_name_needed_and_card_offers_it(self):
		code = _item()
		with self.assertRaises(frappe.ValidationError):
			I.duplicate(code, "  ")
		self.assertTrue(stock.card(code)["can_duplicate"])

	def test_not_for_those_who_cant_add_items(self):
		code = _item()
		clerk = "rxui-dup-clerk@example.com"
		if not frappe.db.exists("User", clerk):
			frappe.get_doc({"doctype": "User", "email": clerk, "first_name": "Clerk", "send_welcome_email": 0, "roles": [{"role": "Stock User"}]}).insert(ignore_permissions=True)
		frappe.set_user(clerk)
		with self.assertRaises(frappe.PermissionError):
			I.duplicate(code, "QA nope")

	def test_callable(self):
		self.assertIn(I.duplicate, frappe.whitelisted)
		self.assertIn(I.duplicate_context, frappe.whitelisted)
