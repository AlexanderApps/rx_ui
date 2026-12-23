"""Workspaces (rx_ui.workspaces): every screen has one, two for the shared ones, where a
new person starts.
bench --site <test-site> run-tests --module rx_ui.tests.test_workspaces
"""

import unittest
from unittest.mock import patch

import frappe

from rx_ui import workspaces as W
from rx_ui.api.boot import ACTIONS
from rx_ui.forms import REGISTRY


class TestSpaces(unittest.TestCase):
	def test_every_screen_has_a_workspace(self):
		screens = [{"key": a["key"], "section": a["section"]} for a in ACTIONS] + [{"key": f"f/{d.key}", "section": d.section} for d in REGISTRY.values() if d.listed]
		for a in screens:
			self.assertIn(a["section"], W.SECTIONS, a["key"])
			self.assertTrue(W.spaces_of(a), a["key"])

	def test_shared_screens(self):
		self.assertEqual(W.spaces_of({"key": "receive", "section": "Buy"}), ["buy", "stock"])
		self.assertEqual(W.spaces_of({"key": "pay-in", "section": "Accounts"}), ["manage", "sell"])

	def test_apps_have_none(self):
		self.assertEqual(W.spaces_of({"key": "link/pos", "section": "Sell", "url": "/pos"}), [])

	def test_only_workspaces_with_screens(self):
		got = W.available([{"spaces": ["sell"]}, {"spaces": ["stock", "buy"]}])
		self.assertEqual([w["key"] for w in got], ["sell", "stock", "buy"])


class TestSidebar(unittest.TestCase):
	def test_new_item_not_in_the_sidebar(self):
		from rx_ui.api import boot

		with patch.object(boot, "_allowed", return_value=True), patch.object(boot, "links", return_value=[]):
			acts = {a["key"]: a for a in boot.actions("Administrator")}
		self.assertIs(acts["new-item"].get("sidebar"), False)  # Find an action, Home, the Items list
		self.assertNotIn("sidebar", acts["lookup"])
		for k in ("couriers", "transfer-register", "f/material_request", "offline", "cheques", "branches", "payment-methods", "insurers", "generics", "shelves", "item-names", "bundles"):
			self.assertIs(acts[k].get("sidebar"), False, k)
		self.assertNotIn("sidebar", acts["vitals"])  # kept

	def test_hidden_screens_count_on_their_host(self):
		from rx_ui.api import boot

		counts = {"rx_ui.api.offline.badge": 2, "rx_ui.api.shifts.badge": 1, "rx_ui.api.cheques.badge": 3}
		with patch.object(boot, "_allowed", return_value=True), patch.object(boot.frappe, "get_attr", side_effect=lambda path: lambda u: counts.get(path, 0)):
			b = boot.badges("Administrator")
		self.assertEqual((b["offline"], b["shifts"], b["cheques"], b["pay-in"]), (2, 3, 3, 3))


class TestStart(unittest.TestCase):
	def test_roles_point_the_way(self):
		with patch.object(W.frappe, "get_roles", return_value=["Sales Manager", "Rx Care Pharmacist"]):
			self.assertEqual(W.start("u", ["sell", "stock", "manage"]), "manage")
			self.assertEqual(W.start("u", ["sell", "stock"]), "sell")
		with patch.object(W.frappe, "get_roles", return_value=["Stock User"]):
			self.assertEqual(W.start("u", ["sell", "stock"]), "stock")
		with patch.object(W.frappe, "get_roles", return_value=["Guest"]):
			self.assertEqual(W.start("u", ["buy", "stock"]), "buy")
		self.assertIsNone(W.start("u", []))

	def test_unknown_refused(self):
		with self.assertRaises(frappe.ValidationError):
			W.set_workspace("nowhere")


class TestRoutes(unittest.TestCase):
	def test_every_screen_has_a_page(self):
		"""The sidebar and Home open /rx/<key>: each screen needs that route (else the app's
		catch-all sends people Home)."""
		import os
		import re

		router = os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "src", "router.js")
		if not os.path.exists(router):
			self.skipTest("no frontend source here")
		paths = set(re.findall(r'(?:path|alias): "([^"]+)"', open(router).read()))
		for a in ACTIONS:
			self.assertIn("/" + a["key"], paths, a["key"])
