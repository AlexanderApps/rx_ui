"""A placed purchase order's items changed from rx_ui (rx_ui.forms.purchase_order, the
desk's Update Items): when it's allowed, and what goes to ERPNext's update_child_qty_rate.
bench --site <test-site> run-tests --module rx_ui.tests.test_po_update
"""

import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import frappe

from rx_ui.forms import purchase_order as po


def order(**kw):
	d = dict(
		name="PO-1", docstatus=1, status="To Receive and Bill", per_received=0, per_billed=0, supplier="S", set_warehouse="W",
		schedule_date="2026-12-30", company="C", workflow_state="Approved",
		items=[frappe._dict(name="r1", item_code="A", qty=10, rate=2, uom="Nos", conversion_factor=1, schedule_date="2026-12-30", description="A", received_qty=4, billed_amt=0)],
	)
	d.update(kw)
	return SimpleNamespace(**d, can_update_items=lambda: True)  # not a dict: "items" is the order's lines


class TestWhen(unittest.TestCase):
	def allowed(self, doc, write=True, wf=True):
		with patch.object(po.frappe, "has_permission", return_value=write), patch.object(po, "_workflow_allows_edit", return_value=wf):
			return po.DEF.can_update_items(doc)

	def test_open_order_may_change(self):
		self.assertTrue(self.allowed(order()))

	def test_not_when_closed_received_billed_or_on_hold(self):
		for kw in ({"status": "Closed"}, {"status": "On Hold"}, {"per_received": 100}, {"per_billed": 100}):
			self.assertFalse(self.allowed(order(**kw)), kw)

	def test_not_without_write_or_against_the_workflow(self):
		self.assertFalse(self.allowed(order(), write=False))
		self.assertFalse(self.allowed(order(), wf=False))  # an approved order: its approver only


class TestWhat(unittest.TestCase):
	def test_kept_line_keeps_its_details_new_line_priced(self):
		sent = {}
		doc = order()
		with (
			patch("erpnext.controllers.accounts_controller.update_child_qty_rate", side_effect=lambda dt, items, name, child: sent.update(items=json.loads(items), name=name)),
			patch.object(po.frappe, "get_all", return_value=[frappe._dict(name="B", item_name="B", description="B desc", stock_uom="Nos", purchase_uom=None)]),
			patch.object(po, "_rate_of", return_value=7.5),
		):
			po.DEF.update_items(doc, [frappe._dict(name="r1", item_code="A", qty=12, rate=2.5), frappe._dict(item_code="B", qty=3)])
		kept, new = sent["items"]
		self.assertEqual((kept["docname"], kept["qty"], kept["rate"], kept["description"], kept["uom"]), ("r1", 12, 2.5, "A", "Nos"))
		self.assertEqual((new.get("docname"), new["qty"], new["rate"], new["description"], new["schedule_date"]), (None, 3, 7.5, "B desc", "2026-12-30"))

	def test_billed_line_keeps_its_rate(self):
		sent = {}
		doc = order()
		doc.items[0].billed_amt = 8
		with patch("erpnext.controllers.accounts_controller.update_child_qty_rate", side_effect=lambda dt, items, name, child: sent.update(items=json.loads(items))):
			po.DEF.update_items(doc, [frappe._dict(name="r1", item_code="A", qty=10, rate=99)])
		self.assertEqual(sent["items"][0]["rate"], 2)


class TestSteps(unittest.TestCase):
	"""A placed order's next step: receive, then record the supplier's invoice, then pay."""

	def steps(self, received, billed, prs=(), pis=()):
		doc = order(per_received=received, per_billed=billed, grand_total=100, supplier_name="S", currency="GHS")
		doc.get = lambda k, d=None: getattr(doc, k, d)

		def get_all(dt, filters=None, fields=None, **kw):
			return [frappe._dict(r) for r in {"Purchase Receipt": prs, "Purchase Invoice": pis}.get(dt, [])]

		with (
			patch.object(po.frappe, "get_all", side_effect=get_all),
			patch.object(po, "_parents", return_value=["x"]),
			patch("rx_ui.api.receive.can_use", return_value=True),
			patch("rx_ui.api.payments.can_use", return_value=True),
			patch("rx_ui.forms.supplier_invoice.DEF.can_use", return_value=True),
			patch.object(po.frappe, "format", side_effect=lambda v, *a, **k: str(v)),
		):
			return po.DEF.steps(doc)

	def test_nothing_received_receive_first(self):
		s = self.steps(0, 0)
		from rx_ui.api import invoice_imports

		# Receive goods, and (with Rx Stock's invoice import) Receive from their invoice
		want = ["receive", "import"] if invoice_imports.can_use() else ["receive"]
		self.assertEqual([a["key"] for a in s["actions"]], want)
		self.assertIn("order=PO-1", s["actions"][0]["to"])
		if "import" in want:
			self.assertEqual(s["actions"][1]["to"], "/invoice-imports/new?order=PO-1")

	def test_received_not_billed_record_the_invoice(self):
		s = self.steps(100, 0, prs=[{"name": "GRN-1", "status": "To Bill", "docstatus": 1, "per_billed": 0}])
		self.assertEqual([a["key"] for a in s["actions"]], ["bill"])
		self.assertIn("rx_receipt=GRN-1", s["actions"][0]["to"])

	def test_billed_and_owed_pay(self):
		s = self.steps(100, 100, prs=[{"name": "GRN-1", "status": "Completed", "docstatus": 1, "per_billed": 100}], pis=[{"name": "PI-1", "status": "Unpaid", "docstatus": 1, "grand_total": 100, "outstanding_amount": 100}])
		self.assertEqual([a["key"] for a in s["actions"]], ["pay"])
		self.assertFalse(s["finished"])

	def test_paid_is_done(self):
		s = self.steps(100, 100, prs=[{"name": "GRN-1", "status": "Completed", "docstatus": 1, "per_billed": 100}], pis=[{"name": "PI-1", "status": "Paid", "docstatus": 1, "grand_total": 100, "outstanding_amount": 0}])
		self.assertEqual((s["actions"], s["finished"]), ([], True))
