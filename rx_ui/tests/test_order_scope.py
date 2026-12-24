"""Orders made in rx_ui carry their branch's cost center (not the company's Main), and the
sales / purchase order lists show only the person's branches. A person limited to their
branch's cost center couldn't open an order with Main on its lines.
bench --site <test-site> run-tests --module rx_ui.tests.test_order_scope
"""

import unittest

import frappe
from frappe.utils import add_days, nowdate

from rx_ui import scope
from rx_ui.forms import REGISTRY as FORMS


def _limited_user():
	for u in frappe.get_all("Rx Staff", {"enabled": 1, "all_branches": 0}, pluck="user"):
		frappe.set_user(u)
		if scope.my_branches():
			return u
	frappe.set_user("Administrator")
	return None


class TestOrderScope(unittest.TestCase):
	def tearDown(self):
		frappe.db.rollback()
		frappe.set_user("Administrator")

	def test_warehouse_cost_center_is_the_branch_one(self):
		b = frappe.get_all("Rx Branch", ["name", "cost_center"], filters={"cost_center": ("is", "set")}, limit=1)
		if not b:
			self.skipTest("no branch with a cost center")
		wh = scope.branch_warehouse(b[0].name)
		self.assertEqual(scope.warehouse_cost_center(wh), b[0].cost_center)
		self.assertIsNone(scope.warehouse_cost_center(None))

	def test_sales_order_lines_get_branch_cost_center(self):
		src = frappe.get_all("Sales Order Item", {"docstatus": 1}, ["item_code", "warehouse", "parent"], limit=1)
		if not src or not scope.warehouse_cost_center(src[0].warehouse):
			self.skipTest("no order from a branch warehouse")
		s = src[0]
		doc = frappe.new_doc("Sales Order")
		doc.customer = frappe.db.get_value("Sales Order", s.parent, "customer")
		doc.selling_price_list = frappe.db.get_value("Sales Order", s.parent, "selling_price_list")
		doc.set_warehouse = s.warehouse
		doc.delivery_date = add_days(nowdate(), 2)
		doc.append("items", {"item_code": s.item_code, "qty": 1})
		FORMS["sales_order"].complete(doc, {"selling_price_list": doc.selling_price_list}, [])
		cc = scope.warehouse_cost_center(s.warehouse)
		self.assertEqual(doc.cost_center, cc)
		self.assertEqual({r.cost_center for r in doc.items}, {cc})

	def test_lists_limited_to_my_branches(self):
		if not _limited_user():
			self.skipTest("no staff limited to a branch")
		f = scope.my_warehouse_filter()
		mine = {w["name"] for w in scope.my_warehouses()}
		self.assertEqual((f[0][0], f[0][1]), ("set_warehouse", "in"))
		self.assertTrue(set(f[0][2]) <= mine)
		self.assertEqual(FORMS["sales_order"].list_filters(), f)
		self.assertEqual(FORMS["purchase_order"].list_filters(), f)

	def test_unlimited_person_unfiltered(self):
		frappe.set_user("Administrator")
		self.assertEqual(scope.my_warehouse_filter(), [])
