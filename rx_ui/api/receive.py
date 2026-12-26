"""Receive purchase: supplier goods into stock (screen /rx/receive).

The document is built here, on the server, with ERPNext's own functions (the purchase
order's mapper, set_missing_values), so the screen sends only what the person checked:
which lines, how many, the batch and its expiry. Permissions are the person's own; the
other apps' hooks (rx_setup logistic areas, naming, approvals) run as in desk.

Which document: a Purchase Receipt, or, where the purchasing flow doesn't use receipts
(Rx Setup Settings → Purchasing: the invoice updates stock), a Purchase Invoice that
updates stock. Where orders are required, a delivery is received against an order only.
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, nowdate

PR = "Purchase Receipt"
PI = "Purchase Invoice"
PO = "Purchase Order"


# ---- the rules this site uses -----------------------------------------------------------------
def _purchasing() -> dict | None:
	if "rx_setup" not in frappe.get_installed_apps():
		return None
	from rx_setup.ui_api.purchasing import settings

	return settings()


def doctype() -> str:
	eff = _purchasing()
	if eff and not eff.get("receipt_required") and eff.get("invoice_updates_stock"):
		return PI
	return PR


def orders_required() -> bool:
	eff = _purchasing()
	if eff is not None:
		return bool(eff.get("po_required"))
	return frappe.db.get_single_value("Buying Settings", "po_required") == "Yes"


def can_use(user: str | None = None) -> bool:
	return bool(frappe.has_permission(doctype(), "create", user=user or frappe.session.user))


def _check():
	if not can_use():
		frappe.throw(_("You can't receive deliveries."), frappe.PermissionError)


# ---- warehouses ---------------------------------------------------------------------------------
def _mine(company: str | None = None) -> list[dict]:
	from rx_ui.scope import my_warehouses

	return my_warehouses(company)


def _default_warehouse(choices: list[str]) -> str | None:
	if "rx_setup" in frappe.get_installed_apps():
		from rx_setup.ui_api import purchasing

		eff = purchasing.settings()
		own, supplier = purchasing.supplier_store(frappe.session.user)
		if eff and eff.get("central_receiving"):
			wh = own or supplier or purchasing.central_warehouse(eff.get("central_warehouse") or "")
			if wh in choices:
				return wh
	from rx_ui.scope import default_warehouse

	return default_warehouse(choices)


# ---- what the screen reads ------------------------------------------------------------------------
@frappe.whitelist()
def context() -> dict:
	_check()
	whs = _mine()
	dt = doctype()
	return {
		"doctype": dt,
		"orders_required": orders_required(),
		"warehouses": whs,
		"default_warehouse": _default_warehouse([w["name"] for w in whs]),
		"can_submit": bool(frappe.has_permission(dt, "submit")),
	}


@frappe.whitelist()
def suppliers(txt: str = "") -> list[dict]:
	"""Suppliers matching txt, those with orders to receive first."""
	_check()
	txt = (txt or "").strip()
	or_f = [["name", "like", f"%{txt}%"], ["supplier_name", "like", f"%{txt}%"]] if txt else None
	rows = frappe.get_list(
		"Supplier",
		filters={"disabled": 0},
		or_filters=or_f,
		fields=["name", "supplier_name"],
		order_by="supplier_name asc",
		limit_page_length=30,
	)
	waiting = _open_order_counts([r.name for r in rows])
	for r in rows:
		r["open_orders"] = waiting.get(r.name, 0)
	rows.sort(key=lambda r: (-r["open_orders"], (r.supplier_name or r.name).lower()))
	return rows[:20]


def _open_filters(supplier: str | list | None = None) -> dict:
	f = {"docstatus": 1, "status": ("in", ["To Receive and Bill", "To Receive"]), "per_received": ("<", 100)}
	if supplier:
		f["supplier"] = ("in", supplier) if isinstance(supplier, list) else supplier
	return f


def _open_order_counts(names: list[str]) -> dict:
	if not names or not frappe.has_permission(PO, "read"):
		return {}
	out: dict[str, int] = {}
	for r in frappe.get_list(PO, filters=_open_filters(names), fields=["supplier"], limit_page_length=0):
		out[r.supplier] = out.get(r.supplier, 0) + 1
	return out


@frappe.whitelist()
def orders(supplier: str) -> list[dict]:
	"""Submitted orders from this supplier still to receive."""
	_check()
	if not frappe.has_permission(PO, "read"):
		return []
	rows = frappe.get_list(
		PO,
		filters=_open_filters(supplier),
		fields=["name", "transaction_date", "schedule_date", "grand_total", "currency", "per_received", "set_warehouse"],
		order_by="schedule_date asc, name asc",
		limit_page_length=50,
	)
	counts = {}
	if rows:
		for r in frappe.get_all("Purchase Order Item", {"parent": ("in", [r.name for r in rows])}, ["parent"]):
			counts[r.parent] = counts.get(r.parent, 0) + 1
	for r in rows:
		r["lines"] = counts.get(r.name, 0)
	return rows


def _item_flags(codes: list[str]) -> dict:
	if not codes:
		return {}
	return {
		r.name: r
		for r in frappe.get_all(
			"Item",
			{"name": ("in", list(set(codes)))},
			["name", "item_name", "stock_uom", "has_batch_no", "has_expiry_date", "create_new_batch", "shelf_life_in_days", "image"],
		)
	}


def _batches(codes: list[str], per_item: int = 8) -> dict:
	"""Each batched item's batches that haven't expired (newest first): what a delivery is
	often more of, picked on the line to fill in its number and expiry."""
	codes = list(set(codes))
	if not codes:
		return {}
	rows = frappe.get_all(
		"Batch",
		filters={"item": ("in", codes), "disabled": 0},
		or_filters=[["expiry_date", "is", "not set"], ["expiry_date", ">", nowdate()]],
		fields=["name", "item", "expiry_date", "batch_qty"],
		order_by="creation desc",
		limit_page_length=per_item * len(codes) * 3,
	)
	out: dict = {}
	for r in rows:
		got = out.setdefault(r.item, [])
		if len(got) < per_item:
			got.append({"batch_no": r.name, "expiry_date": str(r.expiry_date) if r.expiry_date else None, "qty": flt(r.batch_qty)})
	return out


@frappe.whitelist()
def order_lines(purchase_order: str) -> dict:
	"""The order's lines with what is left to receive."""
	_check()
	po = frappe.get_doc(PO, purchase_order)
	po.check_permission("read")
	if po.docstatus != 1:
		frappe.throw(_("{0} isn't submitted.").format(purchase_order))
	flags = _item_flags([i.item_code for i in po.items])
	held = _batches([c for c, f in flags.items() if cint(f.get("has_batch_no"))])
	lines = []
	for i in po.items:
		left = flt(i.qty) - flt(i.received_qty)
		if left <= 0 or cint(i.get("delivered_by_supplier")):
			continue
		f = flags.get(i.item_code) or {}
		lines.append(
			{
				"po_detail": i.name,
				"item_code": i.item_code,
				"item_name": i.item_name,
				"uom": i.uom,
				"stock_uom": i.stock_uom,
				"conversion_factor": flt(i.conversion_factor) or 1,
				"ordered": flt(i.qty),
				"left": left,
				"rate": flt(i.rate),
				"warehouse": i.warehouse,
				"has_batch_no": cint(f.get("has_batch_no")),
				"has_expiry_date": cint(f.get("has_expiry_date")),
				"create_new_batch": cint(f.get("create_new_batch")),
				"batches": held.get(i.item_code, []),
				"image": f.get("image"),
			}
		)
	return {
		"name": po.name,
		"supplier": po.supplier,
		"supplier_name": po.supplier_name,
		"currency": po.currency,
		"set_warehouse": po.set_warehouse,
		"lines": lines,
	}


