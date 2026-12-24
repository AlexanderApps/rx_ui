"""My account (rx_ui.api.account.get): the person's own staff record is shown read-only in
Settings → Profile: role, other roles, branches. Not on the staff list: no staff part.
bench --site <test-site> run-tests --module rx_ui.tests.test_account
"""

import unittest

import frappe

from rx_ui.api import account


class TestAccount(unittest.TestCase):
	def tearDown(self):
		frappe.set_user("Administrator")

	def test_staff_record_shown(self):
		s = frappe.get_all("Rx Staff", {"enabled": 1, "user": ("is", "set")}, ["name", "user", "role", "all_branches"], limit=1)
		if not s:
			self.skipTest("no staff")
		frappe.set_user(s[0].user)
		got = account.get()["staff"]
		self.assertEqual(got["role"], s[0].role)
		self.assertEqual(got["all_branches"], bool(s[0].all_branches))
		self.assertEqual(got["other_roles"], frappe.get_all("Rx Staff Role", {"parent": s[0].name}, pluck="role_template", order_by="idx"))
		if not s[0].all_branches:
			self.assertEqual(got["branches"], frappe.get_all("Rx Staff Branch", {"parent": s[0].name, "parenttype": "Rx Staff"}, pluck="branch", order_by="idx"))

	def test_not_on_staff_list(self):
		frappe.set_user("Administrator")
		if frappe.db.exists("Rx Staff", {"user": "Administrator"}):
			self.skipTest("Administrator is on the staff list")
		self.assertIsNone(account.get()["staff"])
