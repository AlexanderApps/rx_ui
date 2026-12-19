"""Stock screens: item lookup / price check (/rx/lookup), stock count (/rx/count, on
rx_stock's counting: rx_stock.api) and write-off (/rx/write-off, rx_stock's Expired and
Damaged stock entries).

Lookup: a scan (barcode, batch number, item code) or a name finds the item; its card has
the selling prices of the person's tills, stock in their warehouses by batch and expiry,
the shelf location, and how much other branches hold (to ask them for it).
"""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, getdate, nowdate

from rx_ui import scope

SE = "Stock Entry"


def _has(app: str) -> bool:
	return app in frappe.get_installed_apps()


# ---- who may use what -----------------------------------------------------------------------------
def can_lookup(user: str | None = None) -> bool:
	return bool(frappe.has_permission("Item", "read", user=user or frappe.session.user))


def can_count(user: str | None = None) -> bool:
	if not _has("rx_stock"):
		return False
	from rx_stock.permissions import can_use

	return bool(can_use(user))


def can_write_off(user: str | None = None) -> bool:
	return _has("rx_stock") and bool(frappe.has_permission(SE, "create", user=user or frappe.session.user))


def _need(ok: bool, what: str):
	if not ok:
		frappe.throw(_("You can't use {0}.").format(what), frappe.PermissionError)


# ---- shared: items in a warehouse, batches ------------------------------------------------------------
def batches(item_code: str, warehouse: str, expired: bool = False) -> list[dict]:
	"""The item's batches with stock in the warehouse, earliest expiry first; expired ones
	only when asked (a write-off), flagged."""
	from erpnext.stock.doctype.batch.batch import get_batch_qty

	# for_stock_levels: ERPNext leaves expired batches out otherwise
	rows = get_batch_qty(item_code=item_code, warehouse=warehouse, for_stock_levels=expired) or []
	qty = {r["batch_no"]: flt(r["qty"]) for r in rows if flt(r.get("qty")) > 0}
	if not qty:
		return []
	today = getdate(nowdate())
	out = []
	for b in frappe.get_all("Batch", {"name": ("in", list(qty)), "disabled": 0}, ["name", "expiry_date"]):
		gone = bool(b.expiry_date and getdate(b.expiry_date) < today)
		if gone and not expired:
			continue
		out.append({"batch_no": b.name, "qty": qty[b.name], "expiry_date": str(b.expiry_date) if b.expiry_date else None, "expired": gone})
	out.sort(key=lambda b: (not b["expiry_date"], b["expiry_date"] or "", b["batch_no"]))
	return out


def stock_qty(item_code: str, warehouse: str) -> float:
	return flt(frappe.db.get_value("Bin", {"item_code": item_code, "warehouse": warehouse}, "actual_qty"))


def find_items(txt: str, warehouse: str | None = None, limit: int = 20) -> list[frappe._dict]:
	"""Items by barcode, batch number, item code or name (stock items, no templates). With a
	warehouse: only those with stock there."""
	txt = (txt or "").strip()
	if not txt:
		return []
	from erpnext.stock.utils import scan_barcode

	hit = scan_barcode(txt) or {}
	codes = [hit["item_code"]] if hit.get("item_code") else []
	if not codes and frappe.db.exists("Item", {"name": txt, "disabled": 0}):
		codes = [txt]
	f = {"disabled": 0, "is_stock_item": 1, "has_variants": 0}
	fields = ["name", "item_name", "stock_uom", "has_batch_no", "image"]
	if codes:
		rows = frappe.get_list("Item", filters={**f, "name": ("in", codes)}, fields=fields, limit_page_length=5)
	else:
		rows = frappe.get_list(
			"Item", filters=f, or_filters=[["name", "like", f"%{txt}%"], ["item_name", "like", f"%{txt}%"]],
			fields=fields, order_by="item_name asc", limit_page_length=limit,
		)
	for r in rows:
		r.scanned_batch = hit.get("batch_no") if codes and r.name == codes[0] else None
	if warehouse:
		rows = [r for r in rows if stock_qty(r.name, warehouse) > 0]
	return rows


