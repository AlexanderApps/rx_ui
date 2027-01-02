"""WeCare (rx_ui.api.wecare), with Rx Care, on a real site (rolled back after each test):
bench --site <test-site> run-tests --module rx_ui.tests.test_wecare
"""

import unittest
from unittest.mock import patch

import frappe
from frappe.utils import add_days, today

from rx_ui.api import wecare as W


@unittest.skipUnless("rx_care" in frappe.get_installed_apps(), "needs Rx Care")
class TestWeCare(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		for dt in ("Rx WeCare Course", "Rx WeCare Follow-up", "Rx WeCare Enrolment"):
			frappe.db.delete(dt)
		group = frappe.db.get_value("Customer Group", {"is_group": 0})
		self.patient = frappe.get_doc({"doctype": "Customer", "customer_name": "RXUI WeCare Patient", "customer_type": "Individual",
			"customer_group": group, "mobile_no": "0244111222"}).insert(ignore_permissions=True).name
		self.scope = patch.object(W.scope, "my_branch", return_value=None)
		self.scope.start()

	def tearDown(self):
		self.scope.stop()
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def enrol(self, **kw):
		return frappe.get_doc({"doctype": "Rx WeCare Enrolment", "patient": self.patient, "consent": 1, "consent_type": "Verbal",
			"conditions": [{"condition": "Hypertension"}], **kw}).insert()

	def test_due_and_upcoming(self):
		e = self.enrol()
		q = W.queue()
		self.assertEqual([(r["name"], r["days"], r["for"], r["kind"], r["phone"]) for r in q["rows"]], [(e.name, 0, "Regular review", "Long-term", "0244111222")])
		self.assertEqual((q["counts"]["Due"], q["overdue"]), (1, 0))
		self.assertEqual(W.queue("Upcoming")["rows"], [])
		self.assertEqual(W.queue(kind="Courses")["rows"], [])
		self.assertEqual(W.badge(), 1)

	def test_a_course_check(self):
		e = self.enrol(conditions=[])
		frappe.get_doc({"doctype": "Rx WeCare Course", "enrolment": e.name, "condition": "Malaria", "start_date": add_days(today(), -1),
			"medicines": [{"medicine": "Artemether/Lumefantrine", "days": 3}]}).insert()
		rows = W.queue()["rows"]
		self.assertEqual([(r["for"], r["kind"]) for r in rows], [("Malaria course: first check", "Courses")])

	def test_pharmacists_only(self):
		frappe.set_user("Guest")
		self.assertFalse(W.can_use())
		with self.assertRaises(frappe.PermissionError):
			W.queue()

	def test_on_the_sidebar(self):
		from rx_ui.api.boot import ACTIONS

		a = next(a for a in ACTIONS if a["key"] == "wecare")
		self.assertEqual((a["section"], a["home"]["key"]), ("Care", "wecare"))