@frappe.whitelist()
def items(txt: str = "") -> list[dict]:
	"""Stock items by code, name or barcode (receiving without an order)."""
	_check()
	txt = (txt or "").strip()
	if not txt:
		return []
	codes = frappe.get_all("Item Barcode", {"barcode": txt}, pluck="parent", limit=5)
	f = {"disabled": 0, "is_stock_item": 1, "has_variants": 0}
	if codes:
		rows = frappe.get_list("Item", filters={**f, "name": ("in", codes)}, fields=["name"], limit_page_length=5)
	else:
		rows = frappe.get_list(
			"Item",
			filters=f,
			or_filters=[["name", "like", f"%{txt}%"], ["item_name", "like", f"%{txt}%"]],
			fields=["name"],
			order_by="item_name asc",
			limit_page_length=20,
		)
	flags = _item_flags([r.name for r in rows])
	held = _batches([c for c, f in flags.items() if cint(f.get("has_batch_no"))])
	out = []
	for r in rows:
		x = flags.get(r.name) or {}
		out.append(
			{
				"item_code": r.name,
				"item_name": x.get("item_name") or r.name,
				"uom": x.get("stock_uom"),
				"stock_uom": x.get("stock_uom"),
				"conversion_factor": 1,
				"has_batch_no": cint(x.get("has_batch_no")),
				"has_expiry_date": cint(x.get("has_expiry_date")),
				"create_new_batch": cint(x.get("create_new_batch")),
				"batches": held.get(r.name, []),
				"rate": flt(frappe.db.get_value("Item", r.name, "last_purchase_rate")),
				"image": x.get("image"),
			}
		)
	return out


