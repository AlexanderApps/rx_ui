"""Approvals (rx_ui.api.approvals): what may be decided, and how.
bench --site <test-site> run-tests --module rx_ui.tests.test_approvals
"""

import unittest
from unittest.mock import patch

import frappe

from rx_ui.api import approvals as A


def order(state="Pending Approval", docstatus=0):
	return frappe._dict(name="PO-1", docstatus=docstatus, workflow_state=state, get=lambda k, d=None: {"workflow_state": state}.get(k, d))


class TestAct(unittest.TestCase):
	def run_act(self, doc, action, reason=None, allowed=("Approve", "Reject")):
		with patch.object(A, "may", return_value=True), patch.object(A.frappe, "get_doc", return_value=doc), patch.object(
			A, "_actions", return_value=list(allowed)
		), patch("frappe.model.workflow.apply_workflow", side_effect=lambda d, a: d):
			return A.act("po", "PO-1", action, reason)

	def test_reject_needs_a_reason(self):
		with self.assertRaises(frappe.ValidationError):
			self.run_act(order(), "Reject", "  ")

	def test_only_pending_orders(self):
		with self.assertRaises(frappe.ValidationError):
			self.run_act(order("Approved", 1), "Approve")

	def test_only_what_the_workflow_allows(self):
		with self.assertRaises(frappe.PermissionError):
			self.run_act(order(), "Approve", allowed=("Reject",))

	def test_unknown_action(self):
		with self.assertRaises(frappe.ValidationError):
			self.run_act(order(), "Revise")

	def test_not_an_approver(self):
		with patch.object(A, "may", return_value=False):
			with self.assertRaises(frappe.PermissionError):
				A.act("po", "PO-1", "Approve")


class TestKinds(unittest.TestCase):
	def test_unknown_kind(self):
		with self.assertRaises(frappe.ValidationError):
			A.order("xx", "X")
