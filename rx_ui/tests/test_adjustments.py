"""Adjust stock (rx_ui.api.adjustments): drafts by staff, posted by a stock manager; Set and +/-
lines; opening stock with a new batch. Rolled back after each test."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from rx_ui.api import adjustments as A

STAFF = "rxui-adj-staff@example.com"
MANAGER = "rxui-adj-manager@example.com"
PLAIN, BATCHED, NEW = "RXUI-ADJ-PARA", "RXUI-ADJ-AMOX", "RXUI-ADJ-NEW"


class TestAdjustStock(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		if "rx_stock" not in frappe.get_installed_apps():
			raise __import__("unittest").SkipTest("needs rx_stock")
		cls.company = frappe.db.get_value("Company", {"stock_adjustment_account": ["is", "set"], "default_currency": "GHS"})
		# a stock warehouse (not a transit one)
		cls.warehouse = frappe.db.get_value("Warehouse", {"company": cls.company, "is_group": 0, "disabled": 0, "warehouse_name": ["not like", "%Transit%"]})

	def setUp(self):
		from rx_stock.adjustments import ensure_fields
		from rx_stock.tests.test_count_session import batch, item, user

		frappe.set_user("Administrator")
		ensure_fields()
		user(STAFF, "Stock User")
		user(MANAGER, "Stock Manager", "Stock User")
		item(PLAIN)
		item(BATCHED, batched=True)
		item(NEW, batched=True)
		self.b1 = batch("RXUI-ADJ-B1", BATCHED)
		se = frappe.get_doc(
			{
				"doctype": "Stock Entry",
				"stock_entry_type": "Material Receipt",
				"company": self.company,
				"items": [
					{"item_code": PLAIN, "t_warehouse": self.warehouse, "qty": 30, "basic_rate": 2},
					{"item_code": BATCHED, "t_warehouse": self.warehouse, "qty": 10, "basic_rate": 4, "batch_no": self.b1, "use_serial_batch_fields": 1},
				],
			}
		)
		se.insert()
		se.submit()
		self.mine = patch.object(A, "_mine", return_value=[{"name": self.warehouse, "label": "Test"}])
		self.mine.start()

	def tearDown(self):
		self.mine.stop()
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def on_hand(self, code, batch=None):
		from rx_stock.adjustments import on_hand

		return on_hand(code, self.warehouse, batch)

	def test_staff_drafts_manager_posts(self):
		frappe.set_user(MANAGER)
		waiting = A.badge()
		frappe.set_user(STAFF)
		self.assertTrue(A.can_use())
		self.assertFalse(A.can_post())
		lines = [{"item_code": PLAIN, "mode": "set", "qty": 28}, {"item_code": BATCHED, "batch_no": self.b1, "mode": "change", "change": 3}]
		with self.assertRaises(frappe.PermissionError):
			A.save(self.warehouse, "Count correction", lines, post=1)  # staff can't post
		name = A.save(self.warehouse, "Count correction", lines)["name"]
		self.assertEqual(self.on_hand(PLAIN), 30)  # a draft moves nothing
		v = A.adjustment(name)
		self.assertEqual([(l["now"], l["target"], l["difference"]) for l in v["lines"]], [(30, 28, -2), (10, 13, 3)])
		self.assertFalse(v["can_post"])
		frappe.set_user(MANAGER)
		self.assertEqual(A.badge(), waiting + 1)
		self.assertIn(name, [d["name"] for d in A.adjustments()["drafts"]])
		A.post(name)
		self.assertEqual((self.on_hand(PLAIN), self.on_hand(BATCHED, self.b1)), (28, 13))
		self.assertIn(name, [d["name"] for d in A.adjustments()["posted"]])
		self.assertEqual(A.badge(), waiting)

	def test_reasons_and_nothing_to_change(self):
		with self.assertRaises(frappe.ValidationError):
			A.save(self.warehouse, "Because", [{"item_code": PLAIN, "mode": "set", "qty": 1}])
		with self.assertRaises(frappe.ValidationError):
			A.save(self.warehouse, "Other", [{"item_code": PLAIN, "mode": "set", "qty": 1}])  # Other says why
		with self.assertRaises(frappe.ValidationError):
			A.save(self.warehouse, "Found", [{"item_code": PLAIN, "mode": "set", "qty": 30}])  # as it is
		with self.assertRaises(frappe.ValidationError):
			A.save(self.warehouse, "Found", [{"item_code": BATCHED, "mode": "set", "qty": 1}])  # batch needed

	def test_discard(self):
		frappe.set_user(STAFF)
		name = A.save(self.warehouse, "Found", [{"item_code": PLAIN, "mode": "change", "change": 1}])["name"]
		A.discard(name)
		self.assertFalse(frappe.db.exists("Stock Reconciliation", name))

	def test_opening_stock_with_a_new_batch(self):
		frappe.set_user(MANAGER)
		self.assertIn(NEW, [i["item_code"] for i in A.items(self.warehouse, "RXUI-ADJ", opening=1)])
		self.assertNotIn(PLAIN, [i["item_code"] for i in A.items(self.warehouse, "RXUI-ADJ", opening=1)])  # held before
		line = {"item_code": NEW, "batch_no": "RXUI-ADJ-NEWB", "new_batch": 1, "expiry_date": "2030-06-30", "mode": "set", "qty": 20}
		with self.assertRaises(frappe.ValidationError):
			A.save(self.warehouse, "", [line], opening=1)  # needs a cost per unit
		r = A.save(self.warehouse, "", [{**line, "rate": 5}], opening=1, post=1)
		self.assertTrue(r["posted"])
		self.assertEqual(self.on_hand(NEW, "RXUI-ADJ-NEWB"), 20)
		self.assertEqual(frappe.db.get_value("Stock Reconciliation", r["name"], ["purpose", "rx_adjust_reason"]), ("Opening Stock", "Opening stock"))
		with self.assertRaises(frappe.ValidationError):
			A.save(self.warehouse, "", [{"item_code": PLAIN, "mode": "set", "qty": 5, "rate": 2}], opening=1)  # held before

	def test_only_my_warehouses(self):
		other = frappe.db.get_value("Warehouse", {"is_group": 0, "name": ["!=", self.warehouse]})
		with self.assertRaises(frappe.PermissionError):
			A.save(other, "Found", [{"item_code": PLAIN, "mode": "set", "qty": 1}])
