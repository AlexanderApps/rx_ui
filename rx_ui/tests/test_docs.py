"""Read-only views (rx_ui.api.docs): which documents, where links open.
bench --site <test-site> run-tests --module rx_ui.tests.test_docs
"""

import unittest

import frappe

from rx_ui.api import docs as D


class TestDocs(unittest.TestCase):
	def test_links_open_here_or_in_the_desk(self):
		self.assertEqual(D.link("Sales Invoice", "SINV-1")["to"], "/doc/sales-invoice/SINV-1")
		self.assertEqual(D.link("Delivery Note", "DN 1")["to"], "/doc/delivery-note/DN%201")  # its own view since 0.49
		self.assertEqual(D.link("Journal Entry", "JV 1")["href"], "/app/journal-entry/JV%201")
		self.assertEqual(D.link("Sales Order", "SO 1")["to"], "/f/sales_order/SO%201")
		self.assertIsNone(D.link("Sales Invoice", None))

	def test_only_the_shown_doctypes(self):
		with self.assertRaises(frappe.ValidationError):
			D.get("Journal Entry", "x")

	def test_slugs_round_trip(self):
		for slug, dt in D.SLUGS.items():
			self.assertEqual(D.DOCTYPES[dt], slug)
			self.assertIn(dt, D.SHAPES)
