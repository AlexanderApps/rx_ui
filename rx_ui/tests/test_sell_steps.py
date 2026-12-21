"""A Sales Order's Next step in rx_ui (rx_ui.api.sell_steps, forms view, list tabs).
bench --site <test-site> run-tests --module rx_ui.tests.test_sell_steps
"""

import unittest
from unittest.mock import patch

import frappe
from frappe.utils import add_days, nowdate

from rx_setup.schema import SALE_FLOWS, SALE_KEYS


def _eff(flow):
	return {**dict(zip(SALE_KEYS, SALE_FLOWS[flow])), "approval": False, "flow": flow}


class TestSellStepsUI(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		row = frappe.db.sql(
			"""select b.item_code, b.warehouse from tabBin b join tabItem i on i.name = b.item_code
			join tabWarehouse w on w.name = b.warehouse where b.actual_qty >= 4 and i.is_sales_item = 1
			and i.is_stock_item = 1 and w.is_group = 0 and ifnull(w.rx_use_areas, 0) = 0 limit 1""",
			as_dict=True,
		)
		cust = frappe.get_all("Customer", {"disabled": 0}, pluck="name", limit=1)
		if not row or not cust:
			self.skipTest("no stock or customer")
		r = row[0]
		self.so = frappe.get_doc(
			{
				"doctype": "Sales Order", "customer": cust[0], "company": frappe.db.get_value("Warehouse", r.warehouse, "company"),
				"transaction_date": nowdate(), "delivery_date": add_days(nowdate(), 1), "set_warehouse": r.warehouse,
				"items": [{"item_code": r.item_code, "qty": 1, "rate": 1, "warehouse": r.warehouse, "delivery_date": add_days(nowdate(), 1)}],
			}
		)
		self.so.insert()
		self.so.submit()

	def tearDown(self):
		frappe.db.rollback()
		frappe.set_user("Administrator")

	def test_view_has_steps_and_run_returns_the_order(self):
		from rx_ui.api import forms, sell_steps

		with patch("rx_setup.selling.settings", return_value=_eff("full")):
			v = forms.get("sales_order", self.so.name)
			self.assertEqual([a["key"] for a in v["steps"]["actions"]][:1], ["deliver"])
			out = sell_steps.run(self.so.name, "deliver")
			self.assertEqual(out["made"]["doctype"], "Delivery Note")
			self.assertTrue(out["made"]["to"].startswith("/doc/delivery-note/"))
			self.assertEqual(out["view"]["steps"]["actions"][0]["key"], "bill")
			self.assertTrue(any(d["doctype"] == "Delivery Note" and d.get("to") for d in out["view"]["steps"]["docs"]))

	def test_list_tabs(self):
		from rx_ui.api.forms import list as listing
		from rx_ui.forms.sales_order import DEF

		with patch("rx_setup.selling.settings", return_value=_eff("full")):
			tabs = list(DEF.list_tabs())
			self.assertEqual(len(tabs), 2)
			self.assertIn(self.so.name, [r.name for r in listing("sales_order", status=tabs[0])["rows"]])
		with patch("rx_setup.selling.settings", return_value=_eff("order_invoice")):
			self.assertEqual(len(DEF.list_tabs()), 1)

	def test_draft_has_no_steps(self):
		from rx_ui.forms.sales_order import DEF

		d = frappe.copy_doc(self.so)
		d.docstatus = 0
		self.assertIsNone(DEF.steps(d))

	def test_delivery_note_view(self):
		from rx_ui.api import docs, sell_steps

		with patch("rx_setup.selling.settings", return_value=_eff("full")):
			dn = sell_steps.run(self.so.name, "deliver")["made"]["name"]
		v = docs.get("delivery-note", dn)
		self.assertEqual(v["doctype"], "Delivery Note")
		self.assertTrue(any(l.get("doctype") == "Sales Order" for l in v["links"]))
