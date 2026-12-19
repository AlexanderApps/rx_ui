"""Purchase orders (/rx/purchase-orders): what to order, and the orders on their way.

  To order    rx_stock's purchase suggestions (Rx Stock Advice) for the person's branches,
              by supplier: tick, change a quantity, "Order" makes a draft Purchase Order
              (the simple form, rx_ui.forms.purchase_order) to check and place. The
              suggestions taken are marked Done, decided by the person.
  Orders      the branches' orders not yet in: drafts, waiting for approval, rejected,
              approved and on their way (late ones flagged), with Receive.

New orders and placing them (approval) are the simple form's job.
"""

from __future__ import annotations

from collections import defaultdict

import frappe
from frappe import _
from frappe.utils import add_days, flt, getdate, now_datetime, nowdate

from rx_ui import scope
from rx_ui.forms.purchase_order import DEF as PO_FORM

PO = "Purchase Order"
ADVICE = "Rx Stock Advice"


def can_use(user: str | None = None) -> bool:
	return bool(frappe.has_permission(PO, "read", user=user)) and PO_FORM.can_use(user)


def _mine() -> list[str]:
	return [w["name"] for w in scope.my_warehouses()]


def _advice_on() -> bool:
	return "rx_stock" in frappe.get_installed_apps() and bool(frappe.db.table_exists(ADVICE))


def _may_decide() -> bool:
	if not _advice_on():
		return False
	from rx_stock.demand.advice import DECIDERS

	return frappe.session.user == "Administrator" or bool(DECIDERS.get("Purchase", set()) & set(frappe.get_roles()))


def badge(user: str | None = None) -> int:
	"""Orders late (needed-by passed, not all in) at the person's branches."""
	if not can_use(user):
		return 0
	try:
		return len(_late(_mine()))
	except Exception:  # noqa: BLE001 -- a badge
		return 0


def _late(whs) -> list[str]:
	if not whs:
		return []
	return frappe.get_all(
		PO,
		{"docstatus": 1, "set_warehouse": ("in", whs), "per_received": ("<", 100), "status": ("not in", ("Closed", "Completed", "On Hold")), "schedule_date": ("<", nowdate())},
		pluck="name",
	)


def _advice_page() -> bool:
	from rx_ui.api.advice import can_use

	return can_use()


def _dismiss_options() -> dict:
	if not _advice_on():
		return {"reasons": [], "snooze_days": 14}
	from rx_stock.demand.advice import DISMISS_REASONS, SNOOZE_DAYS

	return {"reasons": list(DISMISS_REASONS), "snooze_days": SNOOZE_DAYS}


# ---- to order ------------------------------------------------------------------------------------
def _suggestions(whs: list[str]) -> list[dict]:
	if not _advice_on() or not whs:
		return []
	rows = frappe.get_all(
		ADVICE,
		{"advice_type": "Purchase", "status": "Open", "warehouse": ("in", whs)},
		["name", "item", "item_name", "branch", "warehouse", "supplier", "qty", "adjusted_qty", "uom", "stock_uom", "conversion_factor", "rate", "value", "priority", "reason", "days_cover", "position"],
		limit_page_length=0,
	)
	rank = {"Urgent": 0, "High": 1, "Normal": 2}
	rows.sort(key=lambda r: (rank.get(r.priority, 3), -(r.value or 0)))
	for r in rows:
		cf = flt(r.conversion_factor) or 1
		r.order_qty = (flt(r.adjusted_qty) or flt(r.qty)) / cf  # in the buying unit
		r.order_uom = r.uom or r.stock_uom
	return rows


@frappe.whitelist()
def board() -> dict:
	if not can_use():
		frappe.throw(_("You can't see purchase orders."), frappe.PermissionError)
	whs = _mine()
	sugg = _suggestions(whs)
	names = {s.supplier for s in sugg if s.supplier}
	labels = dict(frappe.get_all("Supplier", {"name": ("in", list(names) or [""])}, ["name", "supplier_name"], as_list=True))
	by = defaultdict(list)
	for s in sugg:
		by[s.supplier or ""].append(s)
	groups = [
		{"supplier": k or None, "supplier_name": labels.get(k) or k or None, "rows": v, "value": sum(flt(r.value) for r in v), "urgent": sum(1 for r in v if r.priority == "Urgent")}
		for k, v in by.items()
	]
	groups.sort(key=lambda g: (g["supplier"] is None, -g["urgent"], -g["value"]))
	wh_label = {w["name"]: w["label"] for w in scope.my_warehouses()}
	return {
		"suggestions": groups,
		"can_decide": _may_decide(),
		"advice": _advice_on() and bool(frappe.has_permission(ADVICE, "read")),
		"advice_page": _advice_page(),
		**_dismiss_options(),
		"orders": _orders(whs, wh_label),
		"warehouses": [{"value": w, "label": wh_label[w]} for w in whs],
		"workflow": PO_FORM.context()["workflow"],
		"today": nowdate(),
	}


