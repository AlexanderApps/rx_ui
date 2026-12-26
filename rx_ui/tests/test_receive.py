"""Receive purchase (rx_ui.api.receive): the checks on what the screen sends.
bench --site <test-site> run-tests --module rx_ui.tests.test_receive
"""

import unittest
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, nowdate

from rx_ui.api import boot
from rx_ui.api import receive as r

BATCHED = {"has_batch_no": 1, "has_expiry_date": 1, "create_new_batch": 0, "item_name": "Caps"}


class TestClean(unittest.TestCase):
	def test_lines_without_qty_dropped(self):
		d = r._clean({"supplier": "S", "lines": [{"item_code": "A", "qty": 0}, {"item_code": "B", "qty": 2}]})
		self.assertEqual([x.item_code for x in d.lines], ["B"])

	def test_nothing_to_receive(self):
		with self.assertRaises(frappe.ValidationError):
			r._clean({"supplier": "S", "lines": [{"item_code": "A", "qty": 0}]})

	def test_supplier_or_order_needed(self):
		with self.assertRaises(frappe.ValidationError):
			r._clean({"lines": [{"item_code": "A", "qty": 1}]})


class TestBatch(unittest.TestCase):
	def test_no_batches(self):
		self.assertIsNone(r._batch("A", {"batch_no": "X"}, {"has_batch_no": 0}))

	def test_item_makes_its_own(self):
		self.assertIsNone(r._batch("A", {}, {**BATCHED, "create_new_batch": 1, "has_expiry_date": 0}))

	def test_number_needed(self):
		with self.assertRaises(frappe.ValidationError):
			r._batch("A", {}, BATCHED)

	def test_expiry_needed(self):
		with self.assertRaises(frappe.ValidationError):
			r._batch("A", {"batch_no": "B1"}, BATCHED)

	def test_past_expiry(self):
		with self.assertRaises(frappe.ValidationError):
			r._batch("A", {"batch_no": "B1", "expiry_date": "2000-01-01"}, BATCHED)

	def test_other_items_batch(self):
		with patch.object(r, "_known", return_value=frappe._dict(item="OTHER", expiry_date=None)):
			with self.assertRaises(frappe.ValidationError):
				r._batch("A", {"batch_no": "B1", "expiry_date": "2099-01-01"}, BATCHED)

	def test_known_batch_reused(self):
		with patch.object(r, "_known", return_value=frappe._dict(item="A", expiry_date="2099-01-01")):
			self.assertEqual(r._batch("A", {"batch_no": "B1", "expiry_date": "2099-01-01"}, BATCHED), "B1")


class TestHeldBatches(IntegrationTestCase):
	"""A line offers the item's batches not yet expired; picking one and giving it another
	expiry changes the batch's expiry (noted on the batch)."""

	def setUp(self):
		self.item = "_RXUI-RCV-BATCH"
		if not frappe.db.exists("Item", self.item):
			frappe.get_doc(
				{"doctype": "Item", "item_code": self.item, "item_name": "Receive batch test", "item_group": frappe.db.get_value("Item Group", {"is_group": 0}, "name"), "stock_uom": "Nos", "is_stock_item": 1, "has_batch_no": 1, "has_expiry_date": 1}
			).insert(ignore_permissions=True)
		for no, exp in (("_RCV-OLD", add_days(nowdate(), -5)), ("_RCV-GOOD", add_days(nowdate(), 300)), ("_RCV-NOEXP", None)):
			if not frappe.db.exists("Batch", no):
				frappe.get_doc({"doctype": "Batch", "batch_id": no, "item": self.item, "expiry_date": exp}).insert(ignore_permissions=True)

	def test_only_unexpired_offered(self):
		got = [b["batch_no"] for b in r._batches([self.item])[self.item]]
		self.assertIn("_RCV-GOOD", got)
		self.assertIn("_RCV-NOEXP", got)
		self.assertNotIn("_RCV-OLD", got)

	def test_other_expiry_changes_the_batch(self):
		new = add_days(nowdate(), 400)
		self.assertEqual(r._batch(self.item, {"batch_no": "_RCV-GOOD", "expiry_date": new}, BATCHED), "_RCV-GOOD")
		self.assertEqual(str(frappe.db.get_value("Batch", "_RCV-GOOD", "expiry_date")), new)
		self.assertTrue(frappe.db.exists("Comment", {"reference_doctype": "Batch", "reference_name": "_RCV-GOOD", "content": ("like", "Expiry changed from%")}))


class TestBoot(unittest.TestCase):
	def test_rx_home_stays_on_the_desk(self):
		# Rx Home's cards point at the desk (RxPharm): rx_ui replaces none and adds only its own
		# card, RxPharm Plus (/rx), right after Print label
		from rx_setup.home.registry import all_tiles

		tiles = all_tiles()
		self.assertEqual([t["key"] for t in tiles if str(t.get("target", "")).startswith("/rx") and t["key"] != "rxlabel"], ["rxpharm_plus"])
		plus = next(t for t in tiles if t["key"] == "rxpharm_plus")
		self.assertEqual((plus["label"], plus["target"], plus["section"]), ("RxPharm Plus", "/rx", "Sell"))
		sell = [t["key"] for t in sorted((t for t in tiles if t["section"] == "Sell"), key=lambda t: t.get("order") or 0)]
		if "rxlabel" in sell:
			self.assertEqual(sell[sell.index("rxlabel") + 1], "rxpharm_plus")

	def test_broken_check_hides_only_that_screen(self):
		bad = {"key": "x", "label": "X", "description": "", "icon": "", "check": "rx_ui.nope.can_use"}
		with patch.object(frappe, "log_error"):
			self.assertFalse(boot._allowed(bad))
