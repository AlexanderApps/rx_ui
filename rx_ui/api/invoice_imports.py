"""Import a supplier's invoice (/rx/invoice-imports), with Rx Stock: their PDF, photo or
spreadsheet read into Rx Stock's Rx Invoice Import, reviewed line by line, and approved into
the documents the purchasing flow needs (an order chosen or made from it, then a draft
receipt, or an invoice that receives). The draft opens in Receive purchase to be checked and
received (rx_ui.api.receive.draft). Rx Stock does the reading, matching, checks and the
documents; this is the short way through it.

listing       imports waiting (reading, to review, waiting for the order's approval), then the
              latest approved or rejected
start         a new import from an uploaded file (the supplier, or an order, if known), read
              at once for a spreadsheet, in the background for a PDF or photo
get           one import: the supplier, invoice no. and date, warnings, the lines with their
              checks and the items they could be, what approving makes, the documents made
save          the reviewer's changes (header and lines), the checks worked out again
approve       save, then Rx Stock's approve (with the order chosen, or one made from it)
approve_order the waiting order approved here (its approver); reject; create an item

Teaching the columns of an unusual layout is in the desk (the import's form).
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import cint, flt

from rx_ui import scope

DOCTYPE = "Rx Invoice Import"
WAITING = ("Draft", "Reading", "Needs Review", "Waiting for Order Approval")
PO, PR, PI = "Purchase Order", "Purchase Receipt", "Purchase Invoice"


def can_use(user: str | None = None) -> bool:
	if "rx_stock" not in frappe.get_installed_apps() or not frappe.db.exists("DocType", DOCTYPE):
		return False
	from rx_stock import ui_api

	if not hasattr(ui_api, "can_import"):
		return False  # an older rx_stock: the import stays in the desk
	user = user or frappe.session.user
	return ui_api.can_import(user) and bool(frappe.has_permission(DOCTYPE, "create", user=user))


def _need() -> None:
	if not can_use():
		frappe.throw(_("You can't import supplier invoices."), frappe.PermissionError)


def _api():
	from rx_stock import ui_api

	return ui_api


def _json(v, default=None):
	return frappe.parse_json(v) if isinstance(v, str) else (v if v is not None else default)


def _q(v: str) -> str:
	return frappe.utils.quote(v)


# ---- the list -----------------------------------------------------------------------------------------
@frappe.whitelist()
def listing() -> dict:
	_need()
	fields = ["name", "status", "supplier", "supplier_text", "invoice_no", "invoice_date", "creation", "modified", "purchase_order", "purchase_receipt", "purchase_invoice"]
	waiting = frappe.get_list(DOCTYPE, {"status": ("in", WAITING)}, fields, order_by="creation desc", limit_page_length=30)
	done = frappe.get_list(DOCTYPE, {"status": ("in", ("Approved", "Rejected"))}, fields, order_by="modified desc", limit_page_length=10)
	rows = waiting + done
	names = [r.name for r in rows]
	sums = {
		p: (cint(n), flt(t))
		for p, n, t in frappe.db.sql(
			"select parent, count(*), sum(qty * rate) from `tabRx Invoice Import Line` where parent in %(p)s group by parent", {"p": names or [""]}
		)
	}
	sup = dict(frappe.get_all("Supplier", {"name": ("in", list({r.supplier for r in rows if r.supplier}) or [""])}, ["name", "supplier_name"], as_list=True))
	for r in rows:
		r.who = sup.get(r.supplier) or r.supplier or r.supplier_text or _("Supplier not known yet")
		r.lines, r.total = sums.get(r.name, (0, 0.0))
		r.creation = str(r.creation)
		r.invoice_date = str(r.invoice_date) if r.invoice_date else None
	co = scope.default_company()
	return {
		"waiting": waiting,
		"done": done,
		"currency": frappe.get_cached_value("Company", co, "default_currency") if co else None,
		"desk_list_url": "/app/rx-invoice-import",
	}


@frappe.whitelist(methods=["POST"])
def start(file_url: str, supplier: str | None = None, purchase_order: str | None = None) -> dict:
	"""A new import of an uploaded invoice, read straight away. From an order: its supplier,
	and that order offered first when approving."""
	_need()
	f = frappe.db.get_value("File", {"file_url": file_url}, ["name", "owner"], as_dict=True)
	if not f or (f.owner != frappe.session.user and not frappe.has_permission("File", "read", f.name)):
		frappe.throw(_("Upload the invoice again."))
	if purchase_order:
		po = frappe.get_doc(PO, purchase_order)
		po.check_permission("read")
		supplier = po.supplier
	doc = frappe.new_doc(DOCTYPE)
	doc.supplier = supplier or None
	doc.purchase_order = purchase_order or None
	doc.file = file_url
	doc.status = "Draft"
	doc.warehouse = scope.default_warehouse([w["name"] for w in scope.my_warehouses()])
	doc.insert()
	file = frappe.get_doc("File", f.name)
	if not file.attached_to_name:  # the upload, now the import's own file
		file.attached_to_doctype, file.attached_to_name = DOCTYPE, doc.name
		file.save(ignore_permissions=True)
	_api().read_invoice_file(doc.name)
	return get(doc.name)


# ---- one import -----------------------------------------------------------------------------------------
def _candidates(text: str | None) -> list[dict]:
	"""'CODE (92%), …' as choices with the items' names."""
	out = []
	for part in (text or "").split(", "):
		code, _sep, rest = part.strip().partition(" (")
		if code:
			out.append({"value": code, "score": rest.rstrip(")")})
	names = dict(frappe.get_all("Item", {"name": ("in", [o["value"] for o in out] or [""])}, ["name", "item_name"], as_list=True))
	return [{"value": o["value"], "label": names.get(o["value"]) or o["value"], "score": o["score"], "description": f"{o['value']} · {o['score']}"} for o in out if o["value"] in names]


