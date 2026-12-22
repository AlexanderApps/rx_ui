"""Expense: money paid out for the branch (fuel, cleaning, repairs...), as POS Next
records a till expense: a submitted Journal Entry debiting the expense account and
crediting the account of the way it was paid, on the branch's cost center (so the
Sales and Expenses report puts it under the branch)."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import flt, nowdate

from rx_ui import scope
from rx_ui.forms.base import Definition, Field

JE = "Journal Entry"
# expense ledgers that aren't paid out (stock and depreciation are booked by ERPNext)
NOT_PAID = ("Cost of Goods Sold", "Stock Adjustment", "Depreciation", "Expenses Included In Valuation", "Expenses Included In Asset Valuation")


def _company(values=None) -> str | None:
	branch = (values or {}).get("branch") or scope.my_branch()
	cc = scope.branch_cost_center(branch)
	return (frappe.db.get_value("Cost Center", cc, "company") if cc else None) or scope.default_company()


def expense_accounts(company: str, txt: str = "") -> list[dict]:
	f = {"company": company, "root_type": "Expense", "is_group": 0, "disabled": 0, "account_type": ("not in", NOT_PAID)}
	or_f = [["name", "like", f"%{txt}%"], ["account_name", "like", f"%{txt}%"]] if txt else None
	return frappe.get_all("Account", filters=f, or_filters=or_f, fields=["name", "account_name"], order_by="account_name", limit_page_length=40)


def _expenses(txt, values):
	return [{"value": a.name, "label": a.account_name, "description": a.name} for a in expense_accounts(_company(values), txt)]


def payment_account(mode: str, company: str) -> str | None:
	return frappe.db.get_value("Mode of Payment Account", {"parent": mode, "company": company}, "default_account")


def _modes(txt, values):
	co = _company(values)
	rows = frappe.get_all("Mode of Payment", {"enabled": 1, "name": ("like", f"%{txt or ''}%")}, pluck="name", order_by="name")
	return [{"value": m, "label": m} for m in rows if payment_account(m, co)]


def _branches(txt, values):
	mine = scope.my_branches()
	f = {"name": ("like", f"%{txt or ''}%")}
	if mine is not None:
		f["name"] = ("in", mine)
	rows = frappe.get_all("Rx Branch", f, pluck="name", order_by="name") if frappe.db.exists("DocType", "Rx Branch") else []
	return [{"value": b, "label": b} for b in rows if scope.branch_cost_center(b)]


class Expense(Definition):
	key = "expense"
	doctype = JE
	label = "Expense"
	description = "Money paid out: fuel, cleaning, repairs…"
	icon = "wallet"
	section = "Accounts"
	title_field = "title"
	list_fields = (("posting_date", "Date", "date"), ("total_debit", "Amount", "currency"), ("user_remark", "What for", "data"))
	submit_label = "Record"
	new_label = "New expense"

	def fields(self):
		out = [
			Field("posting_date", "Date", "date", required=True, default=lambda d: nowdate()),
			Field("rx_amount", "Amount", "currency", required=True),
			Field("rx_expense_account", "Spent on", "link", required=True, options="Account", search=_expenses),
			Field("mode_of_payment", "Paid with", "link", required=True, options="Mode of Payment", search=_modes),
			Field("user_remark", "What for", "text", required=True),
		]
		if frappe.db.exists("DocType", "Rx Branch"):
			out.insert(4, Field("rx_branch", "Branch", "link", required=True, options="Rx Branch", search=_branches, default=lambda d: scope.my_branch()))
		return out

	def context(self):
		co = _company()
		return {"currency": frappe.get_cached_value("Company", co, "default_currency") if co else None}

	def list_filters(self):
		co = scope.default_company()
		accts = [a.name for a in expense_accounts(co)] if co else []
		return [["voucher_type", "=", "Journal Entry"], ["Journal Entry Account", "account", "in", accts or ["-"]]]

	def _rows(self, doc):
		debit = [a for a in doc.accounts if flt(a.debit_in_account_currency) > 0]
		credit = [a for a in doc.accounts if flt(a.credit_in_account_currency) > 0]
		return debit, credit

	def values_of(self, doc):
		v = super().values_of(doc)
		debit, credit = self.branch_rows(doc)
		if debit:
			v["rx_expense_account"] = debit[0].account
			v["rx_amount"] = flt(debit[0].debit_in_account_currency)
			v["rx_branch"] = scope.branch_of_cost_center(debit[0].cost_center)
		return v

	def apply(self, doc, values, lines):
		super().apply(doc, values, lines)
		co = _company(values)
		amount = flt(values.get("rx_amount"))
		if amount <= 0:
			frappe.throw(_("The amount must be more than 0."))
		acct = values.get("rx_expense_account")
		if acct not in {a.name for a in expense_accounts(co)}:
			frappe.throw(_("{0} isn't an expense account of {1}.").format(acct, co))
		pay = payment_account(values.get("mode_of_payment"), co)
		if not pay:
			frappe.throw(_("{0} has no account for {1}.").format(values.get("mode_of_payment"), co))
		branch = values.get("rx_branch")
		mine = scope.my_branches()
		if branch and mine is not None and branch not in mine:
			frappe.throw(_("Not your branch: {0}.").format(branch), frappe.PermissionError)
		cc = scope.branch_cost_center(branch) or frappe.get_cached_value("Company", co, "cost_center")
		doc.company = co
		doc.voucher_type = JE
		doc.title = (values.get("user_remark") or "").strip().splitlines()[0][:140] if values.get("user_remark") else None
		doc.set(
			"accounts",
			[
				{"account": acct, "debit_in_account_currency": amount, "cost_center": cc},
				{"account": pay, "credit_in_account_currency": amount, "cost_center": cc},
			],
		)

	def complex(self, doc):
		if why := super().complex(doc):
			return why
		debit, credit = self.branch_rows(doc)
		if doc.voucher_type != JE or len(doc.accounts) != 2 or len(debit) != 1 or len(credit) != 1:
			return _("It isn't a simple expense (one expense paid from one account).")
		if frappe.get_cached_value("Account", debit[0].account, "root_type") != "Expense":
			return _("It isn't an expense.")
		if any(a.party for a in doc.accounts):
			return _("It's paid to or from a party.")
		return None


DEF = Expense()
