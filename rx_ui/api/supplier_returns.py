"""Return to supplier (/rx/supplier-return): stock going back to the supplier it came from —
expired, damaged, recalled, near expiry, wrong item, overstock.

The person picks the supplier, then what goes back by batch and by where it sits now: a branch's
shelves or its Expired-Damaged warehouse (where Write off puts expired stock). Each batch is
matched to the receipts it came in on from this supplier, newest first, as far as each receipt
still has it unreturned; one return is made per receipt, with ERPNext's own make_return_doc,
so the return points at its receipt and ERPNext checks the quantities as in desk.

Which document follows Receive purchase's: a Purchase Receipt return where receipts are used
(the stock goes out; the supplier's credit is recorded on the bill in the desk), or, where
the invoice updates stock, a Purchase Invoice return: a debit note, which takes the value off
what we owe the supplier. Submitted when the person may submit it, otherwise saved for a manager.
Receipts of the last two years are looked at.
"""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import add_months, date_diff, flt, getdate, nowdate

from rx_ui import scope
from rx_ui.api import docs, receive

PR, PI = "Purchase Receipt", "Purchase Invoice"
MONTHS = 24
REASONS = ("Expired", "Near expiry", "Damaged", "Recalled", "Wrong item", "Overstock")


def doctype() -> str:
	return receive.doctype()


def can_use(user: str | None = None) -> bool:
	return bool(frappe.has_permission(doctype(), "create", user=user or frappe.session.user))


def _need() -> None:
	if not can_use():
		frappe.throw(_("You can't return goods to suppliers."), frappe.PermissionError)


def _ref_field(dt: str) -> str:
	return "purchase_receipt_item" if dt == PR else "purchase_invoice_item"


# ---- where stock can go back from: my warehouses and their Expired-Damaged ones ----------------
def _places() -> tuple[dict[str, str], dict[str, str]]:
	"""(warehouse -> label for every place stock may leave from, sellable warehouse -> its
	Expired-Damaged warehouse)."""
	labels, unfit = {}, {}
	try:
		from rx_stock.ui_api import write_off_warehouse
	except ImportError:
		write_off_warehouse = None
	for w in scope.my_warehouses():
		labels[w["name"]] = w["label"]
		to = write_off_warehouse(w["name"]) if write_off_warehouse else None
		if to:
			unfit[w["name"]] = to
			labels.setdefault(to, frappe.db.get_value("Warehouse", to, "warehouse_name") or to)
	return labels, unfit


# ---- the receipts' lines and their batches ------------------------------------------------------
def _receipt_rows(dt: str, supplier: str, warehouses: list[str], since) -> list[frappe._dict]:
	extra = "and p.update_stock = 1" if dt == PI else ""
	return frappe.db.sql(
		f"""select p.name parent, p.posting_date, p.currency, i.name row, i.idx, i.item_code, i.item_name,
			i.warehouse, i.stock_qty, i.stock_uom, i.conversion_factor, i.net_rate, i.batch_no,
			i.serial_and_batch_bundle bundle
		from `tab{dt} Item` i join `tab{dt}` p on p.name = i.parent
		where p.docstatus = 1 and p.is_return = 0 and p.supplier = %(s)s and p.posting_date >= %(since)s
			and i.warehouse in %(w)s and i.stock_qty > 0 {extra}
		order by p.posting_date desc, p.creation desc, i.idx""",  # noqa: S608 -- doctype from a fixed pair
		{"s": supplier, "since": since, "w": warehouses or [""]},
		as_dict=True,
	)


def _batches(rows: list[frappe._dict]) -> dict[str, list[tuple[str | None, float]]]:
	"""row -> [(batch, stock qty)] from its bundle, else from the line's own batch."""
	out: dict[str, list] = {}
	bundles = {r.bundle: r.row for r in rows if r.bundle}
	if bundles:
		for e in frappe.get_all("Serial and Batch Entry", {"parent": ("in", list(bundles))}, ["parent", "batch_no", "qty"]):
			if e.batch_no:
				out.setdefault(bundles[e.parent], []).append((e.batch_no, abs(flt(e.qty))))
	for r in rows:
		if r.row not in out:
			out[r.row] = [(r.batch_no or None, abs(flt(r.stock_qty)))]
	return out


