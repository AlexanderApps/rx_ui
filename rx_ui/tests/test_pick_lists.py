"""Pick lists in rx_ui (rx_ui.api.pick_lists): what was picked is changed without the desk.
A short pick lowers the line, 0 takes it off, another batch must hold the stock, nothing
over what was asked, and a confirmed one can't be changed. Uses a draft made from a test
sales order with batches; everything is rolled back.
bench --site <test-site> run-tests --module rx_ui.tests.test_pick_lists
"""

import json
import unittest

import frappe

from rx_ui.api import pick_lists as P


def _order():
	rows = frappe.db.sql(
		"""select so.name from `tabSales Order` so where so.docstatus=1 and so.status in ('To Deliver and Bill','To Deliver')
		and exists(select 1 from `tabSales Order Item` i join `tabItem` it on it.name=i.item_code
		where i.parent=so.name and it.has_batch_no=1) order by so.creation desc""",
		pluck="name",
	)
	return rows[0] if rows else None


class TestPickLists(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		so = _order()
		if not so:
			self.skipTest("no sales order with batch items to deliver")
		from rx_setup import sell_steps as S

		self.pl = S._mapped(frappe.get_doc("Sales Order", so), "pick")
		self.pl.insert()
		self.v = P.get(self.pl.name)
		if not self.v["lines"]:
			self.skipTest("nothing to pick")

	def tearDown(self):
		frappe.db.rollback()
		frappe.set_user("Administrator")

	def lines(self, **change):
		out = [{"name": l["name"], "picked": l["picked"], "batch_no": l["batch_no"]} for l in self.v["lines"]]
		for i, kw in change.items():
			out[int(i[1:])].update(kw)
		return json.dumps(out)

	def test_listed_as_open(self):
		self.assertIn(self.pl.name, [r["name"] for r in P.pick_lists("open")["rows"]])
		self.assertTrue(self.v["can_edit"])

	def test_short_pick_saved_manually(self):
		first = self.v["lines"][0]
		if first["qty"] < 2:
			self.skipTest("line too small")
		out = P.save(self.pl.name, self.lines(l0={"picked": first["qty"] - 1}), self.v["modified"])
		self.assertEqual(out["lines"][0]["picked"], first["qty"] - 1)
		self.assertEqual(frappe.db.get_value("Pick List", self.pl.name, "pick_manually"), 1)

	def test_zero_removes_line_but_not_all(self):
		if len(self.v["lines"]) > 1:
			out = P.save(self.pl.name, self.lines(l0={"picked": 0}), self.v["modified"])
			self.assertEqual(len(out["lines"]), len(self.v["lines"]) - 1)
		everything = json.dumps([{"name": l["name"], "picked": 0, "batch_no": l["batch_no"]} for l in self.v["lines"]])
		with self.assertRaises(frappe.ValidationError):
			P.save(self.pl.name, everything, P.get(self.pl.name)["modified"])

	def test_more_than_asked_refused(self):
		with self.assertRaises(frappe.ValidationError):
			P.save(self.pl.name, self.lines(l0={"picked": self.v["lines"][0]["qty"] + 1}), self.v["modified"])

	def test_batch_must_belong_and_hold_stock(self):
		with self.assertRaises(frappe.ValidationError):
			P.save(self.pl.name, self.lines(l0={"batch_no": "NO-SUCH-BATCH"}), self.v["modified"])

	def test_stale_copy_refused(self):
		with self.assertRaises(frappe.ValidationError):
			P.save(self.pl.name, self.lines(), "2000-01-01 00:00:00")

	def test_confirm_then_locked(self):
		c = P.confirm(self.pl.name, self.v["modified"])
		self.assertEqual(c["state"], "Open")
		self.assertFalse(c["can_edit"])
		with self.assertRaises(frappe.ValidationError):
			P.save(self.pl.name, self.lines(), c["modified"])

	def test_scope_needs_warehouse(self):
		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			P.get(self.pl.name)
