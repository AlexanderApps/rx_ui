"""Stock advice (/rx/advice), with Rx Stock: the nightly suggestions for the person's
branches, to act on or put aside.

  Transfer   move stock between branches before one runs out (accept: a draft transfer
             request, Rx Stock's own)
  Expiry     batches that won't sell before they expire: move them to a branch that will
             sell them (accept: a draft transfer request), or take them on (attention:
             sell first, ask the supplier, mark down)
  Purchase   decided on Purchase orders (/rx/purchase-orders), where Dismiss is offered too

Dismiss takes Rx Stock's reasons and puts the suggestion aside for the snooze days (not
suggested again until then). Who may decide is Rx Stock's (DECIDERS by kind); only
suggestions to or from the person's warehouses are shown or decided.
"""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, nowdate

from rx_ui import scope

ADVICE = "Rx Stock Advice"
KINDS = ("Transfer", "Expiry", "Purchase")
FIELDS = [
	"name", "advice_type", "item", "item_name", "branch", "warehouse", "source_warehouse", "supplier", "batch_no", "expiry_date",
	"action", "qty", "adjusted_qty", "stock_uom", "uom", "conversion_factor", "value", "priority", "reason", "days_cover", "position", "status",
	"material_request",
]
RANK = {"Urgent": 0, "High": 1, "Normal": 2}


def _on() -> bool:
	return "rx_stock" in frappe.get_installed_apps() and bool(frappe.db.table_exists(ADVICE))


def may_decide(kind: str, user: str | None = None) -> bool:
	if not _on():
		return False
	from rx_stock.demand.advice import DECIDERS

	user = user or frappe.session.user
	return user == "Administrator" or bool(DECIDERS.get(kind, set()) & set(frappe.get_roles(user)))


def can_use(user: str | None = None) -> bool:
	return _on() and (may_decide("Transfer", user) or may_decide("Expiry", user))


def _need() -> None:
	if not can_use():
		frappe.throw(_("You can't decide on stock advice."), frappe.PermissionError)


def _whs() -> set[str]:
	return {w["name"] for w in scope.my_warehouses()}


def _mine(r, whs: set[str]) -> bool:
	return bool({r.warehouse, r.source_warehouse} & whs)


def _rows(kind: str, whs: set[str]) -> list:
	statuses = ("Open", "Accepted") if kind == "Expiry" else ("Open",)
	rows = frappe.get_all(ADVICE, {"advice_type": kind, "status": ("in", statuses)}, FIELDS, limit_page_length=0)
	rows = [r for r in rows if _mine(r, whs) or (kind == "Expiry" and not r.warehouse and r.branch in (scope.my_branches() or [r.branch]))]
	rows.sort(key=lambda r: (r.status != "Open", RANK.get(r.priority, 3), -(flt(r.value))))
	return rows


@frappe.whitelist()
def board() -> dict:
	_need()
	from rx_stock.demand.advice import DISMISS_REASONS, SNOOZE_DAYS

	whs = _whs()
	labels = {w["name"]: w["label"] for w in scope.my_warehouses()}
	out = {}
	for kind in ("Transfer", "Expiry"):
		rows = _rows(kind, whs) if may_decide(kind) else []
		for r in rows:
			r.move_qty = flt(r.adjusted_qty) or flt(r.qty)
			r.move_uom = r.stock_uom
			r.to = labels.get(r.warehouse) or r.warehouse
			r["from"] = labels.get(r.source_warehouse) or r.source_warehouse
			r.expiry_date = str(r.expiry_date) if r.expiry_date else None
			r.days_to_expiry = (getdate(r.expiry_date) - getdate(nowdate())).days if r.expiry_date else None
			r.attention = kind == "Expiry" and not r.warehouse
		out[kind] = rows
	last = frappe.db.sql(f"select max(computed_on) from `tab{ADVICE}`")[0][0]
	return {
		"transfer": out["Transfer"],
		"expiry": out["Expiry"],
		"can": {k: may_decide(k) for k in KINDS},
		"reasons": list(DISMISS_REASONS),
		"snooze_days": SNOOZE_DAYS,
		"computed_on": str(last) if last else None,
		"purchases": frappe.db.count(ADVICE, {"advice_type": "Purchase", "status": "Open", "warehouse": ("in", list(whs) or [""])}),
	}


def _check(names) -> list[str]:
	names = json.loads(names) if isinstance(names, str) else (names or [])
	if not names:
		frappe.throw(_("Pick the suggestions first."))
	whs = _whs()
	mine_b = scope.my_branches()
	for r in frappe.get_all(ADVICE, {"name": ("in", names)}, ["name", "item_name", "advice_type", "warehouse", "source_warehouse", "branch"]):
		if not may_decide(r.advice_type):
			frappe.throw(_("You can't decide on {0} suggestions.").format(_(r.advice_type.lower())), frappe.PermissionError)
		ok = _mine(r, whs) or (r.advice_type == "Expiry" and not r.warehouse and (mine_b is None or r.branch in mine_b))
		if not ok:
			frappe.throw(_("{0} isn't for one of your branches.").format(r.item_name), frappe.PermissionError)
	return names


@frappe.whitelist(methods=["POST"])
def accept(names, qtys=None) -> dict:
	"""Transfer and expiry suggestions -> Rx Stock's draft transfer requests (attention ones
	are taken on by the person)."""
	_need()
	names = _check(names)
	from rx_stock.demand.advice import accept as rx_accept

	made = rx_accept(names, qtys)
	return {"requests": made}


@frappe.whitelist(methods=["POST"])
def dismiss(names, reason: str, note: str | None = None, snooze_days: int | None = None) -> dict:
	"""Put suggestions aside: not suggested again for the snooze days."""
	if not _on():
		frappe.throw(_("Stock advice isn't installed."))
	names = _check(names)
	from rx_stock.demand.advice import SNOOZE_DAYS
	from rx_stock.demand.advice import dismiss as rx_dismiss

	days = cint(snooze_days) or SNOOZE_DAYS
	if days > 365:
		frappe.throw(_("Snooze for a year at most."))
	return {"dismissed": rx_dismiss(names, reason, note, days)}


def badge(user: str | None = None) -> int:
	"""Urgent transfer and expiry suggestions at the person's branches."""
	try:
		if not can_use(user):
			return 0
		whs = _whs()
		return sum(1 for k in ("Transfer", "Expiry") if may_decide(k, user) for r in _rows(k, whs) if r.status == "Open" and r.priority == "Urgent")
	except Exception:  # noqa: BLE001 -- a badge
		return 0
