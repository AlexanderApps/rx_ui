"""Stock in and Repack (rx_ui.api.stock_in). Rolled back after each test.
bench --site <test-site> run-tests --module rx_ui.tests.test_stock_in
"""

import json
import unittest

import frappe
from frappe.utils import add_days, flt, nowdate

from rx_ui.api import stock_in as S


class TestStockIn(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.ctx = S.context()
		self.wh = self.ctx["default"]
		got = S.items(self.wh, "a")
		self.batched = next((i for i in got if i["has_batch_no"] and not i["auto_batch"]), None)
		self.plain = next((i for i in got if not i["has_batch_no"]), None)
		if not (self.wh and self.batched and self.plain):
			self.skipTest("test data: a warehouse, a batched and a plain item")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _in(self, reason, line, **kw):
		return S.receive(self.wh, reason, json.dumps([line]), **kw)

	def test_free_goods_with_a_new_batch(self):
		exp = add_days(nowdate(), 300)
		r = self._in("Free / bonus goods", {"item_code": self.batched["item_code"], "qty": 4, "rate": 0, "batch_no": "T-FREE-1", "expiry_date": exp}, source="A supplier")
		se = frappe.get_doc("Stock Entry", r["name"])
		self.assertEqual(se.purpose, "Material Receipt")
		row = se.items[0]
		self.assertEqual((row.batch_no, flt(row.qty), flt(row.basic_rate), row.t_warehouse), ("T-FREE-1", 4, 0, self.wh))
		self.assertEqual(str(frappe.db.get_value("Batch", "T-FREE-1", "expiry_date")), str(exp))
		self.assertIn("A supplier", se.remarks)

	def test_value_needed_unless_free(self):
		with self.assertRaises(frappe.ValidationError):
			self._in("Other", {"item_code": self.plain["item_code"], "qty": 1, "rate": 0})
		r = self._in("Other", {"item_code": self.plain["item_code"], "qty": 2, "rate": 5})
		self.assertAlmostEqual(r["value"], 10)

	def test_batch_needed(self):
		with self.assertRaises(frappe.ValidationError):
			self._in("Sample or donation", {"item_code": self.batched["item_code"], "qty": 1, "rate": 0})

	def test_not_my_warehouse(self):
		with self.assertRaises(frappe.PermissionError):
			S.receive("Nowhere - X", "Other", json.dumps([{"item_code": self.plain["item_code"], "qty": 1, "rate": 1}]))

	def test_repack_moves_the_value_and_expiry(self):
		frappe.db.set_value("Stock Entry Type", "Repack", "disabled", 0)
		self.assertTrue(S.context()["repack"])
		src = None
		for w in [x["name"] for x in self.ctx["warehouses"]]:
			src = next((i for i in S.items(w, "a", in_stock=1) if i["has_batch_no"] and i["batches"]), None)
			if src:
				self.wh = w
				break
		if not src:
			self.skipTest("test data: a batched item in stock")
		b = src["batches"][0]
		tgt = next(i for i in S.items(self.wh, "a") if i["item_code"] != src["item_code"] and i["has_batch_no"] and not i["auto_batch"])
		r = S.repack(self.wh, src["item_code"], 1, json.dumps([{"item_code": tgt["item_code"], "qty": 10, "batch_no": b["batch_no"] + "-T"}]), b["batch_no"])
		se = frappe.get_doc("Stock Entry", r["name"])
		out, made = se.items[0], se.items[1]
		self.assertEqual(out.s_warehouse, self.wh)
		self.assertAlmostEqual(flt(made.amount), flt(out.amount), places=2)
		self.assertEqual(str(frappe.db.get_value("Batch", b["batch_no"] + "-T", "expiry_date")), str(b["expiry_date"]))
		with self.assertRaises(frappe.ValidationError):
			S.repack(self.wh, src["item_code"], 1, json.dumps([{"item_code": src["item_code"], "qty": 2}]), b["batch_no"])
		with self.assertRaises(frappe.ValidationError):
			S.repack(self.wh, src["item_code"], b["qty"] + 1000, json.dumps([{"item_code": tgt["item_code"], "qty": 1, "batch_no": "X-T"}]), b["batch_no"])

	def test_switched_off_type(self):
		frappe.db.set_value("Stock Entry Type", "Repack", "disabled", 1)
		self.assertFalse(S.context()["repack"])
