"""Return to supplier (rx_ui.api.supplier_returns). Rolled back after each test.
bench --site <test-site> run-tests --module rx_ui.tests.test_supplier_returns
"""

import json
import unittest

import frappe
from frappe.utils import flt

from rx_ui.api import supplier_returns as S


def _supplier():
	for s in S.suppliers(""):
		if S.returnable(s["name"])["lines"]:
			return s["name"]
	return None


class TestSupplierReturns(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.sup = _supplier()
		if not self.sup:
			self.skipTest("test data: a supplier with returnable stock")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _make(self, l, q, reason="Expired", ref=None):
		return S.make(self.sup, json.dumps([{"item_code": l["item_code"], "batch_no": l["batch_no"], "warehouse": l["warehouse"], "qty": q}]), reason, ref)

	def test_shape(self):
		r = S.returnable(self.sup)
		for l in r["lines"]:
			self.assertGreater(l["max"], 0)
			self.assertLessEqual(l["max"], min(l["in_stock"], l["left"]) + 1e-9)
			self.assertTrue(l["receipts"])
		self.assertIn("Expired", S.context()["reasons"])

	def test_return_and_what_is_left(self):
		l = S.returnable(self.sup)["lines"][0]
		q = min(2, l["max"])
		out = self._make(l, q, ref="CN-1")
		dt = out["doctype"]
		self.assertEqual(len(out["made"]), 1)
		ret = frappe.get_doc(dt, out["made"][0]["name"])
		self.assertEqual(ret.is_return, 1)
		self.assertEqual(ret.return_against, out["made"][0]["against"])
		self.assertEqual(ret.supplier, self.sup)
		self.assertAlmostEqual(sum(flt(i.stock_qty) for i in ret.items), -q)
		self.assertTrue(all(i.warehouse == l["warehouse"] and (i.batch_no or None) == l["batch_no"] for i in ret.items))
		self.assertIn("Expired", ret.remarks)
		self.assertIn("CN-1", ret.remarks)
		after = {x["key"]: x for x in S.returnable(self.sup)["lines"]}
		if l["key"] in after:
			self.assertAlmostEqual(after[l["key"]]["in_stock"], l["in_stock"] - q)

	def test_split_over_receipts(self):
		many = [x for x in S.returnable(self.sup)["lines"] if len(x["receipts"]) > 1 and x["max"] > 1]
		if not many:
			self.skipTest("test data: a batch on two receipts")
		l = many[0]
		out = self._make(l, l["max"])
		self.assertAlmostEqual(sum(m["amount"] for m in out["made"]) > 0, True)
		self.assertEqual(len({m["against"] for m in out["made"]}), len(out["made"]))

	def test_refusals(self):
		l = S.returnable(self.sup)["lines"][0]
		with self.assertRaises(frappe.ValidationError):
			self._make(l, l["in_stock"] + 1)
		with self.assertRaises(frappe.ValidationError):
			self._make(l, 1, reason=" ")
		with self.assertRaises(frappe.PermissionError):
			S.make(self.sup, json.dumps([{"item_code": l["item_code"], "batch_no": l["batch_no"], "warehouse": "Not A Warehouse", "qty": 1}]), "Expired")

	def test_rights(self):
		clerk = "rxui-return-clerk@example.com"
		if not frappe.db.exists("User", clerk):
			frappe.get_doc({"doctype": "User", "email": clerk, "first_name": "Clerk", "send_welcome_email": 0, "roles": [{"role": "Accounts User"}]}).insert(ignore_permissions=True)
		frappe.set_user(clerk)
		if not S.can_use():
			with self.assertRaises(frappe.PermissionError):
				S.returnable(self.sup)

	def test_batch_page_offers_it(self):
		from rx_ui.api.batches import get

		l = next((x for x in S.returnable(self.sup)["lines"] if x["batch_no"]), None)
		if l:
			self.assertEqual(get(l["batch_no"])["return_to"], self.sup)