# ---- item lookup / price check ------------------------------------------------------------------------
def _price_lists() -> list[str]:
	"""The selling price lists of the person's tills (POS profiles of their warehouses),
	then the default one."""
	mine = {w["name"] for w in scope.my_warehouses()}
	lists = []
	for p in frappe.get_all("POS Profile", {"disabled": 0}, ["warehouse", "selling_price_list"], order_by="name"):
		if p.selling_price_list and p.warehouse in mine and p.selling_price_list not in lists:
			lists.append(p.selling_price_list)
	default = frappe.db.get_single_value("Selling Settings", "selling_price_list")
	if default and default not in lists:
		lists.append(default)
	return lists


def _prices(item_code: str) -> list[dict]:
	lists = _price_lists()
	if not lists:
		return []
	today = getdate(nowdate())
	rows = frappe.get_all(
		"Item Price",
		{"item_code": item_code, "price_list": ("in", lists), "selling": 1},
		["price_list", "price_list_rate", "uom", "currency", "valid_from", "valid_upto"],
	)
	out = []
	for r in rows:
		if (r.valid_from and getdate(r.valid_from) > today) or (r.valid_upto and getdate(r.valid_upto) < today):
			continue
		out.append({"price_list": r.price_list, "rate": flt(r.price_list_rate), "uom": r.uom, "currency": r.currency})
	out.sort(key=lambda r: (lists.index(r["price_list"]), r["uom"] or ""))
	return out


def _shelf(warehouse: str, item_code: str) -> str | None:
	if not _has("rx_stock"):
		return None
	try:
		from rx_stock import count

		locs = count.shelf_locations(warehouse, [item_code])
		return count.label(locs, item_code) or None
	except Exception:  # noqa: BLE001 -- a location is a nicety
		return None


def _branches_holding(item_code: str, mine: set[str]) -> list[dict]:
	"""Other branches' sellable stock of the item (to ask them for it)."""
	if not frappe.db.exists("DocType", "Rx Branch Warehouse"):
		return []
	nfs = set()
	if frappe.get_meta("Warehouse").has_field("rx_not_for_sale"):
		nfs = set(frappe.get_all("Warehouse", {"rx_not_for_sale": 1}, pluck="name"))
	transit = set(frappe.get_all("Warehouse", {"warehouse_type": "Transit"}, pluck="name"))
	by: dict[str, float] = {}
	rows = frappe.get_all("Bin", {"item_code": item_code, "actual_qty": (">", 0)}, ["warehouse", "actual_qty"])
	branch_of = dict(frappe.get_all("Rx Branch Warehouse", {"parenttype": "Rx Branch"}, ["warehouse", "parent"], as_list=True))
	for r in rows:
		if r.warehouse in mine or r.warehouse in nfs or r.warehouse in transit:
			continue
		b = branch_of.get(r.warehouse)
		if b:
			by[b] = by.get(b, 0) + flt(r.actual_qty)
	names = dict(frappe.get_all("Rx Branch", ["name", "branch_name"], as_list=True))
	return sorted(({"branch": b, "label": names.get(b) or b, "qty": q} for b, q in by.items()), key=lambda x: -x["qty"])


def _item_rights(item_code: str, listed: set[str]) -> dict:
	"""Change price / Set shelf on the card. home: the person's own warehouse, for a shelf
	when it isn't among the ones holding stock (a new item)."""
	from rx_ui.api import items

	out = {"can_price": items.can_price(), "can_shelf": items.can_shelf(), "home": None}
	if out["can_shelf"]:
		wh = scope.default_warehouse([w["name"] for w in scope.my_warehouses()])
		if wh and wh not in listed:
			label = next((w["label"] for w in scope.my_warehouses() if w["name"] == wh), wh)
			out["home"] = {"warehouse": wh, "label": label, "shelf": _shelf(wh, item_code)}
	return out


