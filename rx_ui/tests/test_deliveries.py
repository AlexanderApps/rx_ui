"""Deliveries (rx_ui.api.deliveries): only the person's branches' deliveries go out, and a
trip goes out only for someone who may submit trips.
bench --site <test-site> run-tests --module rx_ui.tests.test_deliveries
"""

import unittest
from unittest.mock import MagicMock, patch

import frappe

from rx_ui.api import deliveries as D


class TestSend(unittest.TestCase):
	def send(self, where, submit=True):
		made = MagicMock(return_value="TRIP-1")
		with patch.object(D, "_whs", return_value=["Adenta Retail"]), patch.object(
			D.frappe.db, "get_value", side_effect=lambda dt, n, f: where[n]
		), patch.object(D, "_dead_trips", return_value=set()), patch("rx_delivery.ui_api.make_trip", made), patch.object(
			D, "_send", return_value=submit
		):
			return D.send(list(where), "C-1"), made

	def test_my_branch(self):
		r, made = self.send({"RXD-1": "Adenta Retail"})
		self.assertEqual(r, {"trip": "TRIP-1", "sent": True})
		made.assert_called_once_with(["RXD-1"], "C-1")

	def test_another_branch_refused(self):
		with self.assertRaises(frappe.PermissionError):
			self.send({"RXD-1": "Adenta Retail", "RXD-2": "Kumasi Retail"})

	def test_draft_when_not_allowed_to_send(self):
		r, _ = self.send({"RXD-1": "Adenta Retail"}, submit=False)
		self.assertFalse(r["sent"])


class TestScope(unittest.TestCase):
	"""The same deliveries as the desk's dispatch board."""

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _delivery(self, warehouse=None, trip=None):
		if "rx_delivery" not in frappe.get_installed_apps():
			self.skipTest("no rx_delivery")
		company = frappe.get_all("Company", pluck="name", limit=1)[0]
		customer = frappe.get_all("Customer", pluck="name", limit=1)[0]
		name = frappe.generate_hash(length=10)
		frappe.db.sql(
			"""insert into `tabRx Delivery` (name, company, customer, customer_name, status, warehouse, trip, posting_date, docstatus, creation, modified)
			values (%s, %s, %s, 'Scope test', 'Pending', %s, %s, curdate(), 0, now(), now())""",
			(name, company, customer, warehouse, trip),
		)
		return name

	def test_store_and_no_warehouse_shown_to_all_branches_person(self):
		store = frappe.get_all("Warehouse", {"is_group": 0, "warehouse_type": ("!=", "Transit")}, pluck="name", limit=1)[0]
		a, b = self._delivery(store), self._delivery(None)
		with patch.object(D, "_whs", return_value=None):
			names = [d.name for d in D.board()["waiting"]]
		self.assertIn(a, names)
		self.assertIn(b, names)

	def test_other_branch_hidden_unassigned_shown(self):
		a, b = self._delivery("_Elsewhere"), self._delivery(None)
		with patch.object(D, "_whs", return_value=["_Mine"]):
			names = [d.name for d in D.board()["waiting"]]
			self.assertFalse(D._mine(a))
			self.assertTrue(D._mine(b))
		self.assertNotIn(a, names)
		self.assertIn(b, names)

	def test_cancelled_trip_is_waiting_again(self):
		a = self._delivery(None, "_Gone-trip")
		with patch.object(D, "_whs", return_value=None), patch.object(D, "_dead_trips", return_value={"_Gone-trip"}), patch.object(
			D.frappe, "enqueue"
		) as q:
			b = D.board()
		row = next(d for d in b["waiting"] if d.name == a)
		self.assertIsNone(row.trip)
		q.assert_called_once()


class TestSendTrip(unittest.TestCase):
	def test_draft_trip_stays_without_submit_right(self):
		with patch.object(D.frappe, "has_permission", return_value=False):
			self.assertFalse(D._send("TRIP-1"))


class TestBadge(unittest.TestCase):
	def test_none_without_access(self):
		with patch.object(D, "can_use", return_value=False):
			self.assertEqual(D.badge(), 0)
