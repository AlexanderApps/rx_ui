"""Payments (rx_ui.api.payments): spreading an amount over open invoices, who may.
bench --site <test-site> run-tests --module rx_ui.tests.test_payments
"""

import unittest
from unittest.mock import patch

from rx_ui.api import payments as P


def inv(name, amt):
	return {"name": name, "outstanding_amount": amt}


class TestAllocate(unittest.TestCase):
	def test_oldest_first(self):
		self.assertEqual(P.allocate(60, [inv("a", 35), inv("b", 50)]), [("a", 35), ("b", 25)])

	def test_exact(self):
		self.assertEqual(P.allocate(85, [inv("a", 35), inv("b", 50)]), [("a", 35), ("b", 50)])

	def test_more_than_owed(self):
		self.assertEqual(P.allocate(100, [inv("a", 35)]), [("a", 35)])

	def test_nothing(self):
		self.assertEqual(P.allocate(10, []), [])

	def test_cents(self):
		self.assertEqual(P.allocate(0.3, [inv("a", 0.1), inv("b", 0.2)]), [("a", 0.1), ("b", 0.2)])


class TestWho(unittest.TestCase):
	def test_needs_accounts_role(self):
		with patch.object(P.frappe, "has_permission", return_value=True), patch.object(P.frappe, "get_roles", return_value=["Sales User"]):
			self.assertFalse(P.can_use("x"))
		with patch.object(P.frappe, "has_permission", return_value=True), patch.object(P.frappe, "get_roles", return_value=["Accounts User"]):
			self.assertTrue(P.can_use("x"))

	def test_needs_create(self):
		with patch.object(P.frappe, "has_permission", return_value=False), patch.object(P.frappe, "get_roles", return_value=["Accounts User"]):
			self.assertFalse(P.can_use("x"))
