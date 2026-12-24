"""Stock in and Repack (/rx/stock-in): two Stock Entries that the other screens don't make.

Stock in (Material Receipt): stock that arrives without a purchase — free or bonus goods
("buy 10 get 1"), samples and donations, or something else with a reason. Each line has its
batch and expiry (made if new, as Receive purchase does) and what it's worth a unit: free goods
and donations may come in at nothing (ERPNext's zero valuation), anything else needs a value,
suggested from the item's current cost here. Opening stock is left to Stock count (a Stock
Reconciliation), where ERPNext wants it.

Repack: one item, from one of its batches, broken into another item in the same warehouse — a
box into strips, a tin into loose tablets — where the two are separate items. The new item's
batch carries the old one's expiry; the value moves across (ERPNext's repack shares the cost
out over what's made).

Either can be switched off in Rx Setup → Stock Entry Types (Repack is off unless added there);
the screen then says so. Both go to the warehouse's branch cost center; submitted when the person may, else saved for a
manager.
"""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, nowdate

from rx_ui import scope

SE = "Stock Entry"
REASONS = ("Free / bonus goods", "Sample or donation", "Other")
FREE = ("Free / bonus goods", "Sample or donation")


def type_on(name: str) -> bool:
	"""Is this Stock Entry Type in use (rx_setup switches ERPNext's unused ones off)?"""
	if not frappe.db.exists("Stock Entry Type", name):
		return False
	if not frappe.get_meta("Stock Entry Type").has_field("disabled"):
		return True
	return not cint(frappe.db.get_value("Stock Entry Type", name, "disabled"))


def can_use(user: str | None = None) -> bool:
	return bool(frappe.has_permission(SE, "create", user=user or frappe.session.user)) and (type_on("Material Receipt") or type_on("Repack"))


def _need() -> None:
	if not can_use():
		frappe.throw(_("You can't bring stock in or repack."), frappe.PermissionError)


def _mine(warehouse: str) -> None:
	if warehouse not in {w["name"] for w in scope.my_warehouses()}:
		frappe.throw(_("Not one of your warehouses: {0}").format(warehouse), frappe.PermissionError)


def _lines(lines) -> list[frappe._dict]:
	lines = json.loads(lines) if isinstance(lines, str) else (lines or [])
	return [frappe._dict(l) for l in lines if l and flt(l.get("qty")) > 0]


def _flags(codes: list[str]) -> dict[str, frappe._dict]:
	return {
		r.name: r
		for r in frappe.get_all(
			"Item",
			{"name": ("in", codes or [""])},
			["name", "item_name", "stock_uom", "has_batch_no", "create_new_batch", "has_expiry_date", "is_stock_item", "disabled", "has_variants"],
		)
	}


def _cost(item_code: str, warehouse: str) -> float:
	"""A unit's value now: the warehouse's valuation, else the item's, else its last purchase."""
	return flt(
		frappe.db.get_value("Bin", {"item_code": item_code, "warehouse": warehouse}, "valuation_rate")
		or frappe.db.get_value("Item", item_code, "valuation_rate")
		or frappe.db.get_value("Item", item_code, "last_purchase_rate")
	)


def _entry(purpose: str, warehouse: str, note: str) -> frappe.model.document.Document:
	se = frappe.new_doc(SE)
	se.stock_entry_type = purpose
	se.purpose = purpose
	se.company = frappe.db.get_value("Warehouse", warehouse, "company")
	se.remarks = note
	return se


def _finish(se) -> dict:
	se.set_missing_values()
	se.insert()
	submitted = False
	if frappe.has_permission(SE, "submit", doc=se):
		se.submit()
		submitted = True
	return {"name": se.name, "submitted": submitted, "value": flt(se.total_incoming_value), "desk_url": f"/app/stock-entry/{se.name}"}


# ---- what the screen reads ------------------------------------------------------------------------
@frappe.whitelist()
def context() -> dict:
	_need()
	whs = scope.my_warehouses()
	return {
		"warehouses": whs,
		"default": scope.default_warehouse([w["name"] for w in whs]),
		"receipt": type_on("Material Receipt"),
		"repack": type_on("Repack"),
		"reasons": list(REASONS),
		"free": list(FREE),
		"can_submit": bool(frappe.has_permission(SE, "submit")),
		"currency": frappe.get_cached_value("Company", scope.default_company(), "default_currency") if scope.default_company() else None,
	}


@frappe.whitelist()
def items(warehouse: str, txt: str = "", in_stock: int = 0) -> list[dict]:
	"""Items by barcode, batch, code or name, with what they cost here; in_stock: only those
	with stock here, with their batches (what a repack starts from)."""
	_need()
	_mine(warehouse)
	from rx_ui.api.stock import batches, find_items, stock_qty

	rows = find_items(txt, warehouse if cint(in_stock) else None)
	flags = _flags([r.name for r in rows])
	out = []
	for r in rows:
		f = flags.get(r.name) or frappe._dict()
		out.append(
			{
				"item_code": r.name, "item_name": r.item_name, "uom": r.stock_uom, "in_stock": stock_qty(r.name, warehouse),
				"has_batch_no": cint(r.has_batch_no), "has_expiry_date": cint(f.has_expiry_date), "auto_batch": cint(f.create_new_batch),
				"batches": batches(r.name, warehouse) if r.has_batch_no and cint(in_stock) else [],
				"scanned_batch": r.scanned_batch, "rate": _cost(r.name, warehouse),
			}
		)
	return out