def _returned(dt: str, rows: list[str]) -> dict[tuple[str, str | None], float]:
	"""(receipt row, batch) -> stock qty already going back (returns submitted or in draft)."""
	if not rows:
		return {}
	ref = _ref_field(dt)
	got = frappe.db.sql(
		f"""select i.name row, i.{ref} ref, i.batch_no, i.serial_and_batch_bundle bundle, i.stock_qty
		from `tab{dt} Item` i join `tab{dt}` p on p.name = i.parent
		where p.is_return = 1 and p.docstatus < 2 and i.{ref} in %(r)s""",  # noqa: S608 -- fixed fragments
		{"r": rows},
		as_dict=True,
	)
	if not got:
		return {}
	split = _batches([frappe._dict(row=g.row, bundle=g.bundle, batch_no=g.batch_no, stock_qty=g.stock_qty) for g in got])
	out: dict = {}
	for g in got:
		for b, q in split[g.row]:
			out[(g.ref, b)] = out.get((g.ref, b), 0) + abs(q)
	return out


def _lines(supplier: str) -> tuple[list[dict], dict, dict]:
	"""What can go back to the supplier: one entry per receipt line and batch, with what's left
	of it unreturned."""
	dt = doctype()
	labels, unfit = _places()
	rows = _receipt_rows(dt, supplier, [w["name"] for w in scope.my_warehouses()], add_months(nowdate(), -MONTHS))
	readable = {p for p in {r.parent for r in rows} if frappe.has_permission(dt, "read", doc=p)}  # cost centres too
	rows = [r for r in rows if r.parent in readable]
	split = _batches(rows)
	done = _returned(dt, [r.row for r in rows])
	out = []
	for r in rows:
		cf = flt(r.conversion_factor) or 1
		for b, q in split[r.row]:
			left = q - done.get((r.row, b), 0)
			if left > 1e-9:
				out.append({**r, "batch_no": b, "left": left, "rate": flt(r.net_rate) / cf})
	return out, labels, unfit


# ---- what the screen reads ----------------------------------------------------------------------------
@frappe.whitelist()
def context() -> dict:
	_need()
	dt = doctype()
	return {"doctype": dt, "debit_note": dt == PI, "reasons": list(REASONS), "can_submit": bool(frappe.has_permission(dt, "submit"))}


@frappe.whitelist()
def suppliers(txt: str = "") -> list[dict]:
	"""Suppliers who delivered to the person's warehouses in the last two years, by name;
	those delivered from most lately first."""
	_need()
	dt = doctype()
	whs = [w["name"] for w in scope.my_warehouses()]
	if not whs:
		return []
	like = f"%{(txt or '').strip()}%"
	extra = "and p.update_stock = 1" if dt == PI else ""
	rows = frappe.db.sql(
		f"""select p.supplier, s.supplier_name, max(p.posting_date) last
		from `tab{dt}` p join `tabSupplier` s on s.name = p.supplier
		where p.docstatus = 1 and p.is_return = 0 and p.posting_date >= %(since)s {extra}
			and exists (select 1 from `tab{dt} Item` i where i.parent = p.name and i.warehouse in %(w)s)
			and (s.supplier_name like %(t)s or s.name like %(t)s)
		group by p.supplier, s.supplier_name order by last desc limit 20""",  # noqa: S608 -- fixed fragments
		{"since": add_months(nowdate(), -MONTHS), "w": whs, "t": like},
		as_dict=True,
	)
	return [{"name": r.supplier, "supplier_name": r.supplier_name, "last": str(r.last)} for r in rows]


