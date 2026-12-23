"""Cheques (/rx/cheques): customers' cheques from receipt to the bank (rx_setup.ui_api.cheques).

overview  the person's branches' cheques by where they are (in hand, deposited, cleared,
          bounced), the counts, and the bank accounts to deposit into
deposit   bank the ticked cheques (one transfer each, the slip as reference)
clear     the bank shows a deposited cheque
bounce    a cheque came back unpaid: its deposit and the receipt are cancelled, the invoices
          are owed again; the reason stays
Cheques are received in Receive payment (Cheque, with its number and date). Who: whoever may
create payment entries, at their branches; bouncing needs the right to cancel them.
"""

from __future__ import annotations

import json

import frappe
from frappe import _

from rx_ui.api.payments import PE, _branch, _branches


def _api():
	try:
		from rx_setup.ui_api import cheques

		return cheques
	except ImportError:
		return None


def can_use(user: str | None = None) -> bool:
	c = _api()
	return bool(c and c.enabled() and frappe.has_permission(PE, "create", user=user or frappe.session.user))


def _need():
	if not can_use():
		frappe.throw(_("Cheques are for accounts staff, once Rx Setup takes cheques."), frappe.PermissionError)


def _mine(name: str) -> dict:
	"""The cheque, if it's at one of the person's branches."""
	cc = frappe.db.get_value(PE, name, "cost_center")
	b = next((x for x in _branches() if x["cost_center"] == cc), None)
	if not b:
		frappe.throw(_("Not your branch's cheque: {0}").format(name), frappe.PermissionError)
	return b


def _to_bank() -> int:
	c = _api()
	return sum(1 for r in c.rows(cost_centers=[b["cost_center"] for b in _branches()], status="In hand") if (r["due_in"] or 0) <= 0)


def badge(user: str | None = None) -> int:
	"""Sidebar: cheques in hand that can be banked now."""
	return _to_bank() if can_use(user) else 0


def home_badge(user: str | None = None) -> dict | None:
	"""Rx Home tile: the same count."""
	n = badge(user)
	return {"count": n, "tone": "amber", "title": _("{0} cheques to bank").format(n)} if n else None


@frappe.whitelist()
def overview(status: str | None = None, branch: str | None = None) -> dict:
	_need()
	c = _api()
	bs = _branches()
	if branch:
		bs = [_branch(branch)]
	ccs = [b["cost_center"] for b in bs]
	every = c.rows(cost_centers=ccs, limit=1000)
	counts = {s: 0 for s in c.STATUSES}
	for r in every:
		counts[r["status"]] += 1
	branch_of = {b["cost_center"]: b["name"] for b in _branches()}
	shown = [{**r, "branch": branch_of.get(r["cost_center"])} for r in every if not status or r["status"] == status]
	companies = sorted({b["company"] for b in bs})
	labels = dict(frappe.get_all("Account", {"name": ("in", [r["bank"] for r in shown if r["bank"]] or [""])}, ["name", "account_name"], as_list=True))
	for r in shown:
		r["bank_label"] = labels.get(r["bank"], r["bank"])
	return {
		"rows": shown,
		"counts": counts,
		"banks": {co: c.banks(co) for co in companies},
		"branches": [{"value": b["name"], "label": b["name"]} for b in _branches() if b["name"]],
		"can_cancel": bool(frappe.has_permission(PE, "cancel")),
		"currency": frappe.get_cached_value("Company", companies[0], "default_currency") if companies else None,
	}


@frappe.whitelist(methods=["POST"])
def deposit(cheques, bank: str, slip: str, posting_date: str | None = None) -> dict:
	_need()
	names = json.loads(cheques) if isinstance(cheques, str) else (cheques or [])
	for n in names:
		_mine(n)
	made = _api().deposit(names, bank, slip, posting_date)
	return {"deposits": made}


@frappe.whitelist(methods=["POST"])
def clear(cheque: str, clearance_date: str | None = None) -> dict:
	_need()
	_mine(cheque)
	return {"deposit": _api().clear(cheque, clearance_date)}


@frappe.whitelist(methods=["POST"])
def bounce(cheque: str, reason: str) -> dict:
	_need()
	_mine(cheque)
	return _api().bounce(cheque, reason)
