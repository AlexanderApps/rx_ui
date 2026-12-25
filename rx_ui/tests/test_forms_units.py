"""Units on the order forms (rx_ui.forms.base: Lines.units): a line in any of its item's units,
priced in it. Rolled back after each test.

bench --site <test-site> run-tests --module rx_ui.tests.test_forms_units
"""

import json
import unittest

import frappe
from frappe.utils import add_days, flt, nowdate

from rx_ui import scope
from rx_ui.api import forms
from rx_ui.forms import get
from rx_ui.forms.base import set_unit, units_of
from rx_ui.forms.sales_order import _sell_from, default_price_list

ITEM = "_RXT-UNIT"


class TestFormsUnits(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.wh = scope.default_warehouse([w["name"] for w in _sell_from()])
		self.pl = default_price_list()
		from rx_ui.api.customers import walk_in

		self.cust = frappe.db.get_value("Customer", {"disabled": 0, "name": ("!=", walk_in())}, "name")
		if not (self.wh and self.pl and self.cust):
			self.skipTest("test data: a warehouse, a price list and a customer")
		if not frappe.db.exists("UOM", "Box"):
			frappe.get_doc({"doctype": "UOM", "uom_name": "Box"}).insert()
		frappe.db.set_value("UOM", "Box", "enabled", 1)
		if not frappe.db.exists("Item", ITEM):
			frappe.get_doc(
				{
					"doctype": "Item", "item_code": ITEM, "item_name": "Unit test caps", "item_group": "All Item Groups", "stock_uom": "Nos",
					"is_stock_item": 1, "is_sales_item": 1, "is_purchase_item": 1, "uoms": [{"uom": "Nos", "conversion_factor": 1}, {"uom": "Box", "conversion_factor": 10}],
				}
			).insert()
		frappe.db.delete("Item Price", {"item_code": ITEM})
		frappe.get_doc({"doctype": "Item Price", "item_code": ITEM, "price_list": self.pl, "price_list_rate": 2, "uom": "Nos"}).insert()

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def so(self, uom, rate=None, qty=3):
		line = {"item_code": ITEM, "qty": qty, "uom": uom}
		if rate is not None:
			line["rate"] = rate
		data = {"values": {"customer": self.cust, "selling_price_list": self.pl, "set_warehouse": self.wh, "delivery_date": add_days(nowdate(), 2), "taxes_and_charges": "none"}, "lines": [line]}
		return forms.save("sales_order", json.dumps(data))

	def test_units_of(self):
		self.assertEqual(units_of([ITEM])[ITEM], [{"uom": "Nos", "factor": 1.0}, {"uom": "Box", "factor": 10.0}])
		self.assertEqual(units_of([]), {})

	def test_forms_with_units(self):
		for key in ("sales_order", "quotation", "purchase_order", "supplier_invoice"):
			self.assertTrue(get(key).as_dict()["lines"]["units"], key)

	def test_sales_order_in_boxes(self):
		v = self.so("Box", rate=19)
		row = frappe.get_doc("Sales Order", v["name"]).items[0]
		self.assertEqual((row.uom, flt(row.conversion_factor), flt(row.stock_qty), flt(row.rate)), ("Box", 10, 30, 19))
		line = v["lines"][0]
		self.assertEqual((line["uom"], line["conversion_factor"], [u["uom"] for u in line["uoms"]]), ("Box", 10, ["Nos", "Box"]))
		self.assertFalse(line["uom_locked"])

	def test_unit_the_item_hasnt_refused(self):
		with self.assertRaises(frappe.ValidationError):
			self.so("Kg")

	def test_unit_prices(self):
		d = get("sales_order")
		values = {"selling_price_list": self.pl}
		# no Box price on the list: the stock unit's × 10
		self.assertEqual(d.unit_rates([(ITEM, "Nos", 1), (ITEM, "Box", 10)], values), [2, 20])
		# a Box price of its own wins
		frappe.get_doc({"doctype": "Item Price", "item_code": ITEM, "price_list": self.pl, "price_list_rate": 18, "uom": "Box"}).insert()
		self.assertEqual(d.unit_rates([(ITEM, "Box", 10)], values), [18])
		got = forms.unit_rates("sales_order", json.dumps(values), json.dumps([{"item_code": ITEM, "uom": "Box"}, {"item_code": ITEM, "uom": "Nos"}]))
		self.assertEqual([(g["uom"], g["factor"], g["rate"]) for g in got], [("Box", 10, 18), ("Nos", 1, 2)])

	def test_new_line_in_the_items_unit(self):
		frappe.db.set_value("Item", ITEM, {"sales_uom": "Box", "purchase_uom": None, "last_purchase_rate": 1.5})
		hit = next(i for i in forms.items("sales_order", ITEM, json.dumps({"selling_price_list": self.pl})) if i["item_code"] == ITEM)
		self.assertEqual((hit["uom"], hit["conversion_factor"], hit["rate"]), ("Box", 10, 20))
		po = next(i for i in forms.items("purchase_order", ITEM) if i["item_code"] == ITEM)
		self.assertEqual((po["uom"], po["rate"]), ("Nos", 1.5))  # no purchase unit: the stock unit, at the last purchase rate
		frappe.db.set_value("Item", ITEM, "purchase_uom", "Box")
		po = next(i for i in forms.items("purchase_order", ITEM) if i["item_code"] == ITEM)
		self.assertEqual((po["uom"], po["rate"]), ("Box", 15))

	def test_lines_from_a_delivery_keep_their_unit(self):
		d = get("supplier_invoice")
		self.assertTrue(d.uom_locked(frappe._dict(pr_detail="x")))
		self.assertFalse(d.uom_locked(frappe._dict()))
		self.assertFalse(get("purchase_order").uom_locked(frappe._dict(pr_detail="x")))  # no linked lines there

	def test_set_unit(self):
		row = frappe._dict(item_code=ITEM, uom="Nos", conversion_factor=1)
		set_unit(row, None)
		self.assertEqual(row.uom, "Nos")
		set_unit(row, "Box")
		self.assertEqual((row.uom, row.conversion_factor), ("Box", 10))
