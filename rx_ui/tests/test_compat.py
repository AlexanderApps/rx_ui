"""rx_ui.compat: required apps, versions and ui_api contracts are checked at migrate and boot."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from rx_ui import compat, hooks

ALL = ["frappe", "erpnext", "rx_setup", "rx_stock", "rx_care", "rx_delivery", "rx_ui"]


class TestCompat(IntegrationTestCase):
	def test_required_apps_declared(self):
		for app in compat.REQUIRED:
			self.assertIn(app, hooks.required_apps)
		for app in compat.OPTIONAL:
			self.assertNotIn(app, hooks.required_apps)
		self.assertEqual(hooks.before_migrate, "rx_ui.compat.before_migrate")

	def test_this_bench_fits(self):
		# the apps on this bench are the ones this Rx UI was written for
		self.assertEqual(compat.problems(ALL), [])
		compat.before_migrate()

	def test_contracts_match_the_apps(self):
		for app, (need, contract) in {**compat.REQUIRED, **compat.OPTIONAL}.items():
			self.assertEqual(compat._contract(app), contract, app)
			self.assertFalse(compat._older(compat._version(app), need), app)

	def test_too_old(self):
		with patch.object(compat, "_version", side_effect=lambda a: "0.1.0" if a == "rx_stock" else "9.0.0"):
			found = compat.problems(ALL)
		self.assertEqual(len(found), 1)
		self.assertIn("Rx Stock is 0.1.0", found[0])
		self.assertIn("Update rx_stock", found[0])

	def test_other_contract(self):
		with patch.object(compat, "_contract", side_effect=lambda a: 2 if a == "rx_setup" else 1):
			found = compat.problems(ALL)
		self.assertEqual(len(found), 1)
		self.assertIn("contract 2", found[0])
		self.assertIn("Update rx_ui", found[0])

	def test_missing_required_and_optional(self):
		found = compat.problems(["frappe", "erpnext", "rx_setup", "rx_ui"])
		self.assertEqual(len(found), 1)
		self.assertIn("rx_stock", found[0])
		self.assertIn("not installed", found[0])

	def test_migrate_stops_and_can_be_skipped(self):
		with patch.object(compat, "problems", return_value=["Rx Stock is 0.1.0; ..."]):
			with self.assertRaises(frappe.ValidationError) as e:
				compat.before_migrate()
			self.assertIn("Rx Stock is 0.1.0", str(e.exception))
			with patch.dict("os.environ", {"RX_UI_SKIP_COMPAT": "1"}):
				compat.before_migrate()

	def test_boot_bar_admins_only(self):
		with patch.object(compat, "problems", return_value=["x"]):
			self.assertEqual(compat.for_boot("Administrator"), ["x"])
			with patch.object(frappe, "get_roles", return_value=["Sales User"]):
				self.assertIsNone(compat.for_boot("someone@example.com"))
		self.assertIsNone(compat.for_boot("Administrator"))  # nothing wrong: no bar