@frappe.whitelist()
def batch_info(item_code: str, batch_no: str) -> dict:
	"""Whether this batch number is known: for the same item (its expiry), or another item's."""
	_check()
	b = frappe.db.get_value("Batch", batch_no, ["item", "expiry_date"], as_dict=True)
	if not b:
		return {"exists": False}
	return {
		"exists": True,
		"same_item": b.item == item_code,
		"expiry_date": str(b.expiry_date) if b.expiry_date else None,
	}


# ---- a draft, opened again ------------------------------------------------------------------------------
def _draft_doc(name: str, doctype_: str | None = None):
	"""A draft delivery (a receipt, or an invoice that receives) the person may change."""
	dt = doctype_ or (PR if frappe.db.exists(PR, name) else PI)
	if dt not in (PR, PI) or not frappe.db.exists(dt, name):
		frappe.throw(_("{0} not found.").format(name), frappe.DoesNotExistError)
	doc = frappe.get_doc(dt, name)
	doc.check_permission("write")
	if doc.docstatus != 0:
		frappe.throw(_("{0} is already {1}.").format(name, _("received") if doc.docstatus == 1 else _("cancelled")))
	if dt == PI and not cint(doc.update_stock):
		frappe.throw(_("{0} doesn't receive goods: open it as a supplier invoice.").format(name))
	if doc.get("is_return"):
		frappe.throw(_("{0} is a return.").format(name))
	return doc


@frappe.whitelist()
def draft(name: str) -> dict:
	"""A draft delivery for the screen: its supplier, order (when every line is from one),
	warehouse, reference and lines with their batches, as the screen's own lines, so it's
	checked and received here (Save draft, an invoice import's receipt, the Drafts list)."""
	_check()
	doc = _draft_doc(name)
	dt = doc.doctype
	pos = {r.get("purchase_order") for r in doc.items}
	po = next(iter(pos)) if len(pos) == 1 and None not in pos else None
	po_rows = {}
	if po:
		po_rows = {i.name: i for i in frappe.get_all("Purchase Order Item", {"parent": po}, ["name", "qty", "received_qty"])}
	flags = _item_flags([r.item_code for r in doc.items])
	held = _batches([c for c, f in flags.items() if cint(f.get("has_batch_no"))])
	batch_exp = dict(frappe.get_all("Batch", {"name": ("in", [r.batch_no for r in doc.items if r.get("batch_no")] or [""])}, ["name", "expiry_date"], as_list=True))
	lines = []
	for r in doc.items:
		f = flags.get(r.item_code) or {}
		detail = (r.get("purchase_order_item") if dt == PR else r.get("po_detail")) if po else None
		o = po_rows.get(detail)
		exp = batch_exp.get(r.get("batch_no"))
		lines.append(
			{
				"po_detail": detail,
				"item_code": r.item_code,
				"item_name": r.item_name,
				"uom": r.uom,
				"stock_uom": r.stock_uom,
				"conversion_factor": flt(r.conversion_factor) or 1,
				"ordered": flt(o.qty) if o else None,
				"left": flt(o.qty) - flt(o.received_qty) if o else None,
				"rate": flt(r.rate),
				"warehouse": r.warehouse,
				"has_batch_no": cint(f.get("has_batch_no")),
				"has_expiry_date": cint(f.get("has_expiry_date")),
				"create_new_batch": cint(f.get("create_new_batch")),
				"batches": held.get(r.item_code, []),
				"qty": flt(r.qty),
				"batch_no": r.get("batch_no") or "",
				"expiry_date": str(exp) if exp else "",
			}
		)
	order = None
	if po:
		p = frappe.db.get_value(PO, po, ["name", "supplier", "supplier_name", "currency", "set_warehouse"], as_dict=True)
		order = {**p, "lines": []}
	imp = None
	if frappe.db.exists("DocType", "Rx Invoice Import"):
		field = "purchase_receipt" if dt == PR else "purchase_invoice"
		imp = frappe.db.get_value("Rx Invoice Import", {field: name}, "name")
	return {
		"doctype": dt,
		"name": doc.name,
		"supplier": doc.supplier,
		"supplier_name": doc.supplier_name,
		"order": order,
		"warehouse": doc.set_warehouse or (doc.items[0].warehouse if doc.items else None),
		"reference": doc.get("supplier_delivery_note") if dt == PR else doc.get("bill_no"),
		"currency": doc.currency,
		"invoice_import": imp,
		"lines": lines,
	}