def _units(codes: list[str]) -> dict[str, list[str]]:
	"""Each item's units: its stock unit first, then its conversions."""
	if not codes:
		return {}
	out = {c: [u] for c, u in frappe.get_all("Item", {"name": ("in", codes)}, ["name", "stock_uom"], as_list=True)}
	for parent, uom in frappe.get_all("UOM Conversion Detail", {"parent": ("in", codes), "parenttype": "Item"}, ["parent", "uom"], as_list=True):
		if uom not in out.setdefault(parent, []):
			out[parent].append(uom)
	return out


def _doc_link(dt: str, name: str, docstatus: int | None) -> dict:
	"""Where a document made from the import opens here: an order in its form, a draft
	delivery in Receive (to check and receive), the rest read-only."""
	receiving = dt == PR or (dt == PI and cint(frappe.db.get_value(PI, name, "update_stock")))
	if dt == PO:
		return {"to": f"/f/purchase_order/{_q(name)}"}
	if receiving and docstatus == 0:
		return {"to": f"/receive?draft={_q(name)}", "receive": True}
	if dt == PR:
		return {"to": f"/doc/purchase-receipt/{_q(name)}"}
	return {"to": f"/f/supplier_invoice/{_q(name)}"}


@frappe.whitelist()
def get(name: str) -> dict:
	_need()
	doc = frappe.get_doc(DOCTYPE, name)
	doc.check_permission("read")
	api = _api()
	blocking = tuple(api.INVOICE_BLOCKING) + ("Choose an item",)
	units = _units(list({r.item_code for r in doc.items if r.item_code}))
	lines = []
	for r in doc.items:
		checks = [c for c in (r.checks or "").split("\n") if c]
		lines.append(
			{
				"name": r.name,
				"idx": r.idx,
				"description": r.description,
				"supplier_code": r.supplier_code,
				"item_code": r.item_code,
				"item_name": r.item_name or (frappe.db.get_value("Item", r.item_code, "item_name") if r.item_code else None),
				"qty": flt(r.qty),
				"uom": r.uom,
				"uoms": units.get(r.item_code, []),
				"rate": flt(r.rate),
				"line_total": flt(r.line_total) or None,
				"batch_no": r.batch_no or "",
				"expiry_date": str(r.expiry_date) if r.expiry_date else "",
				"checks": [{"text": c, "blocking": c.startswith(blocking)} for c in checks],
				"confidence": flt(r.confidence),
				"matched_by": r.match_method,
				"candidates": _candidates(r.candidates),
			}
		)
	editable = doc.status == "Needs Review" and bool(frappe.has_permission(DOCTYPE, "write", doc=doc))
	flow = None
	if editable:
		f = api.invoice_flow(doc.name)
		orders = [
			{"name": o["name"], "date": str(o.get("transaction_date") or ""), "grand_total": flt(o.get("grand_total")), "state": o.get("workflow_state") or o.get("status"), "matched": cint(o.get("matched")), "lines": cint(o.get("lines"))}
			for o in f.get("orders") or []
		]
		if doc.purchase_order and doc.purchase_order not in [o["name"] for o in orders] and frappe.db.get_value(PO, doc.purchase_order, "docstatus") == 1:
			# the order it was started from, even before its lines are matched
			p = frappe.db.get_value(PO, doc.purchase_order, ["transaction_date", "grand_total", "status"], as_dict=True)
			orders.insert(0, {"name": doc.purchase_order, "date": str(p.transaction_date), "grand_total": flt(p.grand_total), "state": p.status, "matched": 0, "lines": 0})
		flow = {"order": bool(f.get("order")), "steps": f.get("steps"), "flow": f.get("flow"), "orders": orders}
	chain = api.invoice_chain(doc.name)
	docs = [{**x, "label": _(x["doctype"]), **_doc_link(x["doctype"], x["name"], x.get("docstatus"))} for x in chain.get("docs") or []]
	if doc.status in ("Draft", "Reading", "Needs Review"):
		docs = []  # nothing made yet (an order it was started from is only offered)
	sup_name = frappe.db.get_value("Supplier", doc.supplier, "supplier_name") if doc.supplier else None
	total = sum(flt(x["qty"]) * flt(x["rate"]) for x in lines)
	co = scope.default_company()
	return {
		"name": doc.name,
		"status": doc.status,
		"supplier": doc.supplier,
		"supplier_name": sup_name,
		"supplier_text": doc.supplier_text,
		"invoice_no": doc.invoice_no or "",
		"invoice_date": str(doc.invoice_date) if doc.invoice_date else "",
		"invoice_discount": flt(doc.invoice_discount),
		"purchase_order": doc.purchase_order,
		"warehouse": doc.warehouse,
		"warnings": [w for w in (doc.warnings or "").split("\n") if w],
		"lines": lines,
		"total": flt(total, 2),
		"currency": frappe.get_cached_value("Company", co, "default_currency") if co else None,
		"editable": editable,
		"flow": flow,
		"docs": docs,
		"steps": chain.get("steps"),
		"can_approve_order": bool(chain.get("can_approve")),
		"can_create_item": bool(frappe.has_permission("Item", "create")),
		"file": doc.file,
		"desk_url": f"/app/rx-invoice-import/{_q(doc.name)}",
		"modified": str(doc.modified),
	}