@frappe.whitelist()
def lookup(code: str) -> dict:
	"""A scan or typed text: one item (its card), or several to choose from."""
	_need(can_lookup(), _("item lookup"))
	rows = find_items(code)
	if len(rows) == 1:
		return {"item": card(rows[0].name, rows[0].scanned_batch)}
	return {"matches": [{"item_code": r.name, "item_name": r.item_name} for r in rows]}


@frappe.whitelist()
def card(item_code: str, batch_no: str | None = None) -> dict:
	_need(can_lookup(), _("item lookup"))
	it = frappe.get_doc("Item", item_code)
	it.check_permission("read")
	soon = getdate(add_days(nowdate(), 90))
	whs = []
	mine = set()
	for w in scope.my_warehouses():
		mine.add(w["name"])
		qty = stock_qty(item_code, w["name"])
		if qty <= 0 and not it.has_batch_no:
			continue
		bs = batches(item_code, w["name"], expired=True) if it.has_batch_no else []
		for b in bs:
			b["soon"] = bool(b["expiry_date"] and not b["expired"] and getdate(b["expiry_date"]) <= soon)
		if qty <= 0 and not bs:
			continue
		whs.append({"warehouse": w["name"], "label": w["label"], "qty": qty, "batches": bs, "shelf": _shelf(w["name"], item_code)})
	return {
		"item_code": it.name,
		"item_name": it.item_name,
		"description": frappe.utils.strip_html(it.description or "")[:300] if it.description and it.description != it.item_name else None,
		"image": it.image,
		"stock_uom": it.stock_uom,
		"has_batch_no": cint(it.has_batch_no),
		"scanned_batch": batch_no,
		"prices": _prices(item_code),
		"warehouses": whs,
		"other_branches": _branches_holding(item_code, mine),
		"can_request": bool(frappe.has_permission("Material Request", "create")),
		**_item_rights(it.name, {w["warehouse"] for w in whs}),
		"desk_url": f"/app/item/{frappe.utils.quote(it.name)}",
	}


# ---- stock count: the counter's screen on rx_stock.api ----------------------------------------------------
def open_counts() -> int:
	if not can_count():
		return 0
	try:
		from rx_stock.api import open_sessions

		return len(open_sessions())
	except Exception:  # noqa: BLE001
		return 0


# ---- write-off ------------------------------------------------------------------------------------------
def _write_off_to(warehouse: str) -> str | None:
	from rx_stock.write_offs import write_off_warehouse

	return write_off_warehouse(warehouse)


def _sellable() -> list[dict]:
	return scope.my_warehouses()


@frappe.whitelist()
def write_off_context() -> dict:
	_need(can_write_off(), _("write-offs"))
	whs = [{**w, "to": _write_off_to(w["name"])} for w in _sellable()]
	return {
		"warehouses": whs,
		"default": scope.default_warehouse([w["name"] for w in whs]),
		"can_submit": bool(frappe.has_permission(SE, "submit")),
	}


@frappe.whitelist()
def expired(warehouse: str) -> list[dict]:
	"""Expired batches still in the warehouse (rx_stock.write_offs.expired_in)."""
	_need(can_write_off(), _("write-offs"))
	if warehouse not in {w["name"] for w in _sellable()}:
		frappe.throw(_("Not one of your warehouses: {0}").format(warehouse), frappe.PermissionError)
	from rx_stock.write_offs import expired_in

	names = {}
	out = []
	for r in expired_in([warehouse]):
		if r.item_code not in names:
			names[r.item_code] = frappe.get_cached_value("Item", r.item_code, ["item_name", "stock_uom"], as_dict=True) or {}
		n = names[r.item_code]
		out.append({"item_code": r.item_code, "item_name": n.get("item_name"), "uom": n.get("stock_uom"), "batch_no": r.batch_no, "expiry_date": str(r.expiry) if r.expiry else None, "qty": flt(r.qty)})
	return sorted(out, key=lambda r: (r["expiry_date"] or "", r["item_name"] or ""))


