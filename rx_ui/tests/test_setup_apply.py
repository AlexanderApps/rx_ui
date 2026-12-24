"""Settings → Advanced → Preview & Apply (rx_ui.api.setup_apply): who may, the plan's shape, the
state polled while it runs, and never a password.
bench --site <test-site> run-tests --module rx_ui.tests.test_setup_apply
"""

import unittest
from unittest.mock import patch

import frappe

from rx_ui.api import settings as S
from rx_ui.api import setup_apply as A

OWNER = "rxui-apply-owner@example.com"
CLERK = "rxui-apply-clerk@example.com"


def _user(email, roles):
	if not frappe.db.exists("User", email):
		frappe.get_doc({"doctype": "User", "email": email, "first_name": "QA", "send_welcome_email": 0}).insert(ignore_permissions=True)
	u = frappe.get_doc("User", email)
	u.set("roles", [{"role": r} for r in roles])
	u.save(ignore_permissions=True)
	return email


class TestSetupApply(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_who_may(self):
		self.assertTrue(A.can_apply())
		self.assertTrue(S.index()["can_apply"])
		# the owner (Rx Setup Manager) applies, though the platform sections aren't theirs
		frappe.set_user(_user(OWNER, ["Rx Setup Manager"]))
		self.assertTrue(A.can_apply())
		got = S.index()
		self.assertTrue(got["can_apply"])
		self.assertFalse([g for g in got["groups"] if g["advanced"]])
		frappe.set_user("Administrator")
		frappe.set_user(_user(CLERK, ["Stock User"]))
		self.assertFalse(A.can_apply())
		for fn in (A.preview, A.apply, A.state):
			with self.assertRaises(frappe.PermissionError):
				fn()

	def test_preview(self):
		r = A.preview()
		self.assertEqual(set(r), {"ok", "summary", "counts", "problems", "error", "steps"})
		self.assertTrue(r["steps"])
		self.assertTrue(all(s["title"] and s["actions"] for s in r["steps"]))
		self.assertTrue({"create", "update", "remove", "ok"} <= set(r["counts"]))

	def test_state_never_a_password(self):
		with patch("rx_setup.ui_api.api.credentials_waiting", return_value=2):
			st = A.state()
		self.assertEqual(st["passwords_waiting"], 2)
		self.assertIn("running", st)
		self.assertIsInstance(st["progress"], list)
		self.assertNotIn("password\"", frappe.as_json(st).replace("passwords_waiting", ""))
		self.assertFalse(any("take_credentials" in str(v) for v in st.values()))

	def test_apply_queues_through_rx_setup(self):
		with patch("rx_setup.ui_api.api.apply", return_value={"queued": True}) as start:
			self.assertEqual(A.apply(), {"queued": True})
		start.assert_called_once_with()

	def test_endpoints_callable_from_the_page(self):
		for fn in (A.preview, A.apply, A.state):
			self.assertIn(fn, frappe.whitelisted, f"{fn.__name__} isn't callable from the page")
		self.assertNotIn(A.can_apply, frappe.whitelisted)
		self.assertEqual(frappe.allowed_http_methods_for_whitelisted_func.get(A.apply), ["POST"])

	def test_no_password_fetched_anywhere(self):
		import os

		root = frappe.get_app_path("rx_ui")
		front = os.path.join(os.path.dirname(root), "frontend", "src")
		for path in (os.path.join(root, "api", "setup_apply.py"), os.path.join(front, "components", "settings", "ApplyPanel.vue")):
			code = open(path, encoding="utf-8").read()
			self.assertNotIn("take_credentials", code, path)