# ---- receiving ---------------------------------------------------------------------------------------
def _known(batch_no: str) -> frappe._dict | None:
	return frappe.db.get_value("Batch", batch_no, ["item", "expiry_date"], as_dict=True)


def _batch(item: str, line: dict, flags: dict) -> str | None:
	"""The batch for a received line: the one named (made if new), or None where the item
	has no batches or makes its own."""
	if not cint(flags.get("has_batch_no")):
		return None
	no = (line.get("batch_no") or "").strip()
	expiry = line.get("expiry_date") or None
	name = flags.get("item_name") or item
	if not no:
		if cint(flags.get("create_new_batch")):
			return None  # ERPNext makes one
		frappe.throw(_("{0}: enter the batch number.").format(name))
	if cint(flags.get("has_expiry_date")) and not expiry:
		frappe.throw(_("{0}, batch {1}: enter the expiry date.").format(name, no))
	if expiry and getdate(expiry) <= getdate(nowdate()):
		frappe.throw(_("{0}, batch {1}: expiry {2} has passed.").format(name, no, frappe.format(expiry, "Date")))
	got = _known(no)
	if got:
		if got.item != item:
			frappe.throw(_("Batch {0} belongs to another item ({1}). Check the number on the pack.").format(no, got.item))
		if expiry and (not got.expiry_date or getdate(got.expiry_date) != getdate(expiry)):
			# the pack says otherwise: the batch takes the expiry entered (one batch, one
			# expiry), noted on the batch so the change can be traced
			b = frappe.get_doc("Batch", no)
			was = frappe.format(b.expiry_date, "Date") if b.expiry_date else _("none")
			b.expiry_date = expiry
			b.flags.ignore_permissions = True  # receiving is the person's right here
			b.save()
			b.add_comment("Edit", _("Expiry changed from {0} to {1} while receiving stock.").format(was, frappe.format(expiry, "Date")))
		return no
	b = frappe.get_doc({"doctype": "Batch", "batch_id": no, "item": item, "expiry_date": expiry})
	b.insert()
	return b.name


def _clean(data) -> frappe._dict:
	data = frappe.parse_json(data) if isinstance(data, str) else data
	d = frappe._dict(data or {})
	d.lines = [frappe._dict(x) for x in (d.get("lines") or []) if flt((x or {}).get("qty")) > 0]
	if not d.lines:
		frappe.throw(_("Nothing to receive: enter a quantity on at least one line."))
	if not d.get("supplier") and not d.get("purchase_order"):
		frappe.throw(_("Choose the supplier."))
	return d


def _from_order(dt: str, d: frappe._dict):
	"""The order's own mapper, then one row per line sent (a line can come twice: two
	batches of one order line). Returns (doc, the line for each row)."""
	from erpnext.buying.doctype.purchase_order.purchase_order import make_purchase_invoice, make_purchase_receipt

	po = frappe.get_doc(PO, d.purchase_order)
	po.check_permission("read")
	if d.get("supplier") and d.supplier != po.supplier:
		frappe.throw(_("Order {0} is from {1}, not {2}.").format(po.name, po.supplier, d.supplier))
	doc = make_purchase_receipt(d.purchase_order) if dt == PR else make_purchase_invoice(d.purchase_order)
	if dt == PI:
		doc.update_stock = 1
	mapped = {(r.get("po_detail") or r.get("purchase_order_item")): r.as_dict() for r in doc.items}
	left = {i.name: flt(i.qty) - flt(i.received_qty) for i in po.items}
	asked: dict[str, float] = {}
	rows, lines = [], []
	for line in d.lines:
		src = mapped.get(line.get("po_detail"))
		if not src:
			frappe.throw(_("{0} isn't on order {1}, or is already received.").format(line.get("item_code") or line.get("po_detail"), po.name))
		asked[line.po_detail] = asked.get(line.po_detail, 0) + flt(line.qty)
		row = {k: v for k, v in src.items() if k not in ("name", "idx", "parent", "creation", "modified")}
		row["qty"] = flt(line.qty)
		row["stock_qty"] = row["qty"] * (flt(row.get("conversion_factor")) or 1)
		if dt == PR:
			row["received_qty"] = row["qty"]
			row["rejected_qty"] = 0
		if line.get("warehouse"):
			row["warehouse"] = line.warehouse
		rows.append(row)
		lines.append(line)
	allowance = flt(frappe.db.get_single_value("Stock Settings", "over_delivery_receipt_allowance"))
	for detail, qty in asked.items():
		if qty > left.get(detail, 0) * (1 + allowance / 100) + 1e-9:
			frappe.throw(
				_("{0}: {1} received but only {2} left on the order.").format(
					mapped[detail].get("item_name"), frappe.format(qty), frappe.format(left[detail])
				)
			)
	doc.set("items", rows)
	return doc, lines


