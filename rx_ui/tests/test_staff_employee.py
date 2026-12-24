"""Staff in rx_ui (rx_ui.api.staff.save) can ask Rx Setup for an ERPNext Employee, as the desk's
Rx Staff form can: gender, date of birth and joining date are needed; saved on the staff record
(Rx Setup makes the Employee when it applies them). Rolled back.
bench --site <test-site> run-tests --module rx_ui.tests.test_staff_employee
"""

import json
import unittest
from unittest.mock import patch

import frappe

from rx_ui.api import staff as S


class TestStaffEmployee(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.branch = frappe.get_all("Rx Branch", {"status": ("!=", "Closed")}, pluck="name", limit=1)
		self.role = frappe.get_all("Rx Role Template", pluck="name", limit=1)
		if not self.branch or not self.role:
			self.skipTest("no branch or role template")

	def tearDown(self):
		frappe.db.rollback()

	def _values(self, **kw):
		return json.dumps({"email": "qa.emp.test@rxtest.com", "full_name": "QA Emp Test", "role": self.role[0], "branches": self.branch, **kw})

	def test_needs_gender_and_dates(self):
		with patch.object(S, "_apply", return_value=True), self.assertRaises(frappe.ValidationError):
			S.save(self._values(create_employee=1, gender="Female"))

	def test_saved_on_the_staff_record(self):
		with patch.object(S, "_apply", return_value=True):
			r = S.save(self._values(create_employee=1, gender="Female", date_of_birth="1995-03-04", date_of_joining="2026-12-01"))
		d = frappe.get_doc("Rx Staff", r["name"])
		self.assertEqual((d.create_employee, d.gender, str(d.date_of_birth), str(d.date_of_joining)), (1, "Female", "1995-03-04", "2026-12-01"))

	def test_genders_offered(self):
		self.assertIn("genders", S.overview())
