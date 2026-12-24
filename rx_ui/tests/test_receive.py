"""Receive purchase (rx_ui.api.receive): the checks on what the screen sends.
bench --site <test-site> run-tests --module rx_ui.tests.test_receive
"""

import unittest
from unittest.mock import patch

import frappe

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

	def test_known_batch_other_expiry(self):
		with patch.object(r, "_known", return_value=frappe._dict(item="A", expiry_date="2099-02-01")):
			with self.assertRaises(frappe.ValidationError):
				r._batch("A", {"batch_no": "B1", "expiry_date": "2099-01-01"}, BATCHED)

	def test_known_batch_reused(self):
		with patch.object(r, "_known", return_value=frappe._dict(item="A", expiry_date="2099-01-01")):
			self.assertEqual(r._batch("A", {"batch_no": "B1", "expiry_date": "2099-01-01"}, BATCHED), "B1")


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
