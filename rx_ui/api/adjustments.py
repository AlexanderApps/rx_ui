"""Adjust stock (/rx/adjust): a quick correction of a few items, or opening stock, without a count.

Each is an ERPNext Stock Reconciliation with a reason (rx_stock.adjustments holds the rules).
Staff with stock access save it as a draft; a stock manager reviews and posts it. A line says
what's there (Set: the default) or adds or removes some (+/-: worked out from the stock when
it's posted). A batch can be new (made with its expiry). A cost per unit is asked for when the
item has none yet, and for opening stock (starting quantities for items the warehouse has never
held: its own adjustment).
"""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, get_fullname, nowdate

from rx_ui import scope
from rx_ui.api.stock import batches, find_items

SR = "Stock Reconciliation"
SET, CHANGE = "set", "change"
POSTED_DAYS = 60  # posted adjustments listed this long


def _S():
	from rx_stock import ui_api

	return ui_api


def can_use(user: str | None = None) -> bool:
	return "rx_stock" in frappe.get_installed_apps() and bool(_S().can_adjust(user))


def can_post(user: str | None = None) -> bool:
	return can_use(user) and bool(_S().can_post_adjustment(user))


def _need() -> None:
	if not can_use():
		frappe.throw(_("You can't adjust stock."), frappe.PermissionError)


def _mine() -> list[dict]:
	return scope.my_warehouses()


def _check_warehouse(warehouse: str) -> None:
	if warehouse not in {w["name"] for w in _mine()}:
		frappe.throw(_("Not one of your warehouses: {0}").format(warehouse), frappe.PermissionError)


def _label(warehouse: str | None) -> str:
	return (frappe.get_cached_value("Warehouse", warehouse, "warehouse_name") or warehouse or "") if warehouse else ""


def _rate(item_code: str, warehouse: str) -> float:
	"""The item's cost per unit in the warehouse now (0: none yet)."""
	return flt(frappe.db.get_value("Bin", {"item_code": item_code, "warehouse": warehouse}, "valuation_rate")) or flt(
		frappe.get_cached_value("Item", item_code, "valuation_rate")
	)


# ---- the screen's start -----------------------------------------------------------------------------
@frappe.whitelist()
def context() -> dict:
	_need()
	S = _S()
	whs = _mine()
	return {
		"warehouses": [{"name": w["name"], "label": w["label"]} for w in whs],
		"default": scope.default_warehouse([w["name"] for w in whs]),
		"reasons": [r for r in S.ADJUST_REASONS if r != S.ADJUST_OPENING],
		"opening_reason": S.ADJUST_OPENING,
		"can_post": can_post(),
	}


@frappe.whitelist()
def items(warehouse: str, txt: str = "", opening: int = 0) -> list[dict]:
	"""Items to adjust: any stock item (found stock may be of one the warehouse doesn't hold),
	with what's there by batch, the cost per unit and, for opening stock, whether it may."""
	_need()
	_check_warehouse(warehouse)
	S = _S()
	out = []
	for r in find_items(txt):
		history = S.has_history(r.name, warehouse)
		if cint(opening) and history:
			continue
		out.append(
			{
				"item_code": r.name,
				"item_name": r.item_name,
				"uom": r.stock_uom,
				"has_batch_no": cint(r.has_batch_no),
				"has_expiry": cint(frappe.get_cached_value("Item", r.name, "has_expiry_date")),
				"in_stock": S.on_hand(r.name, warehouse),
				"batches": batches(r.name, warehouse, expired=True) if r.has_batch_no else [],
				"rate": _rate(r.name, warehouse),
				"has_history": history,
				"scanned_batch": r.scanned_batch,
			}
		)
	out.sort(key=lambda i: i["in_stock"] <= 0)  # what's held here first (a scan finds one anyway)
	return out


# ---- drafts and posting ---------------------------------------------------------------------------------
def _lines(lines) -> list[frappe._dict]:
	lines = json.loads(lines) if isinstance(lines, str) else (lines or [])
	return [frappe._dict(l) for l in lines if l and l.get("item_code")]


def _doc(name: str | None):
	if not name:
		return frappe.new_doc(SR)
	doc = frappe.get_doc(SR, name)
	if not doc.get("rx_adjust_reason"):
		frappe.throw(_("{0} isn't a stock adjustment.").format(name))
	if doc.docstatus != 0:
		frappe.throw(_("{0} is already posted.").format(name))
	_check_warehouse(doc.set_warehouse)
	return doc


