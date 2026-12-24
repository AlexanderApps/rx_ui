"""Batches (/rx/batches): the batches in the person's warehouses — all with stock, those
expiring soon, those expired — or every batch, by item, batch number or name; and one batch
(/rx/batches/<batch>): its item, dates, supplier and the receipt it came in on, its stock in
each of the person's warehouses (and how much elsewhere), and its movements. Those who may
change batches correct the expiry and manufacturing dates (the change kept as a comment) and
switch a batch off (ERPNext's Disabled: no longer picked); an expired one with stock opens
Write off, and one from a supplier opens Return to supplier.

Stock per batch is ERPNext's: the Serial and Batch Entries of stock ledger entries that stand
(and the older entries with the batch on the ledger line itself), so a pick list's bundle
doesn't count.
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import add_days, cint, date_diff, flt, getdate, nowdate

from rx_ui import scope
from rx_ui.api import docs

PAGE = 50
SOON = 90  # days: "expiring"


def can_use(user: str | None = None) -> bool:
	return bool(frappe.has_permission("Batch", "read", user=user or frappe.session.user))


def can_edit(user: str | None = None) -> bool:
	return bool(frappe.has_permission("Batch", "write", user=user or frappe.session.user))


def _need(ok: bool) -> None:
	if not ok:
		frappe.throw(_("You can't see batches."), frappe.PermissionError)


def stock(warehouses: list[str], batches: list[str] | None = None) -> dict[tuple[str, str], float]:
	"""(batch, warehouse) -> quantity in stock, for these warehouses (and batches)."""
	if not warehouses or batches == []:
		return {}
	args = {"w": warehouses, "b": batches or [""]}
	only = "and e.batch_no in %(b)s" if batches else ""
	only_old = "and s.batch_no in %(b)s" if batches else ""
	out: dict[tuple[str, str], float] = {}
	for b, w, q in frappe.db.sql(
		f"""select e.batch_no, e.warehouse, sum(e.qty) from `tabSerial and Batch Entry` e
		join `tabStock Ledger Entry` s on s.serial_and_batch_bundle = e.parent and s.is_cancelled = 0
		where e.warehouse in %(w)s and ifnull(e.batch_no, '') != '' {only}
		group by e.batch_no, e.warehouse""",  # noqa: S608 -- fixed fragments
		args,
	) + frappe.db.sql(
		f"""select s.batch_no, s.warehouse, sum(s.actual_qty) from `tabStock Ledger Entry` s
		where s.warehouse in %(w)s and s.is_cancelled = 0 and ifnull(s.batch_no, '') != ''
		and ifnull(s.serial_and_batch_bundle, '') = '' {only_old}
		group by s.batch_no, s.warehouse""",  # noqa: S608 -- fixed fragments
		args,
	):
		out[(b, w)] = out.get((b, w), 0) + flt(q)
	return {k: v for k, v in out.items() if abs(v) > 1e-9}


def _row(b, qty: float, today) -> dict:
	days = date_diff(b.expiry_date, today) if b.expiry_date else None
	return {
		"batch_no": b.name,
		"item_code": b.item,
		"item_name": b.item_name or b.item,
		"expiry_date": str(b.expiry_date) if b.expiry_date else None,
		"manufacturing_date": str(b.manufacturing_date) if b.manufacturing_date else None,
		"days": days,  # to expiry (negative: expired that many days ago)
		"expired": days is not None and days < 0,
		"soon": days is not None and 0 <= days <= SOON,
		"qty": flt(qty),
		"uom": b.stock_uom,
		"supplier": b.supplier,
		"disabled": cint(b.disabled),
	}


FIELDS = ["name", "item", "item_name", "expiry_date", "manufacturing_date", "stock_uom", "supplier", "disabled"]


def _matches(b, txt: str) -> bool:
	t = txt.casefold()
	return not t or any(t in (x or "").casefold() for x in (b.name, b.item, b.item_name))


@frappe.whitelist()
def overview(show: str = "here", txt: str = "", start: int = 0) -> dict:
	"""show: here (with stock in my warehouses), expiring (within SOON days), expired, all."""
	_need(can_use())
	today = getdate(nowdate())
	mine = [w["name"] for w in scope.my_warehouses()]
	here: dict[str, float] = {}
	for (b, _w), q in stock(mine).items():
		here[b] = here.get(b, 0) + q
	here = {b: q for b, q in here.items() if q > 0}
	batches = {b.name: b for b in frappe.get_all("Batch", {"name": ("in", list(here) or [""])}, FIELDS)}
	soon_until = add_days(today, SOON)
	counts = {
		"here": len(batches),
		"expiring": sum(1 for b in batches.values() if b.expiry_date and today <= getdate(b.expiry_date) <= getdate(soon_until)),
		"expired": sum(1 for b in batches.values() if b.expiry_date and getdate(b.expiry_date) < today),
	}
	txt = (txt or "").strip()
	start = max(cint(start), 0)
	if show == "all":
		like = f"%{txt}%"
		recs = frappe.get_list(
			"Batch",
			fields=FIELDS,
			or_filters=[["name", "like", like], ["item", "like", like], ["item_name", "like", like]] if txt else None,
			order_by="creation desc",
			limit_start=start,
			limit_page_length=PAGE + 1,
		)
		rows = [_row(b, here.get(b.name, 0), today) for b in recs[:PAGE]]
		more = len(recs) > PAGE
	else:
		pick = {
			"here": lambda b: True,
			"expiring": lambda b: b.expiry_date and today <= getdate(b.expiry_date) <= getdate(soon_until),
			"expired": lambda b: b.expiry_date and getdate(b.expiry_date) < today,
		}.get(show)
		if not pick:
			frappe.throw(_("No such list: {0}").format(show))
		chosen = [b for b in batches.values() if pick(b) and _matches(b, txt)]
		chosen.sort(key=lambda b: (not b.expiry_date, str(b.expiry_date or ""), b.item_name or "", b.name))
		rows = [_row(b, here.get(b.name, 0), today) for b in chosen[start : start + PAGE]]
		more = len(chosen) > start + PAGE
	return {"rows": rows, "more": more, "counts": counts, "soon_days": SOON}


@frappe.whitelist()
def get(batch_no: str) -> dict:
	_need(can_use())
	b = frappe.get_doc("Batch", batch_no)
	b.check_permission("read")
	today = getdate(nowdate())
	mine = scope.my_warehouses()
	labels = {w["name"]: w["label"] for w in mine}
	every = [w for w in frappe.get_all("Warehouse", {"is_group": 0}, pluck="name")]
	where = stock(every, [b.name])
	here = [{"warehouse": w, "label": labels[w], "qty": flt(q)} for (_b, w), q in where.items() if w in labels and q]
	here.sort(key=lambda r: r["label"])
	elsewhere = sum(q for (_b, w), q in where.items() if w not in labels)
	moves = frappe.db.sql(
		"""select e.posting_datetime, e.voucher_type, e.voucher_no, e.warehouse, e.qty
		from `tabSerial and Batch Entry` e
		join `tabStock Ledger Entry` s on s.serial_and_batch_bundle = e.parent and s.is_cancelled = 0
		where e.batch_no = %(b)s and e.warehouse in %(w)s
		order by e.posting_datetime desc, e.creation desc limit 30""",
		{"b": b.name, "w": list(labels) or [""]},
		as_dict=True,
	)
	qty_here = sum(r["qty"] for r in here)
	row = _row(frappe._dict({f: b.get(f) for f in FIELDS} | {"name": b.name}), qty_here, today)
	from rx_ui.api.stock import can_write_off

	return {
		**row,
		"description": b.description,
		"reference": docs.link(b.reference_doctype, b.reference_name) if b.reference_doctype and b.reference_name else None,
		"reference_label": f"{_(b.reference_doctype)} {b.reference_name}" if b.reference_name else None,
		"here": here,
		"elsewhere": flt(elsewhere),
		"moves": [
			{
				"on": str(m.posting_datetime),
				"what": _(m.voucher_type),
				"doc": docs.link(m.voucher_type, m.voucher_no),
				"warehouse": labels.get(m.warehouse, m.warehouse),
				"qty": flt(m.qty),
			}
			for m in moves
		],
		"can_edit": can_edit(),
		"can_write_off": bool(row["expired"] and qty_here > 0 and can_write_off()),
		"return_to": _return_to(b),
		"desk_url": f"/app/batch/{frappe.utils.quote(b.name)}",
	}


def _return_to(b) -> str | None:
	"""The supplier the batch can go back to (Return to supplier), when the person may."""
	from rx_ui.api.supplier_returns import can_use as can_return

	if not can_return():
		return None
	if b.supplier:
		return b.supplier
	if b.reference_doctype in ("Purchase Receipt", "Purchase Invoice") and b.reference_name:
		return frappe.db.get_value(b.reference_doctype, b.reference_name, "supplier")
	return None


@frappe.whitelist(methods=["POST"])
def save(batch_no: str, expiry_date: str | None = None, manufacturing_date: str | None = None) -> dict:
	"""Correct the batch's dates (a typo on receiving): the change is kept as a comment."""
	if not can_edit():
		frappe.throw(_("You can't change batches."), frappe.PermissionError)
	b = frappe.get_doc("Batch", batch_no)
	b.check_permission("write")
	exp, mfg = expiry_date or None, manufacturing_date or None
	if exp and mfg and getdate(mfg) > getdate(exp):
		frappe.throw(_("It can't be made after it expires."))
	if mfg and getdate(mfg) > getdate(nowdate()):
		frappe.throw(_("The manufacturing date can't be in the future."))
	changes = []
	for field, label, new in (("expiry_date", _("Expiry"), exp), ("manufacturing_date", _("Manufactured"), mfg)):
		old = str(b.get(field)) if b.get(field) else None
		if old != new:
			changes.append(_("{0}: {1} → {2}").format(label, old or "—", new or "—"))
			b.set(field, new)
	if not changes:
		return get(batch_no)
	b.save()
	b.add_comment("Comment", _("Dates corrected in RxPharm Plus: {0}").format("; ".join(changes)))
	return get(batch_no)


@frappe.whitelist(methods=["POST"])
def toggle(batch_no: str, disabled: int) -> dict:
	if not can_edit():
		frappe.throw(_("You can't change batches."), frappe.PermissionError)
	b = frappe.get_doc("Batch", batch_no)
	b.check_permission("write")
	b.disabled = cint(disabled)
	b.save()
	return get(batch_no)