@frappe.whitelist()
def returnable(supplier: str) -> dict:
	"""What can go back to the supplier, by batch and by where it is: [{key, item, batch,
	expiry, warehouse, in_stock, left (on its receipts), max, rate, receipts}]."""
	_need()
	if not frappe.db.exists("Supplier", supplier):
		frappe.throw(_("Unknown supplier {0}.").format(supplier))
	from rx_ui.api.batches import stock as batch_stock

	lines, labels, unfit = _lines(supplier)
	places = list(labels)
	# group the receipt lines by (item, batch): how much is still unreturned, at what rate
	groups: dict[tuple, dict] = {}
	for l in lines:
		g = groups.setdefault((l["item_code"], l["batch_no"]), {"left": 0.0, "value": 0.0, "receipts": set(), "item_name": l["item_name"], "uom": l["stock_uom"], "currency": l["currency"], "from": set()})
		g["left"] += l["left"]
		g["value"] += l["left"] * l["rate"]
		g["receipts"].add(l["parent"])
		g["from"].update({l["warehouse"], unfit.get(l["warehouse"])} - {None})
	batched = [b for (_i, b) in groups if b]
	in_stock = batch_stock(places, batched) if batched else {}
	plain = {(i, None) for (i, b) in groups if not b}
	bins = {}
	if plain:
		for r in frappe.get_all("Bin", {"item_code": ("in", [i for i, _b in plain]), "warehouse": ("in", places), "actual_qty": (">", 0)}, ["item_code", "warehouse", "actual_qty"]):
			bins[(r.item_code, r.warehouse)] = flt(r.actual_qty)
	expiry = {}
	if batched:
		expiry = {b.name: b.expiry_date for b in frappe.get_all("Batch", {"name": ("in", batched)}, ["name", "expiry_date"])}
	today = getdate(nowdate())
	out = []
	for (item, batch), g in groups.items():
		for w in sorted(g["from"], key=lambda x: (x in unfit.values(), labels.get(x, x))):
			have = in_stock.get((batch, w), 0) if batch else bins.get((item, w), 0)
			if have <= 1e-9:
				continue
			exp = expiry.get(batch)
			days = date_diff(exp, today) if exp else None
			out.append(
				{
					"key": f"{item}|{batch or ''}|{w}",
					"item_code": item, "item_name": g["item_name"], "uom": g["uom"], "batch_no": batch,
					"expiry_date": str(exp) if exp else None, "days": days, "expired": days is not None and days < 0,
					"warehouse": w, "warehouse_label": labels.get(w, w), "unfit": w in unfit.values(),
					"in_stock": flt(have), "left": flt(g["left"]), "max": flt(min(have, g["left"])),
					"rate": flt(g["value"] / g["left"]) if g["left"] else 0, "currency": g["currency"],
					"receipts": sorted(g["receipts"]),
				}
			)
	# the expired and the unfit first, then by expiry, then by name
	out.sort(key=lambda r: (not r["expired"], not r["unfit"], r["expiry_date"] or "9999", r["item_name"] or ""))
	name = frappe.db.get_value("Supplier", supplier, "supplier_name") or supplier
	return {"supplier": supplier, "supplier_name": name, "lines": out}


# ---- making the returns ------------------------------------------------------------------------------
def _allocate(lines: list[dict], unfit: dict, want: list[frappe._dict]) -> dict[str, list[tuple]]:
	"""Spread each (item, batch, from warehouse, qty) over the receipt lines it came in on,
	newest first: receipt -> [(receipt line, batch, from warehouse, stock qty)]."""
	left = {(l["row"], l["batch_no"]): l["left"] for l in lines}
	by_receipt: dict[str, list] = {}
	for w in want:
		need = flt(w.qty)
		for l in lines:  # newest first already
			if need <= 1e-9:
				break
			if l["item_code"] != w.item_code or (l["batch_no"] or None) != (w.batch_no or None):
				continue
			if w.warehouse not in (l["warehouse"], unfit.get(l["warehouse"])):
				continue
			k = (l["row"], l["batch_no"])
			take = min(need, left[k])
			if take <= 1e-9:
				continue
			left[k] -= take
			need -= take
			by_receipt.setdefault(l["parent"], []).append((l["row"], l["batch_no"], w.warehouse, take))
		if need > 1e-9:
			name = frappe.get_cached_value("Item", w.item_code, "item_name") or w.item_code
			frappe.throw(
				_("{0}{1}: only {2} came from this supplier and isn't back with them yet.").format(
					name, f" ({w.batch_no})" if w.batch_no else "", frappe.format(flt(w.qty) - need)
				)
			)
	return by_receipt


