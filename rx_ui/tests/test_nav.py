"""Sidebar pins and the working branch (rx_ui.api.nav).
bench --site <test-site> run-tests --module rx_ui.tests.test_nav
"""

import json
import unittest
from unittest.mock import patch

from rx_ui.api import nav

ALLOWED = ["link/pos", "customers", "lookup", "transfers", "receive", "count", "write-off", "pay-in", "pay-out", "f/expense"]


class TestDefaultPins(unittest.TestCase):
	def pins(self, roles, allowed=ALLOWED):
		with patch.object(nav.frappe, "get_roles", return_value=roles):
			return nav.default_pins(allowed, "x")

	def test_accounts_staff_get_the_money_screens(self):
		self.assertEqual(self.pins(["Accounts User"])[:3], ["pay-in", "pay-out", "f/expense"])

	def test_everyone_else_the_counter_and_stock(self):
		self.assertEqual(self.pins(["Sales User"]), ["customers", "lookup", "transfers", "receive", "count"])

	def test_only_what_they_can_use_filled_from_the_rest_never_links(self):
		got = self.pins(["Sales User"], ["link/pos", "customers", "write-off"])
		self.assertEqual(got, ["customers", "write-off"])


class TestSavedPins(unittest.TestCase):
	def test_saved_kept_in_order_dropping_what_they_lost(self):
		with patch.object(nav.frappe.defaults, "get_user_default", return_value=json.dumps(["count", "gone", "customers"])):
			self.assertEqual(nav.pins(ALLOWED, "x"), ["count", "customers"])

	def test_none_saved_means_the_default(self):
		with patch.object(nav.frappe.defaults, "get_user_default", return_value=None), patch.object(nav.frappe, "get_roles", return_value=[]):
			self.assertEqual(nav.pins(ALLOWED, "x")[0], "customers")

	def test_an_empty_list_is_a_choice(self):
		with patch.object(nav.frappe.defaults, "get_user_default", return_value="[]"), patch.object(nav.frappe, "get_roles", return_value=[]):
			# "[]" is saved (the string is set): they unpinned everything, so nothing comes back
			self.assertEqual(nav.pins(ALLOWED, "x"), [])


class TestBranch(unittest.TestCase):
	def test_a_chosen_branch_no_longer_theirs_is_ignored(self):
		with patch.object(nav.frappe.defaults, "get_user_default", return_value="Kumasi"), patch.object(nav, "branch_choices", return_value=["Adenta"]):
			self.assertIsNone(nav.chosen_branch())
		with patch.object(nav.frappe.defaults, "get_user_default", return_value="Adenta"), patch.object(nav, "branch_choices", return_value=["Adenta"]):
			self.assertEqual(nav.chosen_branch(), "Adenta")
