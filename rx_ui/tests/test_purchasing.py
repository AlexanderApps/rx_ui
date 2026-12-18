"""Purchase orders (rx_ui.api.purchasing, rx_ui.forms.purchase_order): placing an order
through the approval workflow, and ordering only for the person's branches.
bench --site <test-site> run-tests --module rx_ui.tests.test_purchasing
"""

import unittest
from unittest.mock import patch

import frappe

from rx_ui.api import purchasing as P
from rx_ui.forms import purchase_order as F


def draft(state="Draft"):
	return frappe._dict(workflow_state=state, get=lambda k, d=None: {"workflow_state": state}.get(k, d))


class TestPlace(unittest.TestCase):
	def action(self, acts, state="Draft", on=True):
		with patch.object(F, "workflow_on", return_value=on), patch("frappe.model.workflow.get_transitions", return_value=[{"action": a} for a in acts]):
			return F.place_action(draft(state))

	def test_approve_when_allowed(self):
		self.assertEqual(self.action(["Send for Approval", "Approve"]), "Approve")

	def test_else_send_for_approval(self):
		self.assertEqual(self.action(["Send for Approval"]), "Send for Approval")

	def test_not_from_another_state(self):
		self.assertIsNone(self.action(["Approve"], state="Pending Approval"))

	def test_no_workflow(self):
		self.assertIsNone(self.action(["Approve"], on=False))

	def test_waiting_order_is_read_only(self):
		doc = frappe._dict(docstatus=0, workflow_state="Pending Approval", items=[], meta=frappe._dict(has_field=lambda f: False))
		doc.get = lambda k, d=None: doc[k] if k in doc else d
		self.assertTrue(F.DEF.complex(doc))


class TestOrder(unittest.TestCase):
	def test_only_my_branches(self):
		adv = frappe._dict(advice_type="Purchase", status="Open", warehouse="Kumasi Retail", item="X", item_name="X", supplier="S")
		with patch.object(P, "_may_decide", return_value=True), patch.object(P, "_mine", return_value=["Adenta Retail"]), patch.object(
			P.frappe, "get_doc", return_value=adv
		), self.assertRaises(frappe.PermissionError):
			P.order(["ADV-1"])

	def test_one_supplier(self):
		rows = iter([
			frappe._dict(advice_type="Purchase", status="Open", warehouse="W", item="A", item_name="A", supplier="S1"),
			frappe._dict(advice_type="Purchase", status="Open", warehouse="W", item="B", item_name="B", supplier="S2"),
		])
		with patch.object(P, "_may_decide", return_value=True), patch.object(P, "_mine", return_value=["W"]), patch.object(
			P.frappe, "get_doc", side_effect=lambda *a: next(rows)
		), self.assertRaises(frappe.ValidationError):
			P.order(["ADV-1", "ADV-2"])

	def test_deciders_only(self):
		with patch.object(P, "_may_decide", return_value=False), self.assertRaises(frappe.PermissionError):
			P.order(["ADV-1"])
