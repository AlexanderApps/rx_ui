"""Expense form: opening a Journal Entry reads its two rows (values_of) and says
whether the simple form can show it (complex)."""

import unittest

import frappe
from frappe.utils import flt

from rx_ui.forms import get


def _row(account, debit=0, credit=0, cost_center=None, party=None):
	return frappe._dict(account=account, debit_in_account_currency=debit, credit_in_account_currency=credit, cost_center=cost_center, party=party, party_type=None)


class TestFormsExpense(unittest.TestCase):
	def setUp(self):
		self.d = get("expense")
		co = frappe.db.get_single_value("Global Defaults", "default_company") or frappe.get_all("Company", pluck="name", limit=1)[0]
		self.exp = frappe.db.get_value("Account", {"company": co, "root_type": "Expense", "is_group": 0}, "name")
		self.cash = frappe.db.get_value("Account", {"company": co, "account_type": "Cash", "is_group": 0}, "name")
		self.cc = frappe.get_cached_value("Company", co, "cost_center")
		if not (self.exp and self.cash):
			self.skipTest("no expense or cash account")

	def _doc(self, rows):
		doc = frappe.new_doc("Journal Entry")
		doc.voucher_type = "Journal Entry"
		for r in rows:
			doc.append("accounts", r)
		return doc

	def test_simple_expense_opens(self):
		doc = self._doc([_row(self.exp, debit=50, cost_center=self.cc), _row(self.cash, credit=50, cost_center=self.cc)])
		self.assertIsNone(self.d.complex(doc))
		v = self.d.values_of(doc)
		self.assertEqual(v["rx_expense_account"], self.exp)
		self.assertEqual(flt(v["rx_amount"]), 50)

	def test_not_an_expense(self):
		doc = self._doc([_row(self.cash, debit=50), _row(self.cash, credit=50)])
		self.assertTrue(self.d.complex(doc))