@frappe.whitelist()
def write_off_items(warehouse: str, txt: str = "") -> list[dict]:
	"""Items with stock in the warehouse, with all their batches (expired ones too)."""
	_need(can_write_off(), _("write-offs"))
	out = []
	for r in find_items(txt, warehouse):
		out.append(
			{
				"item_code": r.name, "item_name": r.item_name, "uom": r.stock_uom, "in_stock": stock_qty(r.name, warehouse),
				"has_batch_no": cint(r.has_batch_no), "batches": batches(r.name, warehouse, expired=True) if r.has_batch_no else [],
				"scanned_batch": r.scanned_batch,
			}
		)
	return out


def expired_count() -> int:
	"""For the badge: expired batches still in the person's sellable warehouses."""
	if not can_write_off():
		return 0
	try:
		from rx_stock.write_offs import expired_in

		return len(expired_in([w["name"] for w in _sellable()]))
	except Exception:  # noqa: BLE001
		return 0


@frappe.whitelist(methods=["POST"])
def write_off(warehouse: str, reason: str, lines, note: str | None = None) -> dict:
	"""Expired or damaged stock out of a sellable warehouse into the branch's Expired-Damaged
	one: rx_stock's "Expired" / "Damaged" Stock Entry (its reason, its loss posting).
	Submitted when the person may, else saved for a manager to submit."""
	_need(can_write_off(), _("write-offs"))
	if reason not in ("Expired", "Damaged"):
		frappe.throw(_("Write off as Expired or Damaged."))
	if warehouse not in {w["name"] for w in _sellable()}:
		frappe.throw(_("Not one of your warehouses: {0}").format(warehouse), frappe.PermissionError)
	to = _write_off_to(warehouse)
	if not to:
		frappe.throw(_("{0} has no Expired-Damaged warehouse to write off into.").format(warehouse))
	lines = json.loads(lines) if isinstance(lines, str) else (lines or [])
	lines = [frappe._dict(l) for l in lines if flt((l or {}).get("qty")) > 0]
	if not lines:
		frappe.throw(_("Nothing to write off: enter a quantity on at least one line."))
	flags = {r.name: r for r in frappe.get_all("Item", {"name": ("in", [l.item_code for l in lines])}, ["name", "stock_uom", "has_batch_no", "item_name"])}
	se = frappe.new_doc(SE)
	se.stock_entry_type = reason
	se.purpose = "Material Transfer"
	se.company = frappe.db.get_value("Warehouse", warehouse, "company")
	se.from_warehouse, se.to_warehouse = warehouse, to
	se.rx_write_off_reason = reason
	if note:
		se.remarks = note
	for l in lines:
		f = flags.get(l.item_code)
		if not f:
			frappe.throw(_("Unknown item {0}.").format(l.item_code))
		row = {"item_code": l.item_code, "qty": flt(l.qty), "uom": f.stock_uom, "stock_uom": f.stock_uom, "conversion_factor": 1,
			"transfer_qty": flt(l.qty), "s_warehouse": warehouse, "t_warehouse": to}
		if f.has_batch_no:
			if not l.get("batch_no"):
				frappe.throw(_("{0}: choose the batch.").format(f.item_name or l.item_code))
			row.update(batch_no=l.batch_no, use_serial_batch_fields=1)
		se.append("items", row)
	se.set_missing_values()
	se.insert()
	submitted = False
	if frappe.has_permission(SE, "submit", doc=se):
		se.submit()
		submitted = True
	return {"name": se.name, "submitted": submitted, "to": to, "desk_url": f"/app/stock-entry/{se.name}"}
