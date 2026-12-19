"""Asked for (rx_ui.api.pings) and customer requests (rx_ui.api.customer_requests), on rx_stock.
bench --site <test-site> run-tests --module rx_ui.tests.test_pings_requests
"""

import json
import unittest
from unittest.mock import patch

import frappe

from rx_ui.api import customer_requests as CR
from rx_ui.api import pings as PG


def _item():
	return frappe.get_all("Item", {"disabled": 0, "has_variants": 0, "is_stock_item": 1}, pluck="name", limit=1)[0]


class TestPings(unittest.TestCase):
	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_asks_counted_and_listed(self):
		from rx_stock.pings import ping

		ping(product="_RxUI Zzwonder Syrup")
		r = ping(product="_rxui  zzwonder syrup.", qty=2)
		self.assertEqual(r["pings"], 2)
		rows = PG.overview(status="Open", txt="zzwonder")["rows"]
		self.assertEqual([(x.product, x.pings, x.qty) for x in rows], [("_RxUI Zzwonder Syrup", 2, 2.0)])
		d = PG.detail(rows[0].name)
		self.assertEqual(len(d["logs"]), 2)


class TestRequests(unittest.TestCase):
	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _new(self, **kw):
		v = {"customer_name": "_RxUI Ama", "phone": "024 999 0001", "lines": [{"product": "_RxUI Zzrare Drops", "qty": 1}, {"item": _item(), "qty": 2}], **kw}
		return CR.create(json.dumps(v))["name"]

	def test_create_pings_and_lists(self):
		name = self._new(needed_by="2020-01-01")
		v = CR.request(name)
		self.assertTrue(v["late"])
		self.assertEqual(len(v["lines"]), 2)
		self.assertIn(name, [r.name for r in CR.overview(status="late")["rows"]])
		self.assertIn(name, [r.name for r in CR.overview(txt="9990001")["rows"]])
		self.assertIn(name, [r.name for r in CR.overview(txt="zzrare")["rows"]])
		self.assertTrue(frappe.db.exists("Rx Ping", {"match_key": "_rxui zzrare drops"}))

	def test_give_and_unavailable(self):
		name = self._new()
		v = CR.request(name)
		item_line = next(l for l in v["lines"] if l["item"])
		other = next(l for l in v["lines"] if not l["item"])
		v = CR.act(name, "give", row=item_line["row"], qty=2)
		self.assertEqual(v["status"], "Partly Fulfilled")
		v = CR.act(name, "unavailable", row=other["row"])
		self.assertEqual(v["status"], "Fulfilled")

	def test_close_needs_a_manager(self):
		name = self._new()
		with patch("rx_stock.requests.can_close", return_value=False):
			with self.assertRaises(frappe.PermissionError):
				CR.act(name, "close", reason="No response")
		self.assertEqual(CR.act(name, "close", reason="No response")["status"], "Closed")

	def test_needs_name_phone_and_a_product(self):
		with self.assertRaises(frappe.ValidationError):
			CR.create(json.dumps({"customer_name": "X", "phone": "0240000000", "lines": []}))
