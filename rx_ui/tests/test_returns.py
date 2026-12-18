"""Returns to account (rx_ui.api.returns): which sales may be returned here.
bench --site <test-site> run-tests --module rx_ui.tests.test_returns
"""

import unittest
from unittest.mock import patch

import frappe
from frappe.utils import add_days, nowdate

from rx_ui.api import returns as R


def sale(**kw):
	d = frappe._dict(
		docstatus=1, is_return=0, customer="Ama", update_stock=1, pos_profile=None, posting_date=nowdate(), rx_insurer=None,
		items=[frappe._dict(warehouse="Shelf - X")],
	)
	d.update(kw)
	return d


class TestWhyNot(unittest.TestCase):
	def setUp(self):
		self.p = [patch("rx_ui.api.customers.walk_in", return_value="Walk-in"), patch.object(R, "_mine", return_value=True)]
		for x in self.p:
			x.start()

	def tearDown(self):
		for x in self.p:
			x.stop()

	def test_ok(self):
		self.assertIsNone(R.why_not(sale()))

	def test_walk_in_goes_to_the_till(self):
		self.assertIn("till", R.why_not(sale(customer="Walk-in")))

	def test_insurer_in_desk(self):
		self.assertIn("desk", R.why_not(sale(rx_insurer="NHIS")))

	def test_no_stock_moved(self):
		self.assertIn("desk", R.why_not(sale(update_stock=0)))

	def test_return_and_draft(self):
		self.assertTrue(R.why_not(sale(is_return=1)))
		self.assertTrue(R.why_not(sale(docstatus=0)))

	def test_return_period(self):
		with patch.object(R.frappe.db, "get_value", return_value=7):
			self.assertIsNone(R.why_not(sale(pos_profile="P", posting_date=add_days(nowdate(), -7))))
			self.assertIn("7 days", R.why_not(sale(pos_profile="P", posting_date=add_days(nowdate(), -8))))

	def test_other_branch(self):
		with patch.object(R, "_mine", return_value=False):
			self.assertIn("another branch", R.why_not(sale()))