HEADER = ("supplier", "invoice_no", "invoice_date", "invoice_discount")
LINE = ("item_code", "qty", "uom", "rate", "batch_no", "expiry_date")


def _clean(header, lines) -> tuple[dict, list]:
	header = _json(header, {}) or {}
	lines = _json(lines, []) or []
	h = {k: header[k] for k in HEADER if k in header}
	ls = []
	for x in lines:
		row = {"name": x.get("name")}
		if x.get("remove"):
			row["remove"] = 1
		else:
			row.update({k: x[k] for k in LINE if k in x})
			if "qty" in row:
				row["qty"] = flt(row["qty"])
			if "rate" in row:
				row["rate"] = flt(row["rate"])
		ls.append(row)
	return h, ls


@frappe.whitelist(methods=["POST"])
def save(name: str, header=None, lines=None) -> dict:
	"""The reviewer's changes; the checks worked out again (Rx Stock's rules)."""
	_need()
	h, ls = _clean(header, lines)
	_api().save_invoice_choices(name, h, ls)
	return get(name)


@frappe.whitelist(methods=["POST"])
def approve(name: str, header=None, lines=None, purchase_order: str | None = None, create_order: int = 0) -> dict:
	"""Save, then make what the purchasing flow needs: {..get, made: {doctype, name, to}}."""
	_need()
	if header is not None or lines is not None:
		h, ls = _clean(header, lines)
		_api().save_invoice_choices(name, h, ls)
	r = _api().approve_invoice(name, purchase_order or None, cint(create_order))
	out = get(name)
	made = r.get("made")
	if made and r.get("made_doctype"):
		ds = frappe.db.get_value(r["made_doctype"], made, "docstatus")
		out["made"] = {"doctype": r["made_doctype"], "name": made, **_doc_link(r["made_doctype"], made, ds)}
	return out


