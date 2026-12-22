"""Sell: quote a request (rx_ui.api.quotes), adverse reactions (rx_ui.api.adr), approve a
credit customer (rx_ui.api.customers).
bench --site <test-site> run-tests --module rx_ui.tests.test_sell
"""

import unittest
from unittest.mock import patch

import frappe

from rx_ui.api import adr as A
from rx_ui.api import customers as C
from rx_ui.api import quotes as Q


class TestQuotes(unittest.TestCase):
	def test_alternatives_read_as_choices(self):
		with patch.object(Q.frappe, "get_all", return_value=[("ALT-1", "Amoxil 250"), ("ALT-2", "Amoxi 250 caps")]):
			got = Q._alts("ALT-1 (12 · same generic and strength), ALT-2 (3.5 · close match)")
		self.assertEqual([g["value"] for g in got], ["ALT-1", "ALT-2"])
		self.assertEqual(got[0]["qty"], 12)
		self.assertEqual(got[1]["label"], "close match")
		self.assertEqual(got[0]["item_name"], "Amoxil 250")

	def test_no_alternatives(self):
		with patch.object(Q.frappe, "get_all", return_value=[]):
			self.assertEqual(Q._alts(""), [])

	def test_refused_without_the_right(self):
		with patch.object(Q, "can_use", return_value=False), self.assertRaises(frappe.PermissionError):
			Q.listing()


class TestAdr(unittest.TestCase):
	def test_pharmacists_only(self):
		with patch.object(A, "can_use", return_value=False), self.assertRaises(frappe.PermissionError):
			A.listing()

	def test_days_left(self):
		with patch.object(A, "today", return_value="2026-12-19"):
			r = A._row({"status": "Draft", "due_date": "2026-12-17", "serious": 1})
			self.assertEqual(r.days_left, -2)
			r = A._row({"status": "Sent to FDA", "due_date": "2026-12-17", "sent_on": "2026-12-16"})
			self.assertIsNone(r.days_left)

	def test_badge_counts(self):
		with patch("rx_care.ui_api.adr_badge", return_value={"count": 3, "tone": "orange"}):
			self.assertEqual(A.badge("x@y.z"), 3)
		with patch("rx_care.ui_api.adr_badge", return_value=None):
			self.assertEqual(A.badge("x@y.z"), 0)


class TestCredit(unittest.TestCase):
	def test_refused_without_the_right(self):
		with patch.object(C, "can_manage_credit", return_value=False), self.assertRaises(frappe.PermissionError):
			C.set_credit("Someone", 1)

	def test_no_negative_terms(self):
		with patch.object(C, "can_manage_credit", return_value=True), patch.object(C.frappe.db, "get_value", return_value=frappe._dict(customer_name="X", customer_type="Company")):
			with self.assertRaises(frappe.ValidationError):
				C.set_credit("X", 1, -1)
