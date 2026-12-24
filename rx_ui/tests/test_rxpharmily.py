"""RxPharmily in RxPharm Plus shows only when rx_pharmily is installed, switched on in Rx Setup
Settings → Features and connected, to someone it lets do something.
bench --site <test-site> run-tests --module rx_ui.tests.test_rxpharmily
"""

import unittest
from unittest.mock import patch

import frappe

from rx_ui.api import rxpharmily as R

SHOWN = {"connected": True, "facility": "Adenta", "answer": True, "ask": False, "rfqs": False, "show": True, "fillable": 3, "answered": 0}


@unittest.skipUnless("rx_pharmily" in frappe.get_installed_apps(), "rx_pharmily not installed")
class TestRxPharmilyGate(unittest.TestCase):
	def test_switched_off_in_rx_setup(self):
		with patch("rx_setup.ui_api.features.enabled", return_value=False), patch("rx_pharmily.ui_api.state", return_value=SHOWN):
			self.assertFalse(R.can_use())
			self.assertEqual(R.badge(), 0)

	def test_not_connected(self):
		off = {**SHOWN, "connected": False, "answer": False, "show": False, "fillable": 0}
		with patch("rx_setup.ui_api.features.enabled", return_value=True), patch("rx_pharmily.ui_api.state", return_value=off):
			self.assertFalse(R.can_use())

	def test_on_and_connected(self):
		with patch("rx_setup.ui_api.features.enabled", return_value=True), patch("rx_pharmily.ui_api.state", return_value=SHOWN):
			self.assertTrue(R.can_use())
			self.assertEqual(R.badge(), 3)

	def test_state_failing_hides_it(self):
		with patch("rx_setup.ui_api.features.enabled", return_value=True), patch("rx_pharmily.ui_api.state", side_effect=RuntimeError("x")):
			self.assertFalse(R.can_use())

	def test_real_site_not_connected_is_hidden(self):
		frappe.set_user("Administrator")
		if frappe.db.get_single_value("RxPharmily Settings", "status") != "Connected":
			self.assertFalse(R.can_use())

	def test_can_ask_and_badge_counts_answers(self):
		asker = {**SHOWN, "answer": False, "ask": True, "fillable": 0, "answered": 2}
		with patch("rx_setup.ui_api.features.enabled", return_value=True), patch("rx_pharmily.ui_api.state", return_value=asker):
			self.assertTrue(R.can_ask())
			self.assertTrue(R.can_use())
			self.assertEqual(R.badge(), 2)
		with patch("rx_setup.ui_api.features.enabled", return_value=False), patch("rx_pharmily.ui_api.state", return_value=asker):
			self.assertFalse(R.can_ask())


@unittest.skipUnless("rx_pharmily" in frappe.get_installed_apps(), "rx_pharmily not installed")
class TestRxPharmilyRfqs(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.on = patch("rx_setup.ui_api.features.enabled", return_value=True)
		self.st = patch("rx_pharmily.ui_api.state", return_value={**SHOWN, "rfqs": True})
		self.on.start()
		self.st.start()

	def tearDown(self):
		self.on.stop()
		self.st.stop()
		frappe.db.rollback()

	def quotation(self, rfq_id="rfq-1"):
		item = frappe.db.get_value("Item", {"is_sales_item": 1, "disabled": 0, "has_variants": 0}, "name")
		customer = frappe.db.get_value("Customer", {"disabled": 0}, "name")
		company = frappe.db.get_single_value("Global Defaults", "default_company")
		q = frappe.get_doc(
			{
				"doctype": "Quotation",
				"quotation_to": "Customer",
				"party_name": customer,
				"company": company,
				"rx_pharmily_rfq": "RFQ-1",
				"rx_pharmily_rfq_id": rfq_id,
				"items": [{"item_code": item, "qty": 2, "rate": 10}],
			}
		)
		q.insert()
		return q

	def test_list_says_where_each_document_stands(self):
		q = self.quotation()
		rows = [{"id": "rfq-1", "code": "RFQ-1", "requester": "Buyer", "lines": 1, "imported": q.name}, {"id": "rfq-2", "code": "RFQ-2", "requester": "Other", "lines": 3, "imported": None}]
		with patch("rx_pharmily.ui_api.list_rfqs", return_value=rows):
			got = R.rfqs("open")
		self.assertEqual(got["doctype"], "Quotation")
		self.assertEqual((got["rows"][0]["doc"]["name"], got["rows"][0]["doc"]["docstatus"]), (q.name, 0))
		self.assertIsNone(got["rows"][1]["doc"])
		self.assertTrue(R.page_state()["awards"])

	def test_submit_needs_a_delivery_date_and_an_rfq(self):
		q = self.quotation()
		with self.assertRaises(frappe.ValidationError):
			R.submit_quotation(q.name)
		got = R.submit_quotation(q.name, frappe.utils.add_days(frappe.utils.today(), 7))
		self.assertEqual(got["docstatus"], 1)
		plain = self.quotation(rfq_id=None)
		with self.assertRaises(frappe.ValidationError):
			R.submit_quotation(plain.name, frappe.utils.today())

	def test_no_quote_at_no_price(self):
		q = self.quotation()
		q.items[0].rate = 0
		q.items[0].price_list_rate = 0
		q.save()
		with self.assertRaises(frappe.ValidationError):
			R.submit_quotation(q.name, frappe.utils.add_days(frappe.utils.today(), 7))

	def test_award_order_on_the_branch(self):
		from rx_ui.forms.sales_order import _sell_from

		whs = [w["name"] for w in _sell_from()]
		if not whs:
			self.skipTest("no warehouse to sell from")
		item = frappe.db.get_value("Item", {"is_sales_item": 1, "is_stock_item": 1, "disabled": 0, "has_variants": 0}, "name")
		so = frappe.get_doc(
			{
				"doctype": "Sales Order",
				"customer": frappe.db.get_value("Customer", {"disabled": 0}, "name"),
				"company": frappe.db.get_single_value("Global Defaults", "default_company"),
				"delivery_date": frappe.utils.add_days(frappe.utils.today(), 3),
				"rx_pharmily_rfq": "RFQ-9",
				"rx_pharmily_rfq_id": "rfq-9",
				"items": [{"item_code": item, "qty": 1, "rate": 5}],
			}
		).insert()
		got = R.place_award(so.name)
		so.reload()
		self.assertEqual(so.set_warehouse, got["warehouse"])
		self.assertEqual({r.warehouse for r in so.items}, {got["warehouse"]})

	def test_hidden_when_not_available(self):
		self.st.stop()
		with patch("rx_pharmily.ui_api.state", return_value={**SHOWN, "show": False}), self.assertRaises(frappe.PermissionError):
			R.rfqs("open")
		self.st.start()
