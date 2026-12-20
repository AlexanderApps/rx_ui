"""Transfer register screen (rx_ui.api.transfer_report on rx_setup.transfer_register).
bench --site <test-site> run-tests --module rx_ui.tests.test_transfer_report
"""

import unittest

import frappe

from rx_ui.api import transfer_report as TRR


class TestTransferReport(unittest.TestCase):
	def setUp(self):
		if not TRR.can_use("Administrator"):
			self.skipTest("no rx_setup Transfer Register")

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_first_load_has_branches(self):
		d = TRR.get({"from_date": "2026-01-01"}, first=1)
		self.assertIn("branches", d)
		self.assertIn("summary", d)
		self.assertNotIn("branches", TRR.get({"from_date": "2026-01-01"}))

	def test_branch_staff_see_their_branches(self):
		if not frappe.db.exists("User", "pa@rxtest.com"):
			self.skipTest("no branch user")
		frappe.set_user("pa@rxtest.com")
		if not TRR.can_use():
			self.skipTest("pa can't open the report")
		from rx_setup import scope

		mine = set(scope.branches() or [])
		d = TRR.get({"from_date": "2026-01-01"}, first=1)
		self.assertTrue({b["value"] for b in d["branches"]} <= mine)
		for t in d["transfers"]:
			self.assertTrue(t["from_branch"] in mine or t["to_branch"] in mine)

	def test_no_report_role_no_screen(self):
		self.assertFalse(TRR.can_use("Guest"))
