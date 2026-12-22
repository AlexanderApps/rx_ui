"""To do and Find open rx_ui's own screen for an Rx Home tile when there is one.
bench --site <test-site> run-tests --module rx_ui.tests.test_nav_links
"""

import unittest
from unittest.mock import patch

import frappe

from rx_ui.api import nav as N


class TestTileRoutes(unittest.TestCase):
	def test_actions_home_and_extra(self):
		r = N._tile_routes()
		self.assertEqual(r["deliveries"], ("deliveries", "/deliveries"))
		self.assertEqual(r["expiry_risk"], ("advice", "/advice?tab=expiry"))
		self.assertEqual(r["items"], ("lookup", "/items"))

	def test_only_when_allowed(self):
		here = N._Here("Administrator")
		with patch("rx_ui.api.boot._allowed", return_value=False):
			self.assertIsNone(here.route("deliveries", N._tile_routes()))
		here = N._Here("Administrator")
		with patch("rx_ui.api.boot._allowed", return_value=True):
			self.assertEqual(here.route("deliveries", N._tile_routes())[1], "/deliveries")
		self.assertIsNone(here.route("_no_such_tile", N._tile_routes()))


class TestTodo(unittest.TestCase):
	def _tiles(self, tiles, badges):
		return patch("rx_setup.ui_api.home_page.visible", return_value=tiles), patch("rx_setup.ui_api.home_page.get_badges", return_value=badges)

	def test_desk_tile_opens_here_with_the_screens_count(self):
		if "rx_setup" not in frappe.get_installed_apps():
			self.skipTest("no rx_setup")
		tiles = [
			{"key": "deliveries", "label": "Deliveries", "kind": "route", "target": "rx-dispatch", "section": "Sell"},
			{"key": "users", "label": "Users", "kind": "list", "target": "User", "section": "Manage"},
		]
		v, b = self._tiles(tiles, {"deliveries": {"count": 9}, "users": {"count": 2}})
		with v, b, patch("rx_ui.api.boot._allowed", return_value=True), patch("rx_ui.api.deliveries.badge", return_value=4):
			out = {i["key"]: i for i in N._rx_home("Administrator")}
		self.assertEqual(out["home/deliveries"]["to"], "/deliveries")
		self.assertEqual(out["home/deliveries"]["count"], 4)
		self.assertNotIn("url", out["home/deliveries"])
		self.assertEqual(out["home/users"]["url"], "/app/user")

	def test_stays_in_the_desk_without_the_screen(self):
		if "rx_setup" not in frappe.get_installed_apps():
			self.skipTest("no rx_setup")
		tiles = [{"key": "deliveries", "label": "Deliveries", "kind": "route", "target": "rx-dispatch", "section": "Sell"}]
		v, b = self._tiles(tiles, {"deliveries": {"count": 9}})
		with v, b, patch("rx_ui.api.boot._allowed", return_value=False):
			out = N._rx_home("Administrator")
		self.assertEqual(out[0]["url"], "/app/rx-dispatch")


class TestDocLinks(unittest.TestCase):
	def test_more_documents_here(self):
		self.assertEqual(N.doc_link("Rx Customer Request", "CR-1"), {"to": "/requests/CR-1"})
		self.assertEqual(N.doc_link("Rx Delivery", "RXD-1"), {"url": "/desk/rx-delivery/RXD-1"})
