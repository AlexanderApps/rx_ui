"""rx_ui as the default view (rx_ui.landing) and My account (rx_ui.api.account).
bench --site <test-site> run-tests --module rx_ui.tests.test_landing
"""

import unittest
from unittest.mock import patch

import frappe

from rx_ui import landing as L
from rx_ui.api import account as A


class TestWhoLands(unittest.TestCase):
	def lands(self, roles=(), user_type="System User", conf=1, user="x@y.z"):
		with patch.object(L.frappe, "get_roles", return_value=list(roles)), patch.object(
			L.frappe, "get_cached_value", return_value=user_type
		), patch.dict(L.frappe.conf, {"rx_ui_default": conf}):
			return L.lands_in_rx(user)

	def test_staff_land_in_rx(self):
		self.assertTrue(self.lands(["Pharmacist"]))

	def test_power_users_keep_the_desk(self):
		self.assertFalse(self.lands(["Pharmacist", "Rx Power User"]))
		self.assertFalse(self.lands(["System Manager"]))
		self.assertFalse(self.lands(user="Administrator"))

	def test_site_can_turn_it_off(self):
		self.assertFalse(self.lands(["Pharmacist"], conf=0))

	def test_not_for_website_users_or_guests(self):
		self.assertFalse(self.lands(["Customer"], user_type="Website User"))
		self.assertFalse(self.lands(user="Guest"))


class TestFrontDoor(unittest.TestCase):
	def visit(self, path, lands=True, method="GET", form=None):
		req = type("R", (), {"path": path, "method": method})()
		with patch.object(L.frappe.local, "request", req, create=True), patch.object(L, "lands_in_rx", return_value=lands), patch.object(
			L.frappe, "form_dict", frappe._dict(form or {})
		):
			try:
				L.update_website_context({})
			except frappe.Redirect as e:
				return frappe.flags.redirect_location, e.http_status_code
		return None

	def test_front_doors_go_to_rx_temporarily(self):
		for p in ("/", "/desk", "/app"):
			self.assertEqual(self.visit(p), ("/rx", 302), p)

	def test_desk_pages_stay(self):
		self.assertIsNone(self.visit("/desk/sales-invoice/SINV-1"))
		self.assertIsNone(self.visit("/desk/rx-home"))

	def test_escape_hatch_and_power_users(self):
		self.assertIsNone(self.visit("/desk", form={"desk": "1"}))
		self.assertIsNone(self.visit("/desk", lands=False))
		self.assertIsNone(self.visit("/desk", method="POST"))


class TestPassword(unittest.TestCase):
	def test_wrong_current_is_a_plain_error_not_a_sign_out(self):
		frappe.set_user("pa@rxtest.com" if frappe.db.exists("User", "pa@rxtest.com") else "Administrator")
		try:
			with patch("frappe.utils.password.check_password", side_effect=frappe.AuthenticationError):
				with self.assertRaises(frappe.ValidationError) as e:
					A.change_password("nope", "An0ther#Strong-2026")
				self.assertNotIsInstance(e.exception, frappe.AuthenticationError)
		finally:
			frappe.set_user("Administrator")
