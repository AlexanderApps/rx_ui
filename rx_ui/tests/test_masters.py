"""Groups and brands (rx_ui.api.masters). Rolled back after each test.
bench --site <test-site> run-tests --module rx_ui.tests.test_masters
"""

import unittest
from unittest.mock import patch

import frappe

from rx_ui.api import masters as M


class TestMasters(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def row(self, kind, name):
		return next((r for r in M.rows(kind)["rows"] if r["name"] == name), None)

	def test_every_list_opens(self):
		self.assertEqual({k["key"] for k in M.kinds()}, set(M.KINDS))
		for kind in M.KINDS:
			d = M.rows(kind)
			self.assertEqual(d["tree"], bool(M.KINDS[kind]["parent"]))
			if d["tree"]:
				self.assertTrue(d["rows"][0]["root"])
				self.assertTrue(all(r["depth"] >= 1 for r in d["rows"][1:] if r["parent"]))
			self.assertTrue(d["can_off"], kind)  # rx_setup's Disabled check

	def test_add_rename_move_switch_off_delete(self):
		root = M.rows("customer-groups")["rows"][0]["name"]
		M.save("customer-groups", {"name": "QA Parent", "parent": root, "is_group": 1})
		M.save("customer-groups", {"name": "QA Child", "parent": root})
		M.save("customer-groups", {"name": "QA Kid", "parent": "QA Parent"}, name="QA Child")  # rename and move
		r = self.row("customer-groups", "QA Kid")
		self.assertEqual((r["parent"], r["depth"]), ("QA Parent", 2))
		self.assertIsNone(self.row("customer-groups", "QA Child"))
		M.toggle("customer-groups", "QA Kid", 1)
		self.assertEqual(self.row("customer-groups", "QA Kid")["disabled"], 1)
		with self.assertRaises(frappe.ValidationError):
			M.remove("customer-groups", "QA Parent")  # a group under it
		M.remove("customer-groups", "QA Kid")
		M.remove("customer-groups", "QA Parent")
		self.assertIsNone(self.row("customer-groups", "QA Parent"))

	def test_in_use_not_deleted_and_counted(self):
		g = frappe.db.get_value("Customer", {}, "customer_group")
		self.assertGreater(self.row("customer-groups", g)["uses"], 0)
		with self.assertRaises(frappe.ValidationError):
			M.remove("customer-groups", g)

	def test_flat_lists(self):
		M.save("brands", {"name": "QA Brand", "description": "A test brand"})
		r = self.row("brands", "QA Brand")
		self.assertEqual((r["values"]["description"], r["uses"]), ("A test brand", 0))
		M.save("manufacturers", {"name": "QA Maker", "full_name": "QA Makers Ltd"})
		self.assertEqual(self.row("manufacturers", "QA Maker")["values"]["full_name"], "QA Makers Ltd")

	def test_rx_setup_item_groups_left_to_it(self):
		from rx_setup.ui_api.masters import setup_item_groups

		g = setup_item_groups()[0]
		self.assertTrue(self.row("item-groups", g)["in_setup"])
		for call in (lambda: M.save("item-groups", {"name": g + " X"}, name=g), lambda: M.toggle("item-groups", g, 1), lambda: M.remove("item-groups", g)):
			with self.assertRaises(frappe.ValidationError):
				call()

	def test_credit_group_terms_from_credit(self):
		with patch.object(M, "_managed", return_value=(set(), {"qa credit"})):
			root = M.rows("customer-groups")["rows"][0]["name"]
			M.save("customer-groups", {"name": "QA Credit", "parent": root})
			with self.assertRaises(frappe.ValidationError):
				M.save("customer-groups", {"name": "QA Credit", "payment_terms": frappe.db.get_value("Payment Terms Template", {}, "name") or "X"}, name="QA Credit")

	def test_root_stays(self):
		root = M.rows("supplier-groups")["rows"][0]["name"]
		with self.assertRaises(frappe.ValidationError):
			M.save("supplier-groups", {"name": root + " X"}, name=root)
		with self.assertRaises(frappe.ValidationError):
			M.toggle("supplier-groups", root, 1)

	def test_not_for_those_not_allowed(self):
		clerk = "rxui-masters-clerk@example.com"
		if not frappe.db.exists("User", clerk):
			frappe.get_doc({"doctype": "User", "email": clerk, "first_name": "Clerk", "send_welcome_email": 0, "roles": [{"role": "Stock User"}]}).insert(ignore_permissions=True)
		frappe.set_user(clerk)
		with self.assertRaises(frappe.PermissionError):
			M.save("brands", {"name": "QA Nope"})

	def test_callable(self):
		for fn in (M.kinds, M.rows, M.save, M.toggle, M.remove, M.search_link):
			self.assertIn(fn, frappe.whitelisted)
		self.assertNotIn(M.can_use, frappe.whitelisted)

	def test_group_of_groups_both_ways(self):
		root = M.rows("item-groups")["rows"][0]["name"]
		M.save("item-groups", {"name": "QA Medication", "parent": root})
		M.save("item-groups", {"name": "QA Medication", "is_group": 1}, name="QA Medication")
		M.save("item-groups", {"name": "QA Antihypertensive", "parent": "QA Medication"})
		r = self.row("item-groups", "QA Medication")
		self.assertEqual((r["is_group"], r["children"]), (1, 1))
		with self.assertRaises(frappe.ValidationError):
			M.save("item-groups", {"name": "QA Medication", "is_group": 0}, name="QA Medication")  # a group under it
		M.remove("item-groups", "QA Antihypertensive")
		M.save("item-groups", {"name": "QA Medication", "is_group": 0}, name="QA Medication")
		self.assertEqual(self.row("item-groups", "QA Medication")["is_group"], 0)

	def test_till_tabs_marked(self):
		with patch.object(M, "_till_tabs", return_value={"services"}):
			r = next(x for x in M.rows("item-groups")["rows"] if x["name"].casefold() == "services")
			self.assertTrue(r["till_tab"])