# ---- stock in -----------------------------------------------------------------------------------------
@frappe.whitelist(methods=["POST"])
def receive(warehouse: str, reason: str, lines, source: str | None = None, note: str | None = None) -> dict:
	"""Stock in: [{item_code, qty (stock units), rate, batch_no, expiry_date}]."""
	from rx_ui.api.receive import _batch

	_need()
	_mine(warehouse)
	reason = (reason or "").strip()
	if not reason:
		frappe.throw(_("Say why it's coming in."))
	lines = _lines(lines)
	if not lines:
		frappe.throw(_("Add what's coming in."))
	free = reason in FREE
	flags = _flags([l.item_code for l in lines])
	words = " · ".join(x for x in (_("Stock in: {0}").format(reason), _("From {0}").format(source.strip()) if (source or "").strip() else "", (note or "").strip()) if x)
	se = _entry("Material Receipt", warehouse, words)
	se.to_warehouse = warehouse
	cc = scope.warehouse_cost_center(warehouse)
	for l in lines:
		f = flags.get(l.item_code)
		if not f or f.disabled or f.has_variants or not f.is_stock_item:
			frappe.throw(_("{0} can't be stocked.").format(l.item_code))
		rate = flt(l.get("rate"))
		if rate < 0 or (rate == 0 and not free):
			frappe.throw(_("{0}: enter what a unit is worth (only free goods and donations come in at nothing).").format(f.item_name or f.name))
		row = {"item_code": f.name, "qty": flt(l.qty), "uom": f.stock_uom, "stock_uom": f.stock_uom, "conversion_factor": 1, "transfer_qty": flt(l.qty),
			"t_warehouse": warehouse, "basic_rate": rate, "set_basic_rate_manually": 1, "allow_zero_valuation_rate": 1 if rate == 0 else 0}
		if cc:
			row["cost_center"] = cc
		batch = _batch(f.name, l, f)
		if batch:
			row.update(batch_no=batch, use_serial_batch_fields=1)
		se.append("items", row)
	return _finish(se)


# ---- repack -----------------------------------------------------------------------------------------
@frappe.whitelist(methods=["POST"])
def repack(warehouse: str, from_item: str, from_qty: float, into, from_batch: str | None = None, note: str | None = None) -> dict:
	"""One item (and batch) broken into others in the same warehouse: into = [{item_code, qty,
	batch_no, expiry_date}]. A new batch takes the old one's expiry when none is given."""
	from rx_ui.api.batches import stock as batch_stock
	from rx_ui.api.receive import _batch
	from rx_ui.api.stock import stock_qty

	_need()
	_mine(warehouse)
	into = _lines(into)
	q = flt(from_qty)
	if q <= 0:
		frappe.throw(_("Enter how much is being repacked."))
	if not into:
		frappe.throw(_("Add what it's repacked into."))
	flags = _flags([from_item] + [l.item_code for l in into])
	src = flags.get(from_item)
	if not src or not src.is_stock_item:
		frappe.throw(_("Unknown item {0}.").format(from_item))
	if any(l.item_code == from_item for l in into):
		frappe.throw(_("Repack into another item: the same item in another unit is a unit of measure, not a repack."))
	expiry = None
	if src.has_batch_no:
		if not from_batch:
			frappe.throw(_("{0}: choose the batch being repacked.").format(src.item_name))
		have = batch_stock([warehouse], [from_batch]).get((from_batch, warehouse), 0)
		expiry = frappe.db.get_value("Batch", from_batch, "expiry_date")
		if expiry and getdate(expiry) < getdate(nowdate()):
			frappe.throw(_("Batch {0} has expired: write it off instead.").format(from_batch))
	else:
		have = stock_qty(from_item, warehouse)
	if q > have + 1e-9:
		frappe.throw(_("Only {0} {1} of {2} here.").format(frappe.format(have), src.stock_uom, from_batch or src.item_name))

	words = _("Repacked: {0} {1} {2}{3}").format(frappe.format(q), src.stock_uom, src.item_name, f" ({from_batch})" if from_batch else "")
	if (note or "").strip():
		words += " · " + note.strip()
	se = _entry("Repack", warehouse, words)
	cc = scope.warehouse_cost_center(warehouse)
	row = {"item_code": from_item, "qty": q, "uom": src.stock_uom, "stock_uom": src.stock_uom, "conversion_factor": 1, "transfer_qty": q, "s_warehouse": warehouse}
	if from_batch:
		row.update(batch_no=from_batch, use_serial_batch_fields=1)
	if cc:
		row["cost_center"] = cc
	se.append("items", row)
	for l in into:
		f = flags.get(l.item_code)
		if not f or f.disabled or f.has_variants or not f.is_stock_item:
			frappe.throw(_("{0} can't be stocked.").format(l.item_code))
		if f.has_batch_no and not l.get("expiry_date") and expiry:
			l.expiry_date = str(expiry)
		out = {"item_code": f.name, "qty": flt(l.qty), "uom": f.stock_uom, "stock_uom": f.stock_uom, "conversion_factor": 1, "transfer_qty": flt(l.qty),
			"t_warehouse": warehouse, "is_finished_item": 1}
		if cc:
			out["cost_center"] = cc
		batch = _batch(f.name, l, f)
		if batch:
			out.update(batch_no=batch, use_serial_batch_fields=1)
		se.append("items", out)
	return _finish(se)
