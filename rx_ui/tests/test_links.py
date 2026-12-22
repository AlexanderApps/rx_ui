"""Rx Home tiles brought over as links (rx_ui.api.boot.links).
bench --site <test-site> run-tests --module rx_ui.tests.test_links
"""

import unittest
from unittest.mock import patch

from rx_ui.api import boot

POS = {"key": "pos", "label": "Open POS", "section": "Sell", "icon": "shopping-cart", "kind": "url", "target": "/pos", "new_tab": True}
LABEL = {"key": "rxlabel", "label": "Print label", "section": "Sell", "icon": "tag", "kind": "url", "target": "/rxlabel", "new_tab": True}
OTHER = {"key": "todays_sales", "label": "Today's sales", "section": "Sell", "icon": "receipt", "kind": "list", "target": "Sales Invoice"}


class TestLinks(unittest.TestCase):
	def test_only_listed_tiles_rx_home_shows(self):
		with patch("rx_setup.ui_api.home_page.visible", return_value=[POS, OTHER, LABEL]):
			got = boot.links("x")
		self.assertEqual([l["key"] for l in got], ["link/pos", "link/rxlabel"])
		self.assertEqual(got[1]["url"], "/rxlabel")
		self.assertTrue(got[1]["new_tab"])

	def test_hidden_on_rx_home_hidden_here(self):
		with patch("rx_setup.ui_api.home_page.visible", return_value=[OTHER]):
			self.assertEqual(boot.links("x"), [])

	def test_a_broken_rx_home_never_stops_the_app(self):
		with patch("rx_setup.ui_api.home_page.visible", side_effect=Exception("boom")), patch.object(boot.frappe, "log_error"):
			self.assertEqual(boot.links("x"), [])

	def test_href_by_kind(self):
		self.assertEqual(boot._href({"kind": "list", "target": "Sales Invoice"}), "/app/sales-invoice")
		self.assertEqual(boot._href({"kind": "new", "target": "Payment Entry"}), "/app/payment-entry/new")
		self.assertEqual(boot._href({"kind": "report", "target": "Customer Statement"}), "/app/query-report/Customer%20Statement")
		self.assertEqual(boot._href({"kind": "route", "target": "desktop"}), "/app/desktop")
