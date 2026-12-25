"""Pick lists (/rx/pick-lists): the warehouse's lists of what to take from the shelves, for a
sales order (purpose Delivery) or a transfer request (Material Transfer), in the person's
warehouses. Open: drafts still being picked; Confirmed: picked, waiting to be delivered.

A draft can be changed here as the picker found the shelf, without the desk:
- the quantity picked of each line (in the stock unit, not more than asked; 0 takes the
  line off, so a short pick is delivered short);
- the batch taken (any batch of the item with that much in the line's warehouse, earliest
  expiry first);
then printed (Rx Pick List), confirmed (a sales order's: the step that moves the stock does
it too, rx_setup.sell_steps), or discarded. Lines changed here keep their place: the pick
list is marked "pick manually", so ERPNext doesn't lay the locations out again on save.
A transfer's pick list (a request's, or a draft's sent without one) is confirmed here or on the
transfer: "Confirm picked & send" sends exactly what was picked (rx_ui.api.transfers.send_picked).
"""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate

from rx_ui import scope

PL = "Pick List"
PURPOSES = {"Delivery": "Sales order", "Material Transfer": "Transfer request"}


def can_use(user: str | None = None) -> bool:
	return bool(frappe.has_permission(PL, "read", user=user or frappe.session.user))


def _need(ptype: str = "read", doc=None) -> None:
	if not frappe.has_permission(PL, ptype, doc=doc):
		frappe.throw(_("You can't do that with pick lists."), frappe.PermissionError)


def _mine() -> list[str]:
	return [w["name"] for w in scope.my_warehouses()]


def _names(state: str, txt: str = "") -> list[str]:
	whs = _mine()
	if not whs:
		return []
	cond = {"open": "p.docstatus = 0", "confirmed": "p.docstatus = 1 and p.status in ('Open', 'Partly Delivered')"}.get(state, "p.docstatus < 2")
	args = {"whs": whs, "txt": f"%{txt}%"}
	like = "and (p.name like %(txt)s or p.customer like %(txt)s or i.sales_order like %(txt)s or i.material_request like %(txt)s or i.item_name like %(txt)s)" if txt else ""
	return [
		r[0]
		for r in frappe.db.sql(
			f"""select p.name from `tabPick List` p join `tabPick List Item` i on i.parent = p.name
			where i.warehouse in %(whs)s and {cond} {like}
			group by p.name order by p.modified desc limit 100""",
			args,
		)
	]


def badge(user: str | None = None) -> int:
	"""Drafts waiting to be picked in the person's warehouses."""
	try:
		return len(_names("open"))
	except Exception:  # noqa: BLE001 -- a count never breaks the sidebar
		return 0


def _source(doc) -> dict:
	rows = doc.get("locations") or []
	sos = sorted({r.sales_order for r in rows if r.get("sales_order")})
	mrs = sorted({r.material_request for r in rows if r.get("material_request")} | ({doc.material_request} if doc.get("material_request") else set()))
	if sos:
		cust = doc.get("customer_name") or doc.get("customer") or frappe.db.get_value("Sales Order", sos[0], "customer_name")
		return {"kind": "Sales order", "names": sos, "who": cust, "to": f"/f/sales_order/{frappe.utils.quote(sos[0])}" if len(sos) == 1 else None}
	if mrs:
		return {"kind": "Transfer request", "names": mrs, "who": None, "to": f"/transfers/send/{frappe.utils.quote(mrs[0])}" if len(mrs) == 1 else None}
	if doc.get("rx_transfer"):
		draft = frappe.db.get_value("Stock Entry", doc.rx_transfer, "docstatus") == 0
		to = f"/transfers/push/{frappe.utils.quote(doc.rx_transfer)}" if draft else f"/transfers/arrive/{frappe.utils.quote(doc.rx_transfer)}?from=sent"
		return {"kind": "Transfer", "names": [doc.rx_transfer], "who": None, "to": to}
	return {"kind": PURPOSES.get(doc.purpose, doc.purpose), "names": [], "who": None, "to": None}


def _state(doc) -> str:
	if doc.docstatus == 0:
		return "Draft"
	return doc.status


@frappe.whitelist()
def pick_lists(state: str = "open", txt: str = "") -> dict:
	_need()
	rows = []
	for name in _names(state, txt or ""):
		doc = frappe.get_doc(PL, name)
		src = _source(doc)
		rows.append(
			{
				"name": doc.name,
				"state": _state(doc),
				"kind": src["kind"],
				"for": src["who"] or ", ".join(src["names"]),
				"sources": src["names"],
				"lines": len(doc.locations),
				"date": str(doc.creation)[:10],
			}
		)
	return {"rows": rows, "counts": {"open": len(_names("open")), "confirmed": len(_names("confirmed"))}}


def _batches(item: str, warehouse: str) -> list[dict]:
	"""The item's batches with stock in the warehouse, earliest expiry first; expired ones out."""
	from erpnext.stock.doctype.batch.batch import get_batch_qty

	qty: dict[str, float] = {}
	for r in get_batch_qty(warehouse=warehouse, item_code=item) or []:
		if r.get("batch_no") and flt(r.get("qty")) > 0:
			qty[r["batch_no"]] = qty.get(r["batch_no"], 0) + flt(r.get("qty"))
	if not qty:
		return []
	today = getdate(nowdate())
	out = []
	for b in frappe.get_all("Batch", {"name": ("in", list(qty)), "disabled": 0}, ["name", "expiry_date"]):
		if b.expiry_date and getdate(b.expiry_date) <= today:
			continue
		out.append({"batch_no": b.name, "qty": qty[b.name], "expiry": str(b.expiry_date) if b.expiry_date else None})
	out.sort(key=lambda r: (r["expiry"] is None, r["expiry"] or "", r["batch_no"]))
	return out