def _direct(dt: str, d: frappe._dict, company: str):
	if orders_required():
		frappe.throw(_("Deliveries are received against a purchase order here. Choose the order."))
	doc = frappe.new_doc(dt)
	doc.supplier = d.supplier
	doc.company = company
	if dt == PI:
		doc.update_stock = 1
	for line in d.lines:
		row = doc.append("items", {"item_code": line.item_code, "qty": flt(line.qty), "warehouse": line.get("warehouse") or d.get("warehouse")})
		if line.get("uom"):
			row.uom = line.uom
	doc.set_missing_values()
	for row, line in zip(doc.items, d.lines, strict=True):
		if flt(line.get("rate")) > 0:
			row.rate = flt(line.rate)
			row.price_list_rate = row.price_list_rate or row.rate
		if dt == PR:
			row.received_qty = row.qty
	return doc, d.lines


@frappe.whitelist(methods=["POST"])
def receive(data) -> dict:
	"""data: {name? (a draft, changed in place), supplier, purchase_order?, warehouse?, reference?, submit?,
	lines: [{po_detail?, item_code, qty, uom?, rate?, batch_no?, expiry_date?, warehouse?}]}.
	Returns the document saved (submitted when asked and allowed)."""
	_check()
	d = _clean(data)
	dt = doctype()
	if d.get("purchase_order"):
		company = frappe.db.get_value(PO, d.purchase_order, "company")
		if not company:
			frappe.throw(_("Purchase order {0} not found.").format(d.purchase_order), frappe.DoesNotExistError)
	else:
		if not d.get("warehouse"):
			frappe.throw(_("Choose the warehouse the goods go into."))
		company = frappe.db.get_value("Warehouse", d.warehouse, "company")
	allowed = {w["name"] for w in _mine(company)}
	for wh in {d.get("warehouse"), *(x.get("warehouse") for x in d.lines)} - {None, ""}:
		if wh not in allowed:
			frappe.throw(_("You can't receive into {0}.").format(wh), frappe.PermissionError)

	target = _draft_doc(d.name) if d.get("name") else None
	if target:
		dt = target.doctype
		if d.get("supplier") and d.supplier != target.supplier:
			frappe.throw(_("{0} is from {1}, not {2}.").format(target.name, target.supplier, d.supplier))
	doc, lines = _from_order(dt, d) if d.get("purchase_order") else _direct(dt, d, company)
	if target:
		# a draft opened again: its lines replaced by the screen's, the rest of it kept (its
		# name, the invoice's discount and file, what an invoice import links to it); the
		# rates it was saved with stay (an imported invoice's prices, not the order's)
		for row, line in zip(doc.items, lines, strict=True):
			if flt(line.get("rate")) > 0:
				row.rate = flt(line.rate)
		target.set("items", [{k: v for k, v in r.as_dict().items() if k not in ("name", "idx", "parent", "parenttype", "parentfield", "creation", "modified", "owner", "modified_by", "docstatus")} for r in doc.items])
		doc = target
	if d.get("warehouse"):
		doc.set_warehouse = d.warehouse
		for row, line in zip(doc.items, lines, strict=True):
			if not line.get("warehouse"):
				row.warehouse = d.warehouse
	for row in doc.items:
		if row.warehouse and row.warehouse not in allowed:
			frappe.throw(_("You can't receive into {0}.").format(row.warehouse), frappe.PermissionError)
	if d.get("reference"):
		doc.set("supplier_delivery_note" if dt == PR else "bill_no", d.reference)

	flags = _item_flags([r.item_code for r in doc.items])
	for row, line in zip(doc.items, lines, strict=True):
		batch = _batch(row.item_code, line, flags.get(row.item_code) or {})
		if batch:
			row.batch_no = batch
			row.use_serial_batch_fields = 1

	doc.calculate_taxes_and_totals()
	if target:
		doc.save()
	else:
		doc.insert()
	if cint(d.get("submit")):
		doc.submit()
	return {
		"doctype": dt,
		"name": doc.name,
		"docstatus": doc.docstatus,
		"grand_total": flt(doc.grand_total),
		"currency": doc.currency,
		"lines": len(doc.items),
		"desk_url": f"/app/{frappe.scrub(dt).replace('_', '-')}/{doc.name}",
	}
