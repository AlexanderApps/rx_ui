"""Write off → To destroy (rx_ui.api.stock): written-off stock waiting in a branch's
Expired-Damaged warehouse, recorded as destroyed (rx_stock's Destroyed entry) with the date and
the authority's reference; only from the person's branches' write-off warehouses; the loss
against the branch's cost center. Rolled back.
bench --site <test-site> run-tests --module rx_ui.tests.test_destroy
"""

import json
import unittest

import frappe
from frappe.utils import nowdate

from rx_ui import scope
from rx_ui.api import stock as S


class TestDestroy(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		if "rx_stock" not in frappe.get_installed_apps():
			self.skipTest("rx_stock not installed")
		self.wh, self.rows = None, []
		for w in S.destroy_context()["warehouses"]:
			rows = S.to_destroy(w["name"])
			if rows:
				self.wh, self.rows = w["name"], rows
				break
		if not self.wh:
			self.skipTest("nothing written off to destroy")

	def tearDown(self):
		frappe.db.rollback()

	def test_reference_needed(self):
		with self.assertRaises(frappe.ValidationError):
			S.destroy(self.wh, json.dumps([self.rows[0]]), nowdate(), "FDA", " ")

	def test_only_write_off_warehouses(self):
		shelf = scope.my_warehouses()[0]["name"]
		with self.assertRaises(frappe.PermissionError):
			S.destroy(shelf, json.dumps([self.rows[0]]), nowdate(), "FDA", "REF-1")

	def test_destroyed_with_reference_against_the_branch(self):
		r = S.destroy(self.wh, json.dumps([self.rows[0]]), nowdate(), "FDA", "REF-1", "Witness")
		se = frappe.get_doc("Stock Entry", r["name"])
		self.assertEqual((se.stock_entry_type, se.purpose, se.rx_destruction_ref, se.rx_witnessed_by), ("Destroyed", "Material Issue", "REF-1", "Witness"))
		cc = scope.warehouse_cost_center(self.wh)
		if cc and r["submitted"]:
			self.assertEqual(set(frappe.get_all("GL Entry", {"voucher_no": r["name"], "is_cancelled": 0}, pluck="cost_center")), {cc})
		left = {(x["item_code"], x["batch_no"]): x["qty"] for x in S.to_destroy(self.wh)}
		k = (self.rows[0]["item_code"], self.rows[0]["batch_no"])
		self.assertLess(left.get(k, 0), self.rows[0]["qty"])
