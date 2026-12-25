"""Taxes and discounts on the simple forms (rx_ui.forms.money): sales orders, quotations,
purchase orders, supplier invoices. Rolled back after each test.

bench --site <test-site> run-tests --module rx_ui.tests.test_forms_money
"""

import json
import unittest
from unittest.mock import patch

import frappe
from frappe.utils import add_days, flt, nowdate

from rx_ui import scope
from rx_ui.api import forms
from rx_ui.forms import get, money
from rx_ui.forms.sales_order import _sell_from, default_price_list


def _item():
	return frappe.db.get_value("Item", {"is_sales_item": 1, "is_purchase_item": 1, "disabled": 0, "is_stock_item": 1, "has_variants": 0}, "name")


def _customer():
	from rx_ui.api.customers import walk_in

	return frappe.db.get_value("Customer", {"disabled": 0, "name": ("!=", walk_in())}, "name")


def _template(doctype, company):
	return frappe.db.get_value(doctype, {"company": company, "disabled": 0}, "name")


class TestFormsMoney(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.wh = scope.default_warehouse([w["name"] for w in _sell_from()])
		self.item, self.cust = _item(), _customer()
		self.company = frappe.db.get_value("Warehouse", self.wh, "company") if self.wh else None
		self.supplier = self._supplier()
		if not (self.wh and self.item and self.cust and self.supplier):
			self.skipTest("test data: a warehouse, an item, a customer and a supplier")
		self.sales_tpl = _template("Sales Taxes and Charges Template", self.company)
		self.buy_tpl = _template("Purchase Taxes and Charges Template", self.company)

	def _supplier(self):
		"""One that may trade with the company (none listed, or the company among them)."""
		for s in frappe.get_all("Supplier", {"disabled": 0}, pluck="name", order_by="creation"):
			allowed = frappe.get_all("Allowed To Transact With", {"parent": s, "parenttype": "Supplier"}, pluck="company")
			if not allowed or self.company in allowed:
				return s
		return None

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def so_data(self, discount=0, taxes=None, pct=0, amount=0, rate=100, qty=2):
		values = {"customer": self.cust, "selling_price_list": default_price_list(), "set_warehouse": self.wh, "delivery_date": add_days(nowdate(), 2)}
		if taxes is not None:
			values[money.TAXES] = taxes
		values[money.PCT], values[money.AMOUNT] = pct, amount
		return {"values": values, "lines": [{"item_code": self.item, "qty": qty, "rate": rate, "discount": discount}]}

	def test_definitions_have_money(self):
		for key, tpl, capped in (("sales_order", "Sales", True), ("quotation", "Sales", True), ("purchase_order", "Purchase", False), ("supplier_invoice", "Purchase", False)):
			d = get(key)
			self.assertEqual(d.money.taxes, f"{tpl} Taxes and Charges Template", key)
			self.assertEqual(d.money.capped, capped, key)
			dd = d.as_dict()
			taxes = next(f for f in dd["fields"] if f["fieldname"] == money.TAXES)
			self.assertTrue(taxes["auto"])
			self.assertTrue(dd["lines"]["discount"])

	def test_sales_order_discounts_and_taxes(self):
		if not self.sales_tpl:
			self.skipTest("no sales tax template")
		v = forms.save("sales_order", json.dumps(self.so_data(discount=10, taxes=self.sales_tpl, pct=5)))
		so = frappe.get_doc("Sales Order", v["name"])
		row = so.items[0]
		self.assertEqual((flt(row.price_list_rate), flt(row.discount_percentage), flt(row.rate)), (100, 10, 90))
		self.assertEqual(flt(so.additional_discount_percentage), 5)
		self.assertEqual(so.apply_discount_on, "Net Total")
		# 5% of the net total before it (before tax: with VAT in the price, less than 5% of 180)
		self.assertAlmostEqual(flt(so.discount_amount), 0.05 * (flt(so.net_total) + flt(so.discount_amount)), places=1)
		self.assertEqual(so.taxes_and_charges, self.sales_tpl)
		tpl_rows = frappe.get_all("Sales Taxes and Charges", {"parent": self.sales_tpl, "parenttype": "Sales Taxes and Charges Template"}, pluck="account_head", order_by="idx")
		self.assertEqual([t.account_head for t in so.taxes], tpl_rows)
		# as the screen reads it: the price before discount, its %, the template and its name
		self.assertEqual((v["lines"][0]["rate"], v["lines"][0]["discount"]), (100, 10))
		self.assertEqual(v["values"][money.TAXES], self.sales_tpl)
		self.assertTrue(v["labels"][money.TAXES])
		self.assertEqual(len(v["totals"]["tax_rows"]), len(tpl_rows))
		self.assertAlmostEqual(v["totals"]["line_discount"], 20)
		self.assertIsNone(v["complex"])
		# saved again unchanged: the same
		v2 = forms.save("sales_order", json.dumps({**self.so_data(discount=10, taxes=self.sales_tpl, pct=5), "modified": v["modified"]}), name=v["name"])
		self.assertAlmostEqual(v2["totals"]["grand_total"], v["totals"]["grand_total"])

	def test_no_taxes_and_amount_discount(self):
		v = forms.save("sales_order", json.dumps(self.so_data(taxes=money.NONE, amount=15)))
		so = frappe.get_doc("Sales Order", v["name"])
		self.assertFalse(so.taxes)
		self.assertFalse(so.taxes_and_charges)
		self.assertEqual((flt(so.additional_discount_percentage), flt(so.discount_amount)), (0, 15))
		self.assertEqual(v["values"][money.TAXES], money.NONE)
		self.assertEqual(v["labels"][money.TAXES], "No taxes")
		self.assertEqual(v["values"][money.AMOUNT], 15)
		self.assertAlmostEqual(flt(so.grand_total), 185)

	def test_taxes_follow_erpnext_until_chosen(self):
		v = forms.save("sales_order", json.dumps(self.so_data(taxes=None)))
		so = frappe.get_doc("Sales Order", v["name"])
		self.assertEqual(v["values"][money.TAXES], so.taxes_and_charges or money.NONE)

	def test_another_companys_template_refused(self):
		other = frappe.db.get_value("Sales Taxes and Charges Template", {"company": ("!=", self.company), "disabled": 0}, "name")
		if not other:
			self.skipTest("no other company's template")
		with self.assertRaises(frappe.ValidationError):
			forms.save("sales_order", json.dumps(self.so_data(taxes=other)))

	def test_discount_out_of_range(self):
		for bad in (self.so_data(discount=120), self.so_data(pct=101), self.so_data(amount=-5)):
			with self.assertRaises(frappe.ValidationError):
				forms.save("sales_order", json.dumps(bad))

	def test_preview_saves_nothing(self):
		before = frappe.db.count("Sales Order")
		got = forms.preview("sales_order", json.dumps(self.so_data(discount=10, taxes=money.NONE)))
		self.assertEqual(frappe.db.count("Sales Order"), before)
		self.assertAlmostEqual(got["totals"]["grand_total"], 180)
		self.assertAlmostEqual(got["discount"]["given"], 10)
		self.assertEqual(got["values"][money.TAXES], money.NONE)
		# nothing to work out yet: no lines, or a field ERPNext needs
		self.assertIsNone(forms.preview("sales_order", json.dumps({"values": {}, "lines": []}))["totals"])
		self.assertIsNone(forms.preview("sales_order", json.dumps({"values": {}, "lines": [{"item_code": self.item, "qty": 1}]}))["totals"])

	def test_sales_discount_limit(self):
		"""Over the person's limit: refused on save (rx_setup.discounts), shown in the preview."""
		with patch("rx_setup.discounts.limit", return_value=10.0), patch.object(money, "discount_limit", return_value=10.0):
			forms.save("sales_order", json.dumps(self.so_data(discount=10, taxes=money.NONE)))
			with self.assertRaises(frappe.ValidationError):
				forms.save("sales_order", json.dumps(self.so_data(discount=10, pct=5, taxes=money.NONE)))
			got = forms.preview("sales_order", json.dumps(self.so_data(discount=20, taxes=money.NONE)))
			self.assertEqual((got["discount"]["given"], got["discount"]["limit"]), (20, 10.0))

	def test_purchase_order(self):
		data = {
			"values": {"supplier": self.supplier, "set_warehouse": self.wh, "schedule_date": add_days(nowdate(), 3), money.TAXES: self.buy_tpl or money.NONE, money.PCT: 2},
			"lines": [{"item_code": self.item, "qty": 4, "rate": 50, "discount": 5}],
		}
		v = forms.save("purchase_order", json.dumps(data))
		po = frappe.get_doc("Purchase Order", v["name"])
		self.assertEqual((flt(po.items[0].price_list_rate), flt(po.items[0].rate)), (50, 47.5))
		self.assertEqual(flt(po.additional_discount_percentage), 2)
		self.assertEqual(po.taxes_and_charges or money.NONE, self.buy_tpl or money.NONE)
		self.assertIsNone(v["complex"])

	def test_what_this_screen_cant_keep(self):
		d = get("sales_order")
		v = forms.save("sales_order", json.dumps(self.so_data(taxes=money.NONE)))
		so = frappe.get_doc("Sales Order", v["name"])
		acc = frappe.db.get_value("Account", {"company": self.company, "account_type": "Tax", "is_group": 0}, "name")
		if acc:
			so.append("taxes", {"charge_type": "On Net Total", "account_head": acc, "rate": 3, "description": "by hand"})
			self.assertIn("by hand", d.complex(so))
			so.taxes = []
		so.apply_discount_on, so.discount_amount = "Grand Total", 5
		self.assertIn("grand total", d.complex(so))

	def test_supplier_invoice_discount_editable(self):
		"""An extra discount no longer sends a supplier invoice to the desk."""
		d = get("supplier_invoice")
		pi = frappe.new_doc("Purchase Invoice")
		pi.update({"supplier": self.supplier, "company": self.company, "currency": frappe.get_cached_value("Company", self.company, "default_currency"), "apply_discount_on": "Net Total", "additional_discount_percentage": 5, "discount_amount": 10})
		pi.append("items", {"item_code": self.item, "qty": 1, "rate": 200})
		self.assertIsNone(d.complex(pi))
