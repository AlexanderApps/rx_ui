"""Credit customers (rx_ui.api.credit) and insurers (rx_ui.api.insurers), on rx_setup.
bench --site <test-site> run-tests --module rx_ui.tests.test_credit_insurers
"""

import json
import unittest
from unittest.mock import patch

import frappe

from rx_ui.api import credit as C
from rx_ui.api import insurers as I


def _selling_list():
	return frappe.get_all("Price List", {"selling": 1}, pluck="name", limit=1)[0]


class TestCredit(unittest.TestCase):
	def setUp(self):
		self.apply = patch("rx_setup.ui_api.api.apply", return_value={"queued": True}).start()

	def tearDown(self):
		patch.stopall()
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_new_organization_applied(self):
		r = C.save(json.dumps({"customer_name": "_RxUI Water Ltd", "customer_type": "Company", "tax_id": " c001 ", "credit_limit": 500, "payment_days": 30, "allow_credit": 1}))
		self.assertTrue(r["applying"])
		self.apply.assert_called_once_with(credit_customer="_RxUI Water Ltd")
		d = frappe.get_doc("Rx Credit Customer", r["name"])
		self.assertEqual((d.tax_id, d.credit_limit, d.payment_days, d.allow_credit), ("C001", 500, 30, 1))

	def test_listed_twice_refused(self):
		C.save(json.dumps({"customer_name": "_RxUI Twice"}))
		with self.assertRaises(frappe.ValidationError):
			C.save(json.dumps({"customer_name": "_RxUI Twice"}))

	def test_days_checked_by_rx_setup(self):
		with self.assertRaises(frappe.ValidationError):
			C.save(json.dumps({"customer_name": "_RxUI Days", "payment_days": 999}))

	def test_overview_filters(self):
		C.save(json.dumps({"customer_name": "_RxUI Stopped", "allow_credit": 0}))
		o = C.overview(txt="_RxUI Stopped", show="stopped")
		self.assertEqual([r.customer_name for r in o["rows"]], ["_RxUI Stopped"])
		self.assertEqual(C.overview(txt="_RxUI Stopped", show="allowed")["rows"], [])

	def test_groups(self):
		g = C.save_groups(json.dumps([{"group_name": "_RxUI Corporate", "allow_credit": 1, "credit_limit": 2000, "payment_days": 30}]))["groups"]
		self.assertEqual(g, [{"group_name": "_RxUI Corporate", "allow_credit": 1, "credit_limit": 2000.0, "payment_days": 30}])
		with self.assertRaises(frappe.ValidationError):
			C.save_groups(json.dumps([{"group_name": "A"}, {"group_name": "a"}]))

	def test_groups_need_their_level(self):
		with patch.object(C, "_can_groups", return_value=False):
			with self.assertRaises(frappe.PermissionError):
				C.save_groups("[]")


class TestInsurers(unittest.TestCase):
	def setUp(self):
		self.apply = patch("rx_setup.ui_api.api.apply", return_value={"queued": True}).start()

	def tearDown(self):
		patch.stopall()
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_add_change_applied(self):
		r = I.save(json.dumps({"insurer_name": "_RxUI Ins", "price_list": _selling_list(), "member_label": "Member", "claim_code_label": "CCC", "copay": 5}))
		self.apply.assert_called_with(insurer="_RxUI Ins")
		I.save(json.dumps({"enabled": 0, "copay": 0}), r["name"])
		row = next(x for x in I.overview()["rows"] if x["name"] == "_RxUI Ins")
		self.assertEqual((row["enabled"], row["copay"], row["ready"]), (0, 0, False))

	def test_needs_a_price_list(self):
		with self.assertRaises(frappe.ValidationError):
			I.save(json.dumps({"insurer_name": "_RxUI No List", "member_label": "M", "claim_code_label": "C"}))

	def test_members_empty(self):
		self.assertEqual(I.members("_RxUI Nobody"), {"rows": [], "more": False})
