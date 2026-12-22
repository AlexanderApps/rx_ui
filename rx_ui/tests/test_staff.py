"""Staff (rx_ui.api.staff), on rx_setup's Rx Staff and its Rx Setup User rules.
bench --site <test-site> run-tests --module rx_ui.tests.test_staff
"""

import json
import unittest
from unittest.mock import patch

import frappe

from rx_ui.api import staff as S


def _template():
	return next(t for t in frappe.get_all("Rx Role Template", fields=["name", "needs_branch"]) if t.name not in ("Owner", "RxPharm Admin"))


def _branch():
	return frappe.get_all("Rx Branch", {"status": ("!=", "Closed")}, pluck="name", limit=1)[0]


class TestStaff(unittest.TestCase):
	def setUp(self):
		self.apply = patch("rx_setup.ui_api.api.apply", return_value={"queued": True}).start()

	def tearDown(self):
		patch.stopall()
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _new(self, email="_rxui.staff@example.com"):
		return S.save(json.dumps({"email": email, "full_name": "RxUI Staff", "role": _template().name, "branches": [_branch()]}))

	def test_add_applies_that_person(self):
		r = self._new(" _RxUI.Staff@Example.com ")
		self.assertEqual(r["name"], "_rxui.staff@example.com")
		self.apply.assert_called_once_with(staff="_rxui.staff@example.com")
		self.assertEqual([b.branch for b in frappe.get_doc("Rx Staff", r["name"]).branches], [_branch()])

	def test_twice_refused(self):
		self._new()
		with self.assertRaises(frappe.ValidationError):
			self._new()

	def test_other_roles_skip_the_main_one(self):
		t = _template().name
		r = S.save(json.dumps({"email": "_rxui.two@example.com", "full_name": "Two", "role": t, "branches": [_branch()], "additional_roles": [t]}))
		self.assertEqual(frappe.get_doc("Rx Staff", r["name"]).additional_roles, [])

	def test_turn_off_applies(self):
		r = self._new()
		S.set_enabled(r["name"], 0)
		self.assertEqual(frappe.db.get_value("Rx Staff", r["name"], "enabled"), 0)
		self.apply.assert_called_with(staff=r["name"])

	def test_link_needs_a_login(self):
		r = self._new()
		with self.assertRaises(frappe.ValidationError):
			S.sign_in_link(r["name"])

	def test_no_link_for_someone_who_signed_in(self):
		r = self._new()
		frappe.get_doc({"doctype": "User", "email": r["name"], "first_name": "RxUI", "send_welcome_email": 0}).insert(ignore_permissions=True)
		frappe.db.set_value("Rx Staff", r["name"], "user", r["name"])
		self.assertIn("update-password", S.sign_in_link(r["name"])["link"])
		frappe.db.set_value("User", r["name"], "last_login", "2026-01-01 10:00:00")
		with self.assertRaises(frappe.ValidationError):
			S.sign_in_link(r["name"])

	def test_no_email_account_no_send(self):
		r = self._new()
		frappe.get_doc({"doctype": "User", "email": r["name"], "first_name": "RxUI", "send_welcome_email": 0}).insert(ignore_permissions=True)
		frappe.db.set_value("Rx Staff", r["name"], "user", r["name"])
		with patch.object(S, "_can_email", return_value=False):
			with self.assertRaises(frappe.ValidationError):
				S.sign_in_link(r["name"], 1)
