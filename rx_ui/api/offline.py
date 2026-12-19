"""Offline sales (/rx/offline), with rx_setup's Rx POS Offline Issue: sales a POS Next till
made offline that the server couldn't save (Sync Failed: the error and the sale as the till
sent it, so it can be entered again), and offline sales saved with another batch than the
one picked (Batch Changed: what was picked and what was recorded).

A failure closes itself when the till's retry saves the sale; otherwise a manager fixes the
cause (usually stock) or enters the sale again, and marks it resolved with a note. Managers
only, as Rx Home's "Offline sales" tile, and only the branches they may see.
"""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import cint, flt

DOCTYPE = "Rx POS Offline Issue"


def can_use(user: str | None = None) -> bool:
	return frappe.db.exists("DocType", DOCTYPE) and bool(frappe.has_permission(DOCTYPE, "read", user=user or frappe.session.user))


def _need() -> None:
	if not can_use():
		frappe.throw(_("Offline sales are for managers."), frappe.PermissionError)


def _cart(text: str | None) -> dict:
	try:
		c = json.loads(text or "{}")
	except ValueError:
		return {}
	return {
		"items": [{"item_code": i.get("item_code"), "item_name": i.get("item_name") or i.get("item_code"), "qty": flt(i.get("qty")), "uom": i.get("uom"), "rate": flt(i.get("rate")), "batch_no": i.get("batch_no")} for i in c.get("items") or []],
		"payments": [{"mode": p.get("mode_of_payment"), "amount": flt(p.get("amount"))} for p in c.get("payments") or []],
		"posting_date": c.get("posting_date"),
	}


def _row(d, names: dict) -> dict:
	return {
		"name": d.name,
		"kind": d.kind,
		"status": d.status,
		"till": d.pos_profile,
		"branch": d.branch,
		"cashier": names.get(d.cashier) or d.cashier,
		"customer": d.customer,
		"total": flt(d.grand_total),
		"sold_on": str(d.sold_on) if d.sold_on else None,
		"attempts": cint(d.attempts),
		"last_try": str(d.last_try) if d.last_try else None,
		"error": d.error,
		"sales_invoice": d.sales_invoice,
		"note": d.note,
	}


@frappe.whitelist()
def listing() -> dict:
	_need()
	f = ["name", "kind", "status", "pos_profile", "branch", "cashier", "customer", "grand_total", "sold_on", "attempts", "last_try", "error", "sales_invoice", "note"]
	open_ = frappe.get_list(DOCTYPE, {"status": "Open"}, f, order_by="creation desc", limit_page_length=50)
	open_.sort(key=lambda r: r.kind != "Sync Failed")  # unsaved sales first
	done = frappe.get_list(DOCTYPE, {"status": "Resolved"}, f, order_by="modified desc", limit_page_length=10)
	names = dict(frappe.get_all("User", {"name": ("in", list({r.cashier for r in open_ + done if r.cashier}) or [""])}, ["name", "full_name"], as_list=True))
	return {"open": [_row(r, names) for r in open_], "done": [_row(r, names) for r in done], "desk_list_url": "/app/rx-pos-offline-issue"}


@frappe.whitelist()
def get(name: str) -> dict:
	_need()
	d = frappe.get_doc(DOCTYPE, name)
	d.check_permission("read")
	out = _row(d, {d.cashier: frappe.utils.get_fullname(d.cashier)} if d.cashier else {})
	out.update(
		{
			"cart": _cart(d.cart),
			"changes": [{"item_code": c.item_code, "item_name": c.item_name, "picked": c.picked_batch, "recorded": c.recorded_batch, "qty": flt(c.qty), "uom": c.uom, "reason": c.reason} for c in d.changes],
			"resolved_by": frappe.utils.get_fullname(d.resolved_by) if d.resolved_by else None,
			"resolved_on": str(d.resolved_on) if d.resolved_on else None,
			"can_resolve": d.status == "Open" and bool(frappe.has_permission(DOCTYPE, "write", doc=d)),
			"desk_url": f"/app/rx-pos-offline-issue/{frappe.utils.quote(d.name)}",
		}
	)
	return out


@frappe.whitelist(methods=["POST"])
def resolve(name: str, note: str | None = None, sales_invoice: str | None = None) -> dict:
	_need()
	d = frappe.get_doc(DOCTYPE, name)
	d.check_permission("write")
	if d.status != "Open":
		frappe.throw(_("{0} is already resolved.").format(name))
	if sales_invoice:
		if not frappe.db.exists("Sales Invoice", {"name": sales_invoice, "docstatus": 1}):
			frappe.throw(_("No submitted sale {0}.").format(sales_invoice))
		d.sales_invoice = sales_invoice
	note = (note or "").strip()
	if d.kind == "Sync Failed" and not (note or sales_invoice):
		frappe.throw(_("Say what was done: the sale entered again, or why it's not needed."))
	if note:
		d.note = ((d.note or "") + "\n" if d.note else "") + note
	d.status = "Resolved"
	d.save()
	return get(name)


def badge(user: str | None = None) -> int:
	if not can_use(user):
		return 0
	return len(frappe.get_list(DOCTYPE, {"status": "Open"}, pluck="name", user=user))
