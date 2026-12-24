"""Screens switched off (rx_ui.api.boot: "disabled" on an action, or on a simple form's
Definition): offered nowhere, unless the site shows them all (rx_ui_show_disabled).
bench --site <test-site> run-tests --module rx_ui.tests.test_disabled
"""

import unittest
from unittest.mock import patch

import frappe

from rx_ui.api import boot
from rx_ui.forms import REGISTRY


class TestDisabled(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def keys(self):
		return {a["key"] for a in boot.actions("Administrator")}

	def test_item_names_off(self):
		self.assertIn("item-names", boot.disabled())
		self.assertNotIn("item-names", self.keys())
		with patch.dict(frappe.conf, {"rx_ui_show_disabled": 1}):
			self.assertEqual(boot.disabled(), set())
			self.assertIn("item-names", self.keys())

	def test_a_form_can_be_off(self):
		d = REGISTRY["sales_order"]
		self.assertIn("f/sales_order", self.keys())
		with patch.object(type(d), "disabled", True):
			self.assertNotIn("f/sales_order", self.keys())
			self.assertIn("f/sales_order", boot.disabled())

	def test_nothing_else_off(self):
		self.assertEqual(boot.disabled(), {"item-names"})