@frappe.whitelist(methods=["POST"])
def approve_order(name: str) -> dict:
	"""The waiting order approved by its approver; the import carries on."""
	_need()
	_api().approve_invoice_order(name)
	return get(name)


@frappe.whitelist(methods=["POST"])
def reject(name: str) -> dict:
	_need()
	_api().reject_invoice(name)
	return get(name)


@frappe.whitelist(methods=["POST"])
def create_item(name: str, row: str, item_name: str, item_group: str, stock_uom: str, header=None, lines=None) -> dict:
	"""A new item from an unmatched line (unsaved changes kept first), set on the line."""
	_need()
	if not (item_name or "").strip():
		frappe.throw(_("Type the item's name."))
	if header is not None or lines is not None:
		h, ls = _clean(header, lines)
		_api().save_invoice_choices(name, h, ls)
	_api().invoice_item(name, row, item_group, stock_uom, item_name.strip())
	return get(name)


# ---- searches ----------------------------------------------------------------------------------------
@frappe.whitelist()
def items(txt: str = "") -> list[dict]:
	"""Items that can be bought, for a line's item."""
	_need()
	txt = (txt or "").strip()
	or_f = [["name", "like", f"%{txt}%"], ["item_name", "like", f"%{txt}%"]] if txt else None
	rows = frappe.get_list("Item", {"disabled": 0, "is_purchase_item": 1, "is_stock_item": 1, "has_variants": 0}, ["name", "item_name"], or_filters=or_f, order_by="item_name", limit_page_length=20)
	return [{"value": r.name, "label": r.item_name, "description": r.name} for r in rows]


@frappe.whitelist()
def suppliers(txt: str = "") -> list[dict]:
	_need()
	txt = (txt or "").strip()
	or_f = [["name", "like", f"%{txt}%"], ["supplier_name", "like", f"%{txt}%"]] if txt else None
	rows = frappe.get_list("Supplier", {"disabled": 0}, ["name", "supplier_name"], or_filters=or_f, order_by="supplier_name", limit_page_length=20)
	return [{"value": r.name, "label": r.supplier_name or r.name, "description": r.name if r.supplier_name and r.supplier_name != r.name else ""} for r in rows]


@frappe.whitelist()
def item_options() -> dict:
	"""For a new item: the item groups and units to choose from."""
	_need()
	groups = frappe.get_all("Item Group", {"is_group": 0}, pluck="name", order_by="name", limit=500)
	uoms = frappe.get_all("UOM", {"enabled": 1}, pluck="name", order_by="name", limit=500)
	default_group = frappe.db.get_single_value("Stock Settings", "item_group")
	default_uom = frappe.db.get_single_value("Stock Settings", "stock_uom") or ("Nos" if "Nos" in uoms else None)
	return {"groups": groups, "uoms": uoms, "group": default_group if default_group in groups else None, "uom": default_uom}


def badge(user: str | None = None) -> int:
	"""Imports read and waiting for review."""
	return frappe.db.count(DOCTYPE, {"status": "Needs Review"})
