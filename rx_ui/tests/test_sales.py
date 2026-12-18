"""Today's sales (rx_ui.api.sales): who sees what, which branch, which day.
bench --site <test-site> run-tests --module rx_ui.tests.test_sales
"""

import unittest
from unittest.mock import patch

import frappe
from frappe.utils import add_days, nowdate

from rx_ui.api import sales as S


class TestDay(unittest.TestCase):
	def day(self, sc="branch", choices=("Adenta", "Kumasi"), here="Kumasi", **kw):
		seen = {}

		def ctx(scope, branch, d):
			seen.update(scope=scope, branch=branch, day=str(d))
			raise StopIteration  # the sums aren't under test here

		with patch.object(S, "my_scope", return_value=sc), patch.object(S, "_choices", return_value=list(choices)), patch.object(
			S.rx_scope, "my_branch", return_value=here
		), patch.object(S, "_ctx", side_effect=ctx):
			try:
				S.day(**kw)
			except StopIteration:
				pass
		return seen

	def test_no_access(self):
		with patch.object(S, "my_scope", return_value=None), self.assertRaises(frappe.PermissionError):
			S.day()

	def test_working_branch_first(self):
		self.assertEqual(self.day()["branch"], "Kumasi")

	def test_all_my_branches_when_not_working_at_one(self):
		self.assertIsNone(self.day(here="Tema")["branch"])

	def test_one_branch_is_that_branch(self):
		self.assertEqual(self.day(choices=("Adenta",), here=None)["branch"], "Adenta")

	def test_not_my_branch(self):
		with self.assertRaises(frappe.PermissionError):
			self.day(branch="Tema")

	def test_owner_sees_all_by_default(self):
		self.assertIsNone(self.day(sc="all", here=None)["branch"])

	def test_no_future_days(self):
		self.assertEqual(self.day(date=add_days(nowdate(), 3))["day"], nowdate())

	def test_a_past_day(self):
		d = add_days(nowdate(), -2)
		self.assertEqual(self.day(date=d)["day"], d)


class TestChoices(unittest.TestCase):
	def test_sellers_pick_no_branch(self):
		self.assertEqual(S._choices("mine"), [])
