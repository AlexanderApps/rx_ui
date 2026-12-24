"""A document's other actions (rx_ui.api.doc_actions): what's offered to whom, and each one
doing ERPNext's own work. Rolled back after each test.
bench --site <test-site> run-tests --module rx_ui.tests.test_doc_actions
"""

import unittest

import frappe
from frappe.utils import add_days, nowdate

from rx_ui.api import doc_actions as A
from rx_ui.api import docs, forms


def _po(submit=True):
	# like an order already on the site (its company, supplier and store)
	like = frappe.get_all("Purchase Order", {"docstatus": 1}, ["company", "supplier", "set_warehouse"], order_by="creation desc", limit=1)[0]
	company, supplier = like.company, like.supplier
	wh = like.set_warehouse or frappe.get_all("Warehouse", {"company": company, "is_group": 0}, pluck="name", limit=1)[0]
	item = frappe.get_all("Item", {"is_stock_item": 1, "disabled": 0, "has_variants": 0, "has_serial_no": 0}, pluck="name", limit=1)[0]
	po = frappe.get_doc(
		{
			"doctype": "Purchase Order",
			"company": company,
			"supplier": supplier,
			"transaction_date": nowdate(),
			"schedule_date": add_days(nowdate(), 3),
			"set_warehouse": wh,
			"items": [{"item_code": item, "qty": 2, "rate": 5, "warehouse": wh, "schedule_date": add_days(nowdate(), 3)}],
		}
	).insert()
	if submit:
		po.submit()
	return po


class TestDocActions(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def keys(self, doctype, name):
		return [a["key"] for a in A.available(doctype, name)]

	def test_order_hold_resume_close_reopen(self):
		po = _po()
		self.assertEqual(self.keys("Purchase Order", po.name)[:3], ["duplicate", "hold", "close"])
		self.assertIn("cancel", self.keys("Purchase Order", po.name))
		self.assertNotIn("delete", self.keys("Purchase Order", po.name))
		A.run("Purchase Order", po.name, "hold", reason="Supplier out of stock")
		self.assertEqual(frappe.db.get_value("Purchase Order", po.name, "status"), "On Hold")
		self.assertTrue(frappe.db.exists("Comment", {"reference_name": po.name, "content": ("like", "%Supplier out of stock%")}))
		self.assertEqual(self.keys("Purchase Order", po.name)[1], "resume")
		A.run("Purchase Order", po.name, "resume")
		self.assertEqual(frappe.db.get_value("Purchase Order", po.name, "status"), "To Receive and Bill")
		A.run("Purchase Order", po.name, "close")
		self.assertEqual(frappe.db.get_value("Purchase Order", po.name, "status"), "Closed")
		self.assertEqual(self.keys("Purchase Order", po.name)[1], "reopen")
		A.run("Purchase Order", po.name, "reopen")
		self.assertNotEqual(frappe.db.get_value("Purchase Order", po.name, "status"), "Closed")

	def test_cancel_amend_delete(self):
		po = _po()
		r = A.run("Purchase Order", po.name, "cancel", reason="Wrong supplier")
		self.assertEqual(r["docstatus"], 2)
		self.assertEqual(self.keys("Purchase Order", po.name), ["duplicate", "amend", "delete"])
		r = A.run("Purchase Order", po.name, "amend")
		new = frappe.get_doc("Purchase Order", r["new_name"])
		self.assertEqual((new.docstatus, new.amended_from), (0, po.name))
		self.assertEqual(r["open"], {"to": f"/f/purchase_order/{frappe.utils.quote(new.name)}"})
		self.assertEqual(self.keys("Purchase Order", new.name), ["duplicate", "delete"])
		self.assertTrue(A.run("Purchase Order", new.name, "delete")["deleted"])
		self.assertFalse(frappe.db.exists("Purchase Order", new.name))

	def test_only_what_is_offered(self):
		po = _po(submit=False)
		with self.assertRaises(frappe.PermissionError):
			A.run("Purchase Order", po.name, "cancel")  # a draft isn't cancelled
		with self.assertRaises(frappe.PermissionError):
			A.available("User", "Administrator")  # not a document with a screen here

	def test_not_for_those_not_allowed(self):
		po = _po()
		clerk = "rxui-actions-clerk@example.com"
		if not frappe.db.exists("User", clerk):
			frappe.get_doc({"doctype": "User", "email": clerk, "first_name": "Clerk", "send_welcome_email": 0, "roles": [{"role": "Purchase User"}]}).insert(ignore_permissions=True)
		frappe.set_user(clerk)
		keys = [a["key"] for a in A.actions_of(frappe.get_doc("Purchase Order", po.name))]
		self.assertNotIn("delete", keys)
		with self.assertRaises(frappe.PermissionError):
			A.run("Purchase Order", po.name, "delete")

	def test_actions_in_the_views(self):
		po = _po()
		v = forms.get("purchase_order", po.name)
		self.assertEqual(v["doctype"], "Purchase Order")
		self.assertIn("hold", [a["key"] for a in v["actions"]])
		si = frappe.get_all("Sales Invoice", {"docstatus": 1}, pluck="name", limit=1)
		if si:
			self.assertIn("actions", docs.get("Sales Invoice", si[0]))

	def test_callable(self):
		self.assertIn(A.available, frappe.whitelisted)
		self.assertIn(A.run, frappe.whitelisted)
		self.assertNotIn(A.actions_of, frappe.whitelisted)

	def test_duplicate_opens_the_copy(self):
		po = _po()
		dup = next(a for a in A.available("Purchase Order", po.name) if a["key"] == "duplicate")
		self.assertEqual(dup["to"], f"/f/purchase_order/new?copy={frappe.utils.quote(po.name)}")
		with self.assertRaises(frappe.PermissionError):
			A.run("Purchase Order", po.name, "duplicate")  # nothing is made on the server
		si = frappe.get_all("Sales Invoice", {"docstatus": 1}, pluck="name", limit=1)
		if si:  # a read-only view: no form to copy into
			self.assertNotIn("duplicate", self.keys("Sales Invoice", si[0]))
