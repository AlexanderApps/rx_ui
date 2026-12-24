"""RxPharmily in RxPharm Plus shows only when rx_pharmily is installed, switched on in Rx Setup
Settings → Features and connected, to someone it lets do something.
bench --site <test-site> run-tests --module rx_ui.tests.test_rxpharmily
"""

import unittest
from unittest.mock import patch

import frappe

from rx_ui.api import rxpharmily as R

SHOWN = {"connected": True, "facility": "Adenta", "answer": True, "ask": False, "rfqs": False, "show": True, "fillable": 3, "answered": 0}


@unittest.skipUnless("rx_pharmily" in frappe.get_installed_apps(), "rx_pharmily not installed")
class TestRxPharmilyGate(unittest.TestCase):
	def test_switched_off_in_rx_setup(self):
		with patch("rx_setup.ui_api.features.enabled", return_value=False), patch("rx_pharmily.ui_api.state", return_value=SHOWN):
			self.assertFalse(R.can_use())
			self.assertEqual(R.badge(), 0)

	def test_not_connected(self):
		off = {**SHOWN, "connected": False, "answer": False, "show": False, "fillable": 0}
		with patch("rx_setup.ui_api.features.enabled", return_value=True), patch("rx_pharmily.ui_api.state", return_value=off):
			self.assertFalse(R.can_use())

	def test_on_and_connected(self):
		with patch("rx_setup.ui_api.features.enabled", return_value=True), patch("rx_pharmily.ui_api.state", return_value=SHOWN):
			self.assertTrue(R.can_use())
			self.assertEqual(R.badge(), 3)

	def test_state_failing_hides_it(self):
		with patch("rx_setup.ui_api.features.enabled", return_value=True), patch("rx_pharmily.ui_api.state", side_effect=RuntimeError("x")):
			self.assertFalse(R.can_use())

	def test_real_site_not_connected_is_hidden(self):
		frappe.set_user("Administrator")
		if frappe.db.get_single_value("RxPharmily Settings", "status") != "Connected":
			self.assertFalse(R.can_use())
