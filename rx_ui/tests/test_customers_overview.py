"""Customers beside the search (a computer): who owes the most, who was served lately.
bench --site <test-site> run-tests --module rx_ui.tests.test_customers_overview
"""

import unittest

import frappe

from rx_ui.api import customers as C


class TestCustomersOverview(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_shape(self):
		o = C.overview()
		self.assertEqual(set(o), {"owing", "recent", "currency"})
		self.assertLessEqual(len(o["owing"]), 6)
		self.assertLessEqual(len(o["recent"]), 6)
		owed = [r["owing"] for r in o["owing"]]
		self.assertEqual(owed, sorted(owed, reverse=True))
		self.assertTrue(all(r["owing"] > 0 for r in o["owing"]))
		w = C.walk_in()
		self.assertNotIn(w, {r["name"] for r in o["owing"] + o["recent"]} - {None})
		self.assertEqual(len({r["name"] for r in o["recent"]}), len(o["recent"]))  # each customer once

	def test_callable_and_guarded(self):
		self.assertIn(C.overview, frappe.whitelisted)
		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			C.overview()