@frappe.whitelist(methods=["POST"])
def order(names, supplier: str | None = None, qtys=None) -> dict:
	"""Suggestions -> one draft Purchase Order per warehouse (usually one), for the supplier
	(theirs, or the one chosen for suggestions without one). Returns the first order."""
	if not _may_decide():
		frappe.throw(_("You can't decide on purchase suggestions."), frappe.PermissionError)
	names = frappe.parse_json(names) if isinstance(names, str) else names or []
	qtys = frappe.parse_json(qtys) if isinstance(qtys, str) else qtys or {}
	whs = set(_mine())
	rows = [frappe.get_doc(ADVICE, n) for n in names]
	if not rows:
		frappe.throw(_("Pick what to order."))
	for r in rows:
		if r.advice_type != "Purchase" or r.status != "Open":
			frappe.throw(_("{0} was already decided.").format(r.item_name or r.item))
		if r.warehouse not in whs:
			frappe.throw(_("{0} isn't for one of your branches.").format(r.item_name or r.item), frappe.PermissionError)
	sup = {r.supplier for r in rows if r.supplier}
	if supplier:
		sup = {supplier}
	if len(sup) != 1:
		frappe.throw(_("One supplier per order: pick the supplier."))
	supplier = sup.pop()
	by_wh = defaultdict(list)
	for r in rows:
		by_wh[r.warehouse].append(r)
	made = []
	for wh, rs in by_wh.items():
		lead = 7
		lines = []
		for r in rs:
			cf = flt(r.conversion_factor) or 1
			q = flt(qtys.get(r.name)) if flt(qtys.get(r.name)) > 0 else (flt(r.adjusted_qty) or flt(r.qty)) / cf
			lines.append(frappe._dict(item_code=r.item, qty=q, rate=flt(r.rate) * cf or None))
			if r.profile:
				lead = max(lead, int(flt(frappe.db.get_value("Rx Demand Profile", r.profile, "lead_time")) or 0))
		values = {"supplier": supplier, "set_warehouse": wh, "schedule_date": add_days(nowdate(), lead)}
		doc = PO_FORM.new_doc(values, lines)
		PO_FORM.apply(doc, values, lines)
		for row, r in zip(doc.items, rs, strict=True):  # the buying unit the suggestion was in
			if r.uom and r.uom != row.uom:
				row.uom, row.conversion_factor = r.uom, flt(r.conversion_factor) or 1
		doc.calculate_taxes_and_totals()
		doc.insert()
		made.append(doc.name)
		for r in rs:
			r.update({"status": "Done", "decided_by": frappe.session.user, "decided_on": now_datetime()})
			r.flags.ignore_permissions = True
			r.save()
			r.add_comment("Info", _("Ordered on {0}.").format(doc.name))
	return {"orders": made, "first": made[0]}


# ---- orders on their way -------------------------------------------------------------------------
def _orders(whs: list[str], wh_label: dict) -> list[dict]:
	if not whs:
		return []
	fields = ["name", "supplier", "supplier_name", "transaction_date", "schedule_date", "grand_total", "currency", "status", "docstatus", "per_received", "set_warehouse", "owner", "modified"]
	has_wf = frappe.get_meta(PO).has_field("workflow_state")
	if has_wf:
		fields.append("workflow_state")
	rows = frappe.get_list(
		PO,
		filters={"set_warehouse": ("in", whs), "docstatus": ("<", 2), "status": ("not in", ("Closed", "Completed", "Delivered"))},
		or_filters=[["docstatus", "=", 0], ["per_received", "<", 100]],
		fields=fields,
		order_by="schedule_date asc, modified desc",
		limit_page_length=200,
	)
	# what the list lets through can still be closed to the person (user permissions on the
	# lines' cost centre): only orders they can open, so Receive and the form work
	rows = [r for r in rows if frappe.has_permission(PO, "read", doc=r.name)]
	today = getdate(nowdate())
	counts = dict(
		frappe.db.sql(
			"select parent, count(*) from `tabPurchase Order Item` where parent in %(n)s group by parent", {"n": tuple(r.name for r in rows) or ("",)}
		)
	)
	out = []
	for r in rows:
		state = r.get("workflow_state") if has_wf else None
		if r.docstatus == 0:
			stage = "rejected" if state == "Rejected" else "approval" if state == "Pending Approval" else "draft"
		else:
			stage = "coming"
		out.append({
			"name": r.name, "supplier": r.supplier, "supplier_name": r.supplier_name, "date": str(r.transaction_date),
			"needed_by": str(r.schedule_date) if r.schedule_date else None,
			"late": stage == "coming" and r.schedule_date and getdate(r.schedule_date) < today,
			"total": flt(r.grand_total), "currency": r.currency, "received": flt(r.per_received), "stage": stage,
			"state": state, "status": r.status, "lines": counts.get(r.name, 0),
			"warehouse": wh_label.get(r.set_warehouse, r.set_warehouse), "by": frappe.utils.get_fullname(r.owner),
		})
	return out
