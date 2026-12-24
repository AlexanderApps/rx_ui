"""Payment methods (/rx/payment-methods), on rx_setup's Rx Payment Method.

List        each way to pay at the till, in the order the POS shows it: its type (cash, bank,
            phone, general), whether each branch has its own (e.g. Adenta Cash, so each till
            balances on its own), the modes of payment and accounts rx_setup made for it, the
            balance in each account (for those who may see the ledger), how many tills offer it
Add         name, type, per branch or shared; then rx_setup's apply makes the modes of payment,
            their accounts and puts them on the tills (the owner's job: it runs for every branch)
Order       move up / down: the order of the buttons on the POS (applied the same way)
Changing an existing method's type or per-branch choice, or removing one, stays in Rx Setup:
its accounts already hold money.
Banks       the company's bank accounts (rx_setup's Rx Bank Account): bank, number, the default
            one, the account rx_setup made under Bank Accounts and its balance; add one (apply
            makes the account, the Bank and ERPNext's Bank Account). Where takings are banked
            (Transfer funds).
"""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import cint, flt

METHOD = "Rx Payment Method"
BANK = "Rx Bank Account"
TYPES = ("Cash", "Bank", "Phone", "General")


def _on() -> bool:
	return "rx_setup" in frappe.get_installed_apps() and bool(frappe.db.exists("DocType", METHOD))


def can_use(user: str | None = None) -> bool:
	return _on() and bool(frappe.has_permission(METHOD, "write", user=user))


def _can_apply() -> bool:
	from rx_setup.ui_api.setup_user import is_manager

	return is_manager()


def _need() -> None:
	if not can_use():
		frappe.throw(_("Payment methods are for the owner and accounts managers."), frappe.PermissionError)


def _company() -> str | None:
	name = frappe.db.get_single_value("Rx Setup Settings", "company_name")
	if name and frappe.db.exists("Company", name):
		return name
	from rx_ui import scope

	return scope.default_company()


@frappe.whitelist()
def overview() -> dict:
	_need()
	company = _company()
	methods = frappe.get_all(METHOD, fields=["name", "type", "per_branch", "display_order"], order_by="display_order asc, name asc")
	per_branch = {}
	for b, m, mop in frappe.db.sql("select parent, method, mode_of_payment from `tabRx Branch Payment` where parenttype = 'Rx Branch' order by parent"):
		per_branch.setdefault(m, []).append((b, mop))
	modes = {m.name: ([{"branch": b, "mode": mop} for b, mop in per_branch.get(m.name, [])] if m.per_branch else [{"branch": None, "mode": m.name}]) for m in methods}
	all_modes = [x["mode"] for rows in modes.values() for x in rows if x["mode"]]
	accounts = (
		dict(frappe.get_all("Mode of Payment Account", {"parent": ("in", all_modes), "company": company}, ["parent", "default_account"], as_list=True))
		if all_modes
		else {}
	)
	show_money = bool(frappe.has_permission("GL Entry", "read"))
	balances = {}
	if show_money and accounts:
		balances = dict(
			frappe.db.sql(
				"select account, sum(debit) - sum(credit) from `tabGL Entry` where is_cancelled = 0 and account in %s group by account",
				(tuple(set(accounts.values())),),
			)
		)
	tills = dict(frappe.db.sql("select mode_of_payment, count(distinct parent) from `tabPOS Payment Method` where parenttype = 'POS Profile' group by mode_of_payment")) if all_modes else {}
	out = []
	for m in methods:
		rows = []
		for x in modes[m.name]:
			acc = accounts.get(x["mode"])
			rows.append({**x, "account": acc, "balance": flt(balances.get(acc)) if show_money and acc else None, "tills": cint(tills.get(x["mode"])), "made": bool(frappe.db.exists("Mode of Payment", x["mode"]))})
		out.append({"name": m.name, "type": m.type, "per_branch": cint(m.per_branch), "display_order": cint(m.display_order), "modes": rows})
	return {"rows": out, "banks": _banks(company, show_money), "types": TYPES, "company": company, "can_apply": _can_apply(), "show_money": show_money, "currency": frappe.get_cached_value("Company", company, "default_currency") if company else None}