def _view(doc) -> dict:
	src = _source(doc)
	draft = doc.docstatus == 0
	can_edit = draft and bool(frappe.has_permission(PL, "write", doc=doc))
	lines = []
	for r in doc.locations:
		has_batch = bool(frappe.get_cached_value("Item", r.item_code, "has_batch_no"))
		lines.append(
			{
				"name": r.name,
				"item_code": r.item_code,
				"item_name": r.item_name or r.item_code,
				"warehouse": r.warehouse,
				"areas": r.get("rx_areas"),
				"batch_no": r.batch_no,
				"has_batch": has_batch,
				"qty": flt(r.stock_qty),  # what's asked, in the stock unit
				"picked": flt(r.picked_qty) if (r.picked_qty or not draft) else flt(r.stock_qty),
				"uom": r.stock_uom,
				"batches": _batches(r.item_code, r.warehouse) if can_edit and has_batch else [],
			}
		)
	q = f"doctype={frappe.utils.quote(PL)}&name={frappe.utils.quote(doc.name)}"
	return {
		"name": doc.name,
		"state": _state(doc),
		"purpose": doc.purpose,
		"source": src,
		"lines": lines,
		"can_edit": can_edit,
		# a sales order's pick list is confirmed here (its order delivers from it); a transfer's
		# is confirmed and sent at once
		"can_confirm": draft and doc.purpose == "Delivery" and bool(frappe.has_permission(PL, "submit", doc=doc)),
		"can_send": draft and doc.purpose == "Material Transfer" and bool(doc.get("material_request") or doc.get("rx_transfer")) and bool(frappe.has_permission(PL, "submit", doc=doc)),
		"can_discard": draft and bool(frappe.has_permission(PL, "delete", doc=doc)),
		"print_url": f"/printview?{q}&format=Rx%20Pick%20List&no_letterhead=1&trigger_print=1",
		"desk_url": f"/app/pick-list/{frappe.utils.quote(doc.name)}",
		"modified": str(doc.modified),
	}


def _doc(name: str, ptype: str = "read"):
	doc = frappe.get_doc(PL, name)
	_need(ptype, doc)
	mine = set(_mine())
	if any(r.warehouse not in mine for r in doc.locations if r.warehouse):
		frappe.throw(_("{0} picks from a warehouse that isn't yours.").format(name), frappe.PermissionError)
	return doc


@frappe.whitelist()
def get(name: str) -> dict:
	return _view(_doc(name))


@frappe.whitelist(methods=["POST"])
def save(name: str, lines, modified: str | None = None) -> dict:
	"""What was picked: each line's quantity (stock unit; 0 takes it off) and batch."""
	doc = _doc(name, "write")
	if doc.docstatus != 0:
		frappe.throw(_("{0} is already confirmed.").format(name))
	if modified and str(doc.modified) != str(modified):
		frappe.throw(_("{0} was changed by someone else since you opened it. Open it again.").format(name))
	got = {l["name"]: l for l in (json.loads(lines) if isinstance(lines, str) else lines or []) if l.get("name")}
	keep = []
	for r in doc.locations:
		l = got.get(r.name)
		if l is None:
			keep.append(r)
			continue
		picked = flt(l.get("picked"))
		if picked < 0:
			frappe.throw(_("{0}: the quantity picked can't be below 0.").format(r.item_name or r.item_code))
		if picked > flt(r.stock_qty) + 1e-9:
			frappe.throw(_("{0}: {1} picked is more than the {2} asked for.").format(r.item_name or r.item_code, picked, flt(r.stock_qty)))
		if picked == 0:
			continue  # not found on the shelf: off the list, delivered short
		batch = l.get("batch_no") or None
		if batch and batch != r.batch_no:
			if frappe.db.get_value("Batch", batch, "item") != r.item_code:
				frappe.throw(_("Batch {0} isn't {1}.").format(batch, r.item_name or r.item_code))
			have = next((b["qty"] for b in _batches(r.item_code, r.warehouse) if b["batch_no"] == batch), 0)
			if picked > have + 1e-9:
				frappe.throw(_("Only {0} of batch {1} in {2}.").format(have, batch, r.warehouse))
			r.batch_no = batch
		r.picked_qty = picked
		keep.append(r)
	if not keep:
		frappe.throw(_("Nothing would be left to pick: discard the pick list instead."))
	doc.set("locations", keep)
	doc.pick_manually = 1  # as changed here: ERPNext doesn't lay the locations out again
	doc.save()
	return _view(doc)


@frappe.whitelist(methods=["POST"])
def confirm(name: str, modified: str | None = None) -> dict:
	"""A sales order's pick list picked as it stands: submitted (its order's next step then
	delivers or invoices from it)."""
	doc = _doc(name, "submit")
	if doc.docstatus != 0 or doc.purpose != "Delivery":
		frappe.throw(_("{0} can't be confirmed here.").format(name))
	if modified and str(doc.modified) != str(modified):
		frappe.throw(_("{0} was changed by someone else since you opened it. Open it again.").format(name))
	doc.submit()
	return _view(doc)


@frappe.whitelist(methods=["POST"])
def discard(name: str) -> dict:
	"""A draft pick list deleted (a new one can be made from its order)."""
	doc = _doc(name, "delete")
	if doc.docstatus != 0:
		frappe.throw(_("{0} is already confirmed.").format(name))
	src = _source(doc)
	frappe.delete_doc(PL, name)
	return {"deleted": name, "back": src["to"]}