@frappe.whitelist(methods=["POST"])
def make(supplier: str, lines, reason: str, reference: str | None = None, note: str | None = None) -> dict:
	"""Returns for the chosen lines: [{item_code, batch_no, warehouse, qty (stock units)}], one
	per receipt they came in on."""
	from erpnext.controllers.sales_and_purchase_return import make_return_doc

	_need()
	reason = (reason or "").strip()
	if not reason:
		frappe.throw(_("Say why it's going back."))
	want = [frappe._dict(l) for l in (json.loads(lines) if isinstance(lines, str) else (lines or [])) if flt((l or {}).get("qty")) > 0]
	if not want:
		frappe.throw(_("Choose what's going back."))
	got, labels, unfit = _lines(supplier)
	for w in want:
		if w.warehouse not in labels:
			frappe.throw(_("Not one of your warehouses: {0}").format(w.warehouse), frappe.PermissionError)
	from rx_ui.api.batches import stock as batch_stock

	# no more than is there, per place
	for w in want:
		have = batch_stock([w.warehouse], [w.batch_no]).get((w.batch_no, w.warehouse), 0) if w.batch_no else flt(frappe.db.get_value("Bin", {"item_code": w.item_code, "warehouse": w.warehouse}, "actual_qty"))
		if flt(w.qty) > have + 1e-9:
			frappe.throw(_("{0}: only {1} in {2}.").format(w.batch_no or w.item_code, frappe.format(have), labels[w.warehouse]))
	plan = _allocate(got, unfit, want)

	dt = doctype()
	ref = _ref_field(dt)
	words = _("Returned to supplier: {0}").format(reason)
	if (reference or "").strip():
		words += " · " + _("Supplier's ref: {0}").format(reference.strip())
	if (note or "").strip():
		words += " · " + note.strip()
	made = []
	for receipt, takes in plan.items():
		ret = make_return_doc(dt, receipt)
		rows = {d.get(ref): d for d in ret.items}
		keep = []
		for row, batch, wh, q in takes:
			src = rows.get(row)
			if src is None:
				frappe.throw(_("{0} has nothing left to return on that line.").format(receipt))
			d = frappe.copy_doc(src) if any(k is src for k in keep) else src
			cf = flt(d.conversion_factor) or 1
			d.qty = -q / cf
			d.stock_qty = -q
			d.received_qty = -q / cf
			d.rejected_qty = 0
			d.warehouse = wh
			d.serial_and_batch_bundle = None
			d.serial_no = None
			d.batch_no = batch
			d.use_serial_batch_fields = 1 if batch else 0
			if d.meta.has_field("received_stock_qty"):
				d.received_stock_qty = -q
			keep.append(d)
		ret.set("items", [])
		for i, d in enumerate(keep, 1):
			d.idx = i
			ret.append("items", d)
		ret.remarks = words
		if dt == PI and (reference or "").strip():
			ret.bill_no = reference.strip()[:140]
		ret.set_missing_values()
		ret.calculate_taxes_and_totals()
		ret.insert()
		submitted = False
		if frappe.has_permission(dt, "submit", doc=ret):
			ret.submit()
			submitted = True
		billed = flt(frappe.db.get_value(dt, receipt, "per_billed")) if dt == PR else 100
		made.append(
			{
				"name": ret.name, "against": receipt, "submitted": submitted, "amount": -flt(ret.grand_total), "currency": ret.currency,
				"billed": billed > 0, "doc": docs.link(dt, ret.name), "desk_url": f"/app/{frappe.scrub(dt).replace('_', '-')}/{ret.name}",
			}
		)
	return {"doctype": dt, "debit_note": dt == PI, "supplier": supplier, "made": made}