def _banks(company: str | None, show_money: bool) -> list[dict]:
	if not frappe.db.exists("DocType", BANK):
		return []
	abbr = frappe.get_cached_value("Company", company, "abbr") if company else None
	out = []
	for k in frappe.get_all(BANK, ["name", "bank", "account_no", "branch_code", "is_default"], order_by="display_order asc, creation asc"):
		acc = f"{k.name} - {abbr}" if abbr else None
		made = bool(acc and frappe.db.exists("Account", acc))
		bal = None
		if show_money and made:
			v = frappe.db.sql("select sum(debit) - sum(credit) from `tabGL Entry` where is_cancelled = 0 and account = %s", acc)
			bal = flt(v[0][0] if v else 0)
		out.append({"name": k.name, "bank": k.bank, "account_no": k.account_no, "branch_code": k.branch_code, "default": cint(k.is_default), "account": acc if made else None, "made": made, "balance": bal})
	return out


@frappe.whitelist(methods=["POST"])
def add_bank(values) -> dict:
	"""A company bank account; rx_setup checks it, then apply makes it (owner)."""
	_need()
	if not frappe.db.exists("DocType", BANK):
		frappe.throw(_("Update RxPharm Setup to add bank accounts here."))
	v = json.loads(values) if isinstance(values, str) else (values or {})
	name = " ".join((v.get("account_name") or "").split())
	bank = " ".join((v.get("bank") or "").split())
	if not name or not bank:
		frappe.throw(_("Give the account a name and its bank, e.g. GCB Current at GCB Bank."))
	if frappe.db.exists(BANK, name):
		frappe.throw(_("{0} is already a bank account.").format(name))
	last = cint(frappe.db.sql(f"select max(display_order) from `tab{BANK}`")[0][0])
	doc = frappe.get_doc(
		{
			"doctype": BANK,
			"account_name": name,
			"bank": bank,
			"account_no": v.get("account_no"),
			"branch_code": v.get("branch_code"),
			"is_default": cint(v.get("is_default")) or (0 if frappe.db.count(BANK) else 1),  # the first one is the default
			"display_order": last + 1,
		}
	).insert()
	return {"name": doc.name, "applying": _apply()}


def _apply() -> bool:
	if not _can_apply():
		return False
	try:
		from rx_setup.ui_api import api as setup_api

		setup_api.apply()
		return True
	except Exception:  # noqa: BLE001 -- saved; the tills follow at the next apply
		frappe.clear_messages()
		frappe.log_error(title="RxPharm Plus: apply payment methods")
		return False


@frappe.whitelist(methods=["POST"])
def add(values) -> dict:
	"""A new payment method; rx_setup checks the name, then apply makes it (owner)."""
	_need()
	v = json.loads(values) if isinstance(values, str) else (values or {})
	name = " ".join((v.get("method_name") or "").split())
	if not name:
		frappe.throw(_("Give the payment method a name, e.g. Mobile Money."))
	if frappe.db.exists(METHOD, name):
		frappe.throw(_("{0} is already a payment method.").format(name))
	if v.get("type") not in TYPES:
		frappe.throw(_("Choose its type."))
	last = cint(frappe.db.sql(f"select max(display_order) from `tab{METHOD}`")[0][0])
	doc = frappe.get_doc({"doctype": METHOD, "method_name": name, "type": v["type"], "per_branch": cint(v.get("per_branch")), "display_order": last + 1}).insert()
	return {"name": doc.name, "applying": _apply()}


@frappe.whitelist(methods=["POST"])
def reorder(names) -> dict:
	"""The POS button order: names top to bottom."""
	_need()
	names = json.loads(names) if isinstance(names, str) else (names or [])
	have = set(frappe.get_all(METHOD, pluck="name"))
	if set(names) != have:
		frappe.throw(_("The list changed meanwhile: open the page again."))
	for i, n in enumerate(names, start=1):
		if cint(frappe.db.get_value(METHOD, n, "display_order")) != i:
			d = frappe.get_doc(METHOD, n)
			d.display_order = i
			d.save()
	return {"applying": _apply()}
