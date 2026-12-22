"""Branches (rx_ui.api.branches), on rx_setup's Rx Branch.
bench --site <test-site> run-tests --module rx_ui.tests.test_branches
"""

import json
import unittest
from unittest.mock import patch

import frappe

from rx_ui.api import branches as B


def _shop():
	return frappe.get_all("Rx Branch", {"central_store": 0, "status": "Active"}, pluck="name", limit=1)[0]


class TestBranches(unittest.TestCase):
	def setUp(self):
		self.apply = patch("rx_setup.ui_api.api.apply", return_value={"queued": True}).start()

	def tearDown(self):
		patch.stopall()
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_overview_counts_tills(self):
		rows = {r.name: r for r in B.overview()["rows"]}
		for r in rows.values():
			self.assertEqual(r.tills == 0, bool(r.central_store))

	def test_branch_has_its_tills(self):
		b = B.branch(_shop())
		self.assertIn("tills", b)
		self.assertEqual(b["central_store"], 0)

	def test_save_applies_that_branch(self):
		name = _shop()
		B.save(json.dumps({"phone": "0300 000 000", "till_count": 3, "code": "zz9"}), name)
		self.apply.assert_called_once_with(branch=name)
		self.assertEqual(frappe.db.get_value("Rx Branch", name, ["phone", "till_count", "code"]), ("0300 000 000", 3, "ZZ9"))

	def test_rx_setup_checks(self):
		with self.assertRaises(frappe.ValidationError):
			B.save(json.dumps({"code": "toolong1"}), _shop())
		with self.assertRaises(frappe.ValidationError):
			B.save(json.dumps({"till_naming": "Named", "till_names": []}), _shop())

	def test_cannot_supply_itself(self):
		name = _shop()
		with self.assertRaises(frappe.ValidationError):
			B.save(json.dumps({"supplied_by": name}), name)

	def test_editing_needs_a_manager(self):
		with patch.object(B, "can_edit", return_value=False):
			with self.assertRaises(frappe.PermissionError):
				B.save(json.dumps({"phone": "1"}), _shop())

	def test_other_branch_refused(self):
		with patch.object(B, "_mine", return_value={"Nowhere"}):
			with self.assertRaises(frappe.PermissionError):
				B.branch(_shop())
