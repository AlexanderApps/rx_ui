"""Stock health (rx_ui.api.health): which branch, and the badges.
bench --site <test-site> run-tests --module rx_ui.tests.test_health
"""

import unittest
from unittest.mock import patch

import frappe

from rx_ui.api import health as H

BRANCHES = {"Adenta": {"Adenta Retail"}, "Kumasi": {"Kumasi Retail"}}


class TestPick(unittest.TestCase):
	def pick(self, branch=None, mine="Kumasi", bs=BRANCHES):
		with patch.object(H, "_branches", return_value=bs), patch.object(H.scope, "my_branch", return_value=mine):
			return H._pick(branch)

	def test_working_branch_first(self):
		self.assertEqual(self.pick()[0], "Kumasi")

	def test_else_the_first(self):
		self.assertEqual(self.pick(mine="Tema")[0], "Adenta")

	def test_not_mine(self):
		with self.assertRaises(frappe.PermissionError):
			self.pick("Tema")

	def test_no_branch(self):
		with self.assertRaises(frappe.PermissionError):
			self.pick(bs={})


class TestBadges(unittest.TestCase):
	def counts(self, c):
		return patch.object(H, "_counts", return_value=c)

	def test_out_and_expired_red(self):
		with self.counts(("Adenta", 2, 5, 1)):
			self.assertEqual(H.badge(), 3)
			b = H.home_badge()
			self.assertEqual((b["count"], b["tone"]), (3, "red"))

	def test_only_low_amber(self):
		with self.counts(("Adenta", 0, 4, 0)):
			self.assertEqual(H.badge(), 0)
			self.assertEqual(H.home_badge()["tone"], "amber")

	def test_nothing(self):
		with self.counts(None):
			self.assertEqual(H.badge(), 0)
			self.assertIsNone(H.home_badge())
