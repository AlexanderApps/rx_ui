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
		with patch.object(D, "_mine", return_value=["Adenta Retail"]), patch.object(
			D.frappe.db, "get_value", side_effect=lambda dt, n, f: where[n]
		), patch("rx_delivery.trips.make_trip", made), patch.object(D, "_send", return_value=submit):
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


class TestSendTrip(unittest.TestCase):
	def test_draft_trip_stays_without_submit_right(self):
		with patch.object(D.frappe, "has_permission", return_value=False):
			self.assertFalse(D._send("TRIP-1"))


class TestBadge(unittest.TestCase):
	def test_none_without_access(self):
		with patch.object(D, "can_use", return_value=False):
			self.assertEqual(D.badge(), 0)
