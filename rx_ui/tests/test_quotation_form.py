"""Quotation (rx_ui.forms.quotation) and its Make sales order (rx_ui.api.quotations).
Rolled back after each test.
bench --site <test-site> run-tests --module rx_ui.tests.test_quotation_form
"""

import json
import unittest

import frappe
from frappe.utils import add_days, date_diff, flt, nowdate

from rx_ui import scope
from rx_ui.api import forms, quotations
from rx_ui.forms import get
from rx_ui.forms.sales_order import _sell_from, default_price_list


def _item():
	return frappe.db.get_value("Item", {"is_sales_item": 1, "disabled": 0, "is_stock_item": 1, "has_variants": 0}, "name")


def _customer():
	from rx_ui.api.customers import walk_in

	return frappe.db.get_value("Customer", {"disabled": 0, "name": ("!=", walk_in())}, "name")


class TestQuotationForm(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.wh = scope.default_warehouse([w["name"] for w in _sell_from()])
		self.item, self.cust = _item(), _customer()
		if not (self.wh and self.item and self.cust):
			self.skipTest("test data: a warehouse, a sales item and a customer")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _save(self, submit=0, rate=12.5, valid=None):
		data = {
			"values": {"party_name": self.cust, "selling_price_list": default_price_list(), "set_warehouse": self.wh, "valid_till": valid or add_days(nowdate(), 14)},
			"lines": [{"item_code": self.item, "qty": 3, "rate": rate}],
		}
		return forms.save("quotation", json.dumps(data), submit=submit)

	def test_listed_and_defaults(self):
		d = get("quotation").as_dict()
		self.assertEqual(d["doctype"], "Quotation")
		names = {f["fieldname"]: f for f in d["fields"]}
		self.assertIn("valid_till", names)
		self.assertTrue(names["valid_till"]["default"])
		self.assertEqual(set(d["list_tabs"]), {"Open", "Expired"})

	def test_draft_keeps_typed_rate_and_warehouse(self):
		v = self._save()
		q = frappe.get_doc("Quotation", v["name"])
		self.assertEqual(q.quotation_to, "Customer")
		self.assertEqual(q.party_name, self.cust)
		self.assertAlmostEqual(flt(q.items[0].rate), 12.5)
		self.assertEqual(q.items[0].warehouse, self.wh)
		self.assertEqual(get("quotation").values_of(q)["set_warehouse"], self.wh)

	def test_past_date_refused(self):
		with self.assertRaises(frappe.ValidationError):
			self._save(valid=add_days(nowdate(), -1))

	def test_confirm_then_order(self):
		v = self._save(submit=1)
		self.assertEqual(frappe.db.get_value("Quotation", v["name"], "docstatus"), 1)
		steps = v["steps"]
		self.assertEqual([a["key"] for a in steps["actions"]][:1], ["order"])
		left = date_diff(frappe.db.get_value("Quotation", v["name"], "valid_till"), nowdate())
		self.assertIn(f"{left} days left" if left > 1 else "left" if left == 1 else "last day", steps["note"])  # how long it holds
		self.assertEqual(steps["note_tone"], "amber" if left <= 7 else None)
		made = quotations.make_sales_order(v["name"])
		so = frappe.get_doc("Sales Order", made["name"])
		self.assertEqual(so.docstatus, 0)
		self.assertEqual(so.customer, self.cust)
		self.assertEqual(so.set_warehouse, self.wh)
		self.assertEqual(so.items[0].prevdoc_docname, v["name"])
		self.assertAlmostEqual(flt(so.items[0].rate), 12.5)
		self.assertTrue(made["to"].startswith("/f/sales_order/"))
		so.submit()
		self.assertEqual(frappe.db.get_value("Quotation", v["name"], "status"), "Ordered")
		after = forms.get("quotation", v["name"])["steps"]
		self.assertTrue(after["finished"])
		self.assertNotIn("order", [a["key"] for a in after["actions"]])
		self.assertEqual([x["name"] for x in after["docs"]], [so.name])

	def test_draft_not_ordered(self):
		v = self._save()
		with self.assertRaises(frappe.ValidationError):
			quotations.make_sales_order(v["name"])

	def test_link_opens_the_form(self):
		from rx_ui.api.docs import link

		self.assertEqual(link("Quotation", "Q-1")["to"], "/f/quotation/Q-1")
