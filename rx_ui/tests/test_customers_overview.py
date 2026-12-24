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

	def test_search_a_page_at_a_time(self):
		"""What's typed finds customers a page at a time (the list asks one more than it shows)."""
		first = C.search("test", start=0, limit=3)
		second = C.search("test", start=3, limit=3)
		self.assertLessEqual(len(first), 3)
		self.assertFalse({r.name for r in first} & {r.name for r in second})
		self.assertEqual(len(C.search("test", limit=500)), min(50, len(C.search("test", limit=50))))  # capped at 50
		self.assertLessEqual(len(C.search("")), 20)

	def test_suppliers_search_a_page_at_a_time(self):
		from rx_ui.api import suppliers as S

		a, b = S.search("a", start=0, limit=2), S.search("a", start=2, limit=2)
		self.assertFalse({r.name for r in a} & {r.name for r in b})
