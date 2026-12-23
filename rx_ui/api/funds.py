"""Transfer funds: move money between the business's own accounts (a branch's cash or MoMo to
the bank, cash to head office). One Payment Entry, type Internal Transfer, on the branch's
cost center, so Payments by Method shows it as a Transfer (out of one way to pay, into the
other) and bank reconciliation finds it.

From: one of the branch's ways to pay (rx_ui.api.payments.modes), with its balance at the
branch. To: any other Bank or Cash account of the company. A reference (bank slip, MoMo
transaction) is needed when either side is a bank account. Who: whoever may create Payment
Entries, at their branches; submitted when they may submit, else saved for a manager.
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate

from rx_ui.api.payments import PE, _branch, _branches, modes


def can_use(user: str | None = None) -> bool:
	return bool(frappe.has_permission(PE, "create", user=user or frappe.session.user))


def _need():
	if not can_use():
		frappe.throw(_("You can't transfer funds."), frappe.PermissionError)


def _balance(account: str, cost_center: str | None) -> float:
	"""What the account holds at the branch: its ledger to today on the branch's cost center
	(ERPNext's get_balance_on ignores the cost center on balance sheet accounts). A shared
	account (one Mobile Money for every branch) splits this way; a branch's own cash is whole."""
	cond, args = "", {"a": account, "d": nowdate()}
	if cost_center:
		cond, args["cc"] = " and cost_center = %(cc)s", cost_center
	v = frappe.db.sql(
		f"""select sum(debit) - sum(credit) from `tabGL Entry`
		where account = %(a)s and is_cancelled = 0 and posting_date <= %(d)s{cond}""",
		args,
	)
	return flt(v[0][0] if v else 0, 2)


def _destinations(company: str) -> list[dict]:
	"""The company's Bank and Cash accounts (not groups, not frozen), banks first."""
	rows = frappe.get_all(
		"Account",
		{"company": company, "is_group": 0, "account_type": ("in", ["Bank", "Cash"]), "freeze_account": ("!=", "Yes"), "disabled": 0},
		["name", "account_name", "account_type"],
		order_by="account_name",
	)
	# not a clearing account behind a 'General' way to pay (Pay on Delivery): money isn't kept there
	clearing = set(
		frappe.get_all(
			"Mode of Payment Account",
			{"company": company, "parent": ("in", frappe.get_all("Mode of Payment", {"type": "General"}, pluck="name") or [""])},
			pluck="default_account",
		)
	)
	try:
		from rx_setup.ui_api import cheques

		clearing.add(cheques.account(company))  # Cheques in Hand: filled by receiving cheques only
	except ImportError:
		pass
	rows = [a for a in rows if a.name not in clearing]
	rows.sort(key=lambda a: a.account_type != "Bank")
	return [{"account": a.name, "label": a.account_name, "type": a.account_type} for a in rows]


@frappe.whitelist()
def context() -> dict:
	"""The person's branches, each with its ways to pay (and balance there) and where money
	can go; the working branch first chosen."""
	_need()
	from rx_ui import scope

	out = []
	for b in _branches():
		# cheques are banked one by one from the Cheques screen, not moved as a lump here
		ways = [{**m, "balance": _balance(m["account"], b["cost_center"])} for m in modes(b) if not m.get("cheque")]
		out.append(
			{
				"name": b["name"],
				"company": b["company"],
				"currency": frappe.get_cached_value("Company", b["company"], "default_currency"),
				"from": ways,
				"to": _destinations(b["company"]),
			}
		)
	mine = scope.my_branch()
	return {"branches": out, "default": mine if any(b["name"] == mine for b in out) else (out[0]["name"] if out else None)}


@frappe.whitelist()
def transfer(branch: str | None, mode: str, to_account: str, amount, reference_no: str | None = None, reference_date: str | None = None, note: str | None = None) -> dict:
	"""Move amount from the branch's way to pay `mode` to `to_account`."""
	_need()
	amount = flt(amount, 2)
	if amount <= 0:
		frappe.throw(_("The amount must be more than 0."))
	b = _branch(branch)
	way = next((m for m in modes(b) if m["mode"] == mode and not m.get("cheque")), None)
	if not way:
		frappe.throw(_("{0} isn't a way to pay at {1}.").format(mode, b["name"] or b["company"]))
	dest = next((d for d in _destinations(b["company"]) if d["account"] == to_account), None)
	if not dest:
		frappe.throw(_("{0} isn't a bank or cash account of {1}.").format(to_account, b["company"]))
	if dest["account"] == way["account"]:
		frappe.throw(_("Choose another account to move the money to: it's already in {0}.").format(to_account))
	ref = (reference_no or "").strip() or None
	from_bank = frappe.get_cached_value("Account", way["account"], "account_type") == "Bank"
	if (from_bank or dest["type"] == "Bank") and not ref:
		frappe.throw(_("A transfer to or from a bank account needs its reference: the bank slip or transaction number."))
	when = getdate(reference_date) if reference_date else getdate(nowdate())
	if when > getdate(nowdate()):
		frappe.throw(_("The reference date can't be in the future."))

	pe = frappe.new_doc(PE)
	pe.payment_type = "Internal Transfer"
	pe.company = b["company"]
	pe.posting_date = nowdate()
	pe.mode_of_payment = mode
	pe.paid_from = way["account"]
	pe.paid_to = dest["account"]
	pe.paid_amount = pe.received_amount = amount
	pe.cost_center = b["cost_center"]
	pe.reference_no = ref
	pe.reference_date = when if ref else None
	pe.remarks = (note or "").strip() or _("Transfer from {0} to {1}").format(mode, dest["label"])
	pe.set_missing_values()
	cur = frappe.get_cached_value("Company", b["company"], "default_currency")
	if {pe.paid_from_account_currency, pe.paid_to_account_currency} != {cur}:
		frappe.throw(_("Transfers in another currency are made in the desk."))
	pe.source_exchange_rate = pe.target_exchange_rate = 1
	pe.set_amounts()
	pe.insert()
	submitted = False
	if frappe.has_permission(PE, "submit", doc=pe):
		pe.submit()
		submitted = True
	return {"name": pe.name, "submitted": submitted, "amount": amount, "from": mode, "to": dest["label"], "balance": _balance(way["account"], b["cost_center"])}
