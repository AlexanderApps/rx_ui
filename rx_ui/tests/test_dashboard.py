"""Overview (rx_ui.api.dashboard on rx_setup.home.dashboard).
bench --site <test-site> run-tests --module rx_ui.tests.test_dashboard
"""

import unittest

import frappe

from rx_ui.api import dashboard as DB


class TestDashboard(unittest.TestCase):
	def tearDown(self):
		frappe.set_user("Administrator")

	def test_owner_gets_sections_and_busy_hours(self):
		if not DB.can_use("Administrator"):
			self.skipTest("dashboard off")
		d = DB.get("30days")
		self.assertTrue(d["enabled"])
		self.assertIn("period_labels", d)
		self.assertIn("busy_hours", d)
		self.assertTrue(any(w["key"] == "sales" for s in d["sections"] for w in s["widgets"]))

	def test_guest_refused(self):
		frappe.set_user("Guest")
		self.assertFalse(DB.can_use())
		with self.assertRaises(frappe.PermissionError):
			DB.get()