@frappe.whitelist(methods=["POST"])
def save(warehouse: str, reason: str, lines, note: str | None = None, name: str | None = None, opening: int = 0, post: int = 0) -> dict:
	"""Save the adjustment as a draft (anyone who may adjust) and, asked by a manager, post it.
	Each line: item_code, batch_no (new_batch + expiry_date for a new one), mode set (qty: what's
	there) or change (change: +/-), rate (cost per unit: needed when the item has none, and for
	opening stock)."""
	_need()
	_check_warehouse(warehouse)
	if cint(post) and not can_post():  # asked before anything's saved
		frappe.throw(_("A stock manager posts adjustments: save it as a draft for them."), frappe.PermissionError)
	S = _S()
	opening = cint(opening)
	if opening:
		reason = S.ADJUST_OPENING
	if reason not in S.ADJUST_REASONS:
		frappe.throw(_("Choose why stock is adjusted."))
	lines = _lines(lines)
	if not lines:
		frappe.throw(_("Add at least one item."))
	doc = _doc(name)
	doc.update(
		{
			"company": frappe.db.get_value("Warehouse", warehouse, "company"),
			"purpose": "Opening Stock" if opening else "Stock Reconciliation",
			"set_warehouse": warehouse,
			"set_posting_time": 0,  # posted at the moment it's posted
			"rx_adjust_reason": reason,
			"rx_adjust_note": (note or "").strip() or None,
		}
	)
	if cc := scope.warehouse_cost_center(warehouse):
		doc.cost_center = cc
	doc.set("items", [])
	seen = set()
	flags = {r.name: r for r in frappe.get_all("Item", {"name": ("in", [l.item_code for l in lines])}, ["name", "item_name", "has_batch_no", "is_stock_item"])}
	for l in lines:
		f = flags.get(l.item_code)
		if not f or not f.is_stock_item:
			frappe.throw(_("{0} isn't a stock item.").format(l.item_code))
		batch = (l.get("batch_no") or "").strip() or None
		if f.has_batch_no and not batch:
			frappe.throw(_("{0}: choose or enter the batch.").format(f.item_name))
		if f.has_batch_no and l.get("new_batch"):
			batch = S.ensure_batch(f.name, batch, l.get("expiry_date"))
		key = (f.name, batch)
		if key in seen:
			frappe.throw(_("{0}{1} is on two lines.").format(f.item_name, f" ({batch})" if batch else ""))
		seen.add(key)
		if opening and S.has_history(f.name, warehouse):
			frappe.throw(_("{0} has been in {1} before: correct it in an adjustment, not opening stock.").format(f.item_name, _label(warehouse)))
		row = {"item_code": f.name, "warehouse": warehouse}
		if batch:
			row.update(batch_no=batch if f.has_batch_no else None, use_serial_batch_fields=1)
		if l.get("mode") == CHANGE and not opening:
			change = flt(l.get("change"))
			if not change:
				continue
			row.update(rx_by_change=1, rx_change=change, qty=0)
		else:
			if l.get("qty") in (None, ""):
				frappe.throw(_("{0}: enter what's there.").format(f.item_name))
			if flt(l.qty) < 0:
				frappe.throw(_("{0}: what's there can't be below zero.").format(f.item_name))
			row["qty"] = flt(l.qty)
		rate = flt(l.get("rate"))
		if opening and rate <= 0:
			frappe.throw(_("{0}: enter the cost per unit (opening stock).").format(f.item_name))
		if rate > 0:
			row["valuation_rate"] = rate
		doc.append("items", row)
	if not doc.items:
		frappe.throw(_("Nothing changes: every line is as it is now."))
	doc.flags.ignore_permissions = True  # staff save drafts; posting is checked below
	from erpnext.stock.doctype.stock_reconciliation.stock_reconciliation import EmptyStockReconciliationItemsError

	try:
		doc.save()
	except EmptyStockReconciliationItemsError:
		frappe.throw(_("Nothing changes: every line is as it is now."))
	out = {"name": doc.name, "posted": False}
	if cint(post):
		out.update(_post(doc))
	return out


def _post(doc) -> dict:
	if not can_post():
		frappe.throw(_("A stock manager posts adjustments."), frappe.PermissionError)
	_check_warehouse(doc.set_warehouse)
	doc.flags.ignore_permissions = True
	doc.submit()
	return {"posted": True, "difference": flt(doc.difference_amount)}


@frappe.whitelist(methods=["POST"])
def post(name: str) -> dict:
	_need()
	return {"name": name, **_post(_doc(name))}


@frappe.whitelist(methods=["POST"])
def discard(name: str) -> None:
	_need()
	doc = _doc(name)
	if doc.owner != frappe.session.user and not can_post():
		frappe.throw(_("Only who made it, or a stock manager, can discard {0}.").format(name), frappe.PermissionError)
	frappe.delete_doc(SR, doc.name, ignore_permissions=True)


