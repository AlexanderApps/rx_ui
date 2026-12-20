"""Sending for a request from a warehouse with logistic areas: where each batch is, an area
chosen per line, and the pick list (rx_ui.api.transfers).
bench --site <test-site> run-tests --module rx_ui.tests.test_transfer_areas
"""

import unittest

import frappe
from frappe.utils import add_days, nowdate

from rx_ui.api import transfers as UT

TO, FROM = "Adenta Retail - RTL", "Kumasi Retail - RTL"


class TestAreas(unittest.TestCase):
	def setUp(self):
		try:
			from rx_setup import logistic_areas as LA
		except ImportError:
			self.skipTest("no rx_setup")
		if not frappe.db.exists("Warehouse", FROM) or not frappe.db.exists("Item", "QA-PARA"):
			self.skipTest("needs the test site's branches")
		frappe.set_user("Administrator")
		frappe.db.set_single_value("Rx Setup Settings", "transfer_approval", 0)
		LA.enable(FROM, [{"name": "_T Shelf 1"}, {"name": "_T Shelf 2"}], preview=0)
		f = LA.fields()
		self.areas = {a.area_name: a.name for a in LA.areas(FROM)}
		self.batch = frappe.db.get_value("Batch", {"item": "QA-PARA", "expiry_date": (">", nowdate())}, "name", order_by="expiry_date asc")
		se = frappe.get_doc(
			{
				"doctype": "Stock Entry",
				"stock_entry_type": "Material Receipt",
				"company": frappe.db.get_value("Warehouse", FROM, "company"),
				"items": [
					{"item_code": "QA-PARA", "qty": 7, "t_warehouse": FROM, "batch_no": self.batch, "use_serial_batch_fields": 1, f[1]: self.areas["_T Shelf 2"], "basic_rate": 1}
				],
			}
		)
		se.insert()
		se.submit()
		mr = frappe.get_doc(
			{
				"doctype": "Material Request",
				"material_request_type": "Material Transfer",
				"company": se.company,
				"schedule_date": add_days(nowdate(), 2),
				"set_warehouse": TO,
				"set_from_warehouse": FROM,
				"items": [{"item_code": "QA-PARA", "qty": 3, "warehouse": TO, "from_warehouse": FROM, "schedule_date": add_days(nowdate(), 2)}],
			}
		)
		mr.insert()
		mr.submit()
		self.mr = mr

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _line(self, **kw):
		return [{"mr_item": self.mr.items[0].name, "qty": 3, "batch_no": self.batch, **kw}]

	def test_where_each_batch_is(self):
		line = UT.request(self.mr.name)["lines"][0]
		held = {(a["label"], a["batch_no"]): a["qty"] for a in line["areas"]}
		self.assertGreaterEqual(held[("_T Shelf 2", self.batch)], 7)

	def test_sent_from_the_chosen_area(self):
		se = UT.send(self.mr.name, self._line(area=self.areas["_T Shelf 2"]))["name"]
		self.assertEqual(frappe.db.get_value("Stock Entry Detail", {"parent": se}, "logistic_area"), self.areas["_T Shelf 2"])

	def test_area_of_another_warehouse_refused(self):
		other = frappe.db.get_value("Rx Logistic Area", {"warehouse": ("!=", FROM)}, "name")
		if not other:
			self.skipTest("no area elsewhere")
		with self.assertRaises(frappe.ValidationError):
			UT.send(self.mr.name, self._line(area=other))

	def test_pick_list_as_chosen_and_replaced(self):
		name = UT.pick_list(self.mr.name, self._line(area=self.areas["_T Shelf 2"]))
		pl = frappe.get_doc("Pick List", name)
		self.assertEqual((pl.docstatus, pl.material_request, pl.pick_manually), (0, self.mr.name, 1))
		row = pl.locations[0]
		self.assertEqual((row.batch_no, row.rx_area, row.qty), (self.batch, self.areas["_T Shelf 2"], 3))
		self.assertTrue(row.rx_areas.startswith("_T Shelf 2"))
		self.assertEqual(UT.pick_list(self.mr.name, self._line()), name)  # the draft is reused
		self.assertFalse(frappe.get_doc("Pick List", name).locations[0].rx_area)