# ---- one adjustment, and the list --------------------------------------------------------------------------
@frappe.whitelist()
def adjustment(name: str) -> dict:
	"""An adjustment's lines with what's there now (a draft) or what it changed (posted)."""
	_need()
	doc = frappe.get_doc(SR, name)
	if not doc.get("rx_adjust_reason"):
		frappe.throw(_("{0} isn't a stock adjustment.").format(name))
	_check_warehouse(doc.set_warehouse)
	S = _S()
	draft = doc.docstatus == 0
	names = {i.name: i for i in frappe.get_all("Item", {"name": ("in", [r.item_code for r in doc.items] or [""])}, ["name", "item_name", "stock_uom", "has_batch_no"])}
	lines = []
	for r in doc.items:
		i = names.get(r.item_code) or frappe._dict()
		now = S.on_hand(r.item_code, r.warehouse, r.get("batch_no")) if draft else flt(r.current_qty)
		target = now + flt(r.rx_change) if r.get("rx_by_change") and draft else flt(r.qty)
		rate = flt(r.valuation_rate) or _rate(r.item_code, r.warehouse)
		lines.append(
			{
				"item_code": r.item_code,
				"item_name": i.item_name or r.item_code,
				"uom": i.stock_uom,
				"has_batch_no": cint(i.has_batch_no),
				"batch_no": r.get("batch_no"),
				"expiry_date": str(frappe.db.get_value("Batch", r.batch_no, "expiry_date") or "") or None if r.get("batch_no") else None,
				"mode": CHANGE if r.get("rx_by_change") else SET,
				"change": flt(r.rx_change) if r.get("rx_by_change") else None,
				"qty": flt(r.qty),
				"now": now,
				"target": target,
				"difference": target - now,
				"rate": flt(r.valuation_rate) if r.valuation_rate else None,
				"value": (target - now) * rate,
			}
		)
	return {
		"name": doc.name,
		"draft": draft,
		"opening": doc.purpose == "Opening Stock",
		"warehouse": doc.set_warehouse,
		"warehouse_label": _label(doc.set_warehouse),
		"reason": doc.rx_adjust_reason,
		"note": doc.rx_adjust_note,
		"made_by": get_fullname(doc.owner),
		"made_on": str(doc.creation)[:16],
		"posted_on": f"{doc.posting_date} {':'.join(str(doc.posting_time).split(':')[:2]).zfill(5)}" if not draft else None,
		"difference": flt(doc.difference_amount) if not draft else sum(l["value"] for l in lines),
		"lines": lines,
		"can_post": draft and can_post(),
		"can_edit": draft and (doc.owner == frappe.session.user or can_post()),
		"desk_url": f"/app/stock-reconciliation/{doc.name}",
	}


@frappe.whitelist()
def adjustments() -> dict:
	"""Drafts waiting to be posted, and those posted in the last 60 days, in my warehouses."""
	_need()
	mine = [w["name"] for w in _mine()]
	rows = frappe.get_all(
		SR,
		filters=[["rx_adjust_reason", "is", "set"], ["set_warehouse", "in", mine or ["-"]], ["docstatus", "<", 2]],
		or_filters=[["docstatus", "=", 0], ["posting_date", ">=", add_days(nowdate(), -POSTED_DAYS)]],
		fields=["name", "docstatus", "purpose", "rx_adjust_reason", "set_warehouse", "owner", "creation", "posting_date", "difference_amount"],
		order_by="creation desc",
		limit=200,
	)
	count = {}
	if rows:
		for r in frappe.get_all("Stock Reconciliation Item", {"parent": ("in", [x.name for x in rows]), "parenttype": SR}, ["parent"]):
			count[r.parent] = count.get(r.parent, 0) + 1
	out = {"drafts": [], "posted": [], "can_post": can_post()}
	for r in rows:
		row = {
			"name": r.name,
			"reason": r.rx_adjust_reason,
			"opening": r.purpose == "Opening Stock",
			"warehouse_label": _label(r.set_warehouse),
			"lines": count.get(r.name, 0),
			"made_by": get_fullname(r.owner),
			"on": str(r.posting_date if r.docstatus else r.creation)[:10],
			"difference": flt(r.difference_amount) if r.docstatus else None,
		}
		out["drafts" if r.docstatus == 0 else "posted"].append(row)
	return out


def badge() -> int:
	"""For a manager: drafts waiting to be posted in their warehouses."""
	try:
		if not can_post():
			return 0
		mine = [w["name"] for w in _mine()]
		return frappe.db.count(SR, {"rx_adjust_reason": ("is", "set"), "docstatus": 0, "set_warehouse": ("in", mine or ["-"])})
	except Exception:  # noqa: BLE001 -- a badge never breaks the page
		return 0
