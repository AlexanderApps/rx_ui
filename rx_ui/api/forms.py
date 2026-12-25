"""The API of the simple forms (rx_ui.forms): one set of calls for every definition.

definition  what the screen draws (fields, defaults, lines)
search      choices for a link field (the definition's own search, else the doctype's)
items       items for the lines
fill        lines from a field that fills them (e.g. a delivery received)
list        recent documents, with the desk list's address
get         one document as the screen shows it, and whether it may be edited here
save        create or update a draft; submit it when asked
to_desk     save a draft and give its desk address ("Open in desk": nothing typed is lost)

Permissions are the person's own throughout: a definition never saves with
ignore_permissions.
"""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import cint, flt

from rx_ui.forms import get as definition_of


def _d(key: str):
	d = definition_of(key)
	if not d.can_use():
		frappe.throw(_("You can't use {0}.").format(_(d.label)), frappe.PermissionError)
	return d


def _json(v):
	return json.loads(v) if isinstance(v, str) and v.strip() else (v or {})


def _slug(doctype: str) -> str:
	return frappe.scrub(doctype).replace("_", "-")


@frappe.whitelist()
def definition(key: str) -> dict:
	return _d(key).as_dict()


@frappe.whitelist()
def search(key: str, fieldname: str, txt: str = "", values=None) -> list[dict]:
	d = _d(key)
	f = d.field(fieldname)
	if not f or f.type != "link":
		frappe.throw(_("Not a link field: {0}").format(fieldname))
	values = _json(values)
	if f.search:
		return f.search(txt or "", values)
	doctype = f.options
	meta = frappe.get_meta(doctype)
	title = meta.title_field if meta.title_field and meta.has_field(meta.title_field) else None
	fields = ["name"] + ([title] if title else [])
	or_f = [["name", "like", f"%{txt}%"]] + ([[title, "like", f"%{txt}%"]] if title else []) if txt else None
	filters = f.link_filters(values) if f.link_filters else {}
	if meta.has_field("disabled"):
		filters.setdefault("disabled", 0)
	rows = frappe.get_list(doctype, filters=filters, or_filters=or_f, fields=fields, limit_page_length=20, order_by="modified desc")
	return [{"value": r.name, "label": r.get(title) or r.name} for r in rows]


@frappe.whitelist()
def items(key: str, txt: str = "", values=None) -> list[dict]:
	d = _d(key)
	if not d.lines:
		return []
	txt = (txt or "").strip()
	if not txt:
		return []
	f = {"disabled": 0, "has_variants": 0, **d.lines.item_filters}
	fields = ["name", "item_name", "stock_uom", "last_purchase_rate", "purchase_uom", "sales_uom"]
	codes = frappe.get_all("Item Barcode", {"barcode": txt}, pluck="parent", limit=5)
	if codes:
		rows = frappe.get_list("Item", filters={**f, "name": ("in", codes)}, fields=fields, limit_page_length=5)
	else:
		rows = frappe.get_list(
			"Item",
			filters=f,
			or_filters=[["name", "like", f"%{txt}%"], ["item_name", "like", f"%{txt}%"]],
			fields=fields,
			order_by="item_name asc",
			limit_page_length=20,
		)
	values = _json(values)
	if d.lines.units:
		# in its unit for this form (the item's purchase or sales unit, else its stock unit), priced in it
		from rx_ui.forms.base import units_of

		units = units_of([r.name for r in rows])
		picks = []
		for r in rows:
			mine = units.get(r.name) or [{"uom": r.stock_uom, "factor": 1.0}]
			want = d.default_unit(r)
			picks.append(next((u for u in mine if u["uom"] == want), mine[0]))
		rates = d.unit_rates([(r.name, u["uom"], u["factor"]) for r, u in zip(rows, picks, strict=True)], values) if d.lines.rate else []
		return [
			{
				"item_code": r.name,
				"item_name": r.item_name,
				"uom": u["uom"],
				"conversion_factor": u["factor"],
				"uoms": units.get(r.name) or [u],
				"rate": rates[i] if d.lines.rate else None,
			}
			for i, (r, u) in enumerate(zip(rows, picks, strict=True))
		]
	priced = d.item_rates([r.name for r in rows], values) if d.lines.priced else {}
	return [
		{
			"item_code": r.name,
			"item_name": r.item_name,
			"uom": r.stock_uom,
			"rate": (priced.get(r.name) if d.lines.priced else flt(r.last_purchase_rate)) if d.lines.rate else None,
		}
		for r in rows
	]


@frappe.whitelist()
def rates(key: str, values=None, items=None) -> dict:
	"""The lines' rates again after a field that prices them changed (Field.reprices)."""
	d = _d(key)
	if not d.lines or not d.lines.priced:
		return {}
	codes = json.loads(items) if isinstance(items, str) else (items or [])
	return d.item_rates([*dict.fromkeys(codes)], _json(values))  # (this module has its own list())


@frappe.whitelist()
def unit_rates(key: str, values=None, lines=None) -> list[dict]:
	"""Each line's price in its unit ([{item_code, uom}] -> [{uom, factor, rate}], in order): a
	unit chosen on a line, or all the lines again after the price list changed."""
	d = _d(key)
	if not d.lines or not d.lines.units:
		return []
	from rx_ui.forms.base import units_of

	rows = [x for x in (_json(lines) if isinstance(lines, str) else (lines or [])) if x and x.get("item_code")]
	units = units_of([x["item_code"] for x in rows])
	pairs = []
	for x in rows:
		mine = units.get(x["item_code"]) or []
		u = next((u for u in mine if u["uom"] == x.get("uom")), mine[0] if mine else {"uom": x.get("uom"), "factor": 1.0})
		pairs.append((x["item_code"], u["uom"], u["factor"]))
	rates = d.unit_rates(pairs, _json(values)) if d.lines.rate else [None] * len(pairs)
	return [{"uom": u, "factor": f, "rate": r} for (_i, u, f), r in zip(pairs, rates, strict=True)]


@frappe.whitelist()
def fill(key: str, fieldname: str, value: str, values=None) -> list[dict]:
	d = _d(key)
	f = d.field(fieldname)
	if not f or not f.fills_lines:
		frappe.throw(_("{0} doesn't fill the lines.").format(fieldname))
	return d.fill(fieldname, value, _json(values))


STATUS = {"Draft": 0, "Submitted": 1, "Cancelled": 2}


@frappe.whitelist()
def list(key: str, txt: str = "", status: str = "", start: int = 0) -> dict:  # noqa: A001 -- the API's name
	d = _d(key)
	meta = frappe.get_meta(d.doctype)
	filters = [*d.list_filters()]
	tabs = d.list_tabs() if status and status not in STATUS else {}
	if status in STATUS:
		filters.append(["docstatus", "=", STATUS[status]])
	elif status in tabs:
		filters += tabs[status]
	or_f = None
	if txt:
		or_f = [["name", "like", f"%{txt}%"]]
		if d.title_field and meta.has_field(d.title_field):
			or_f.append([d.title_field, "like", f"%{txt}%"])
	fields = ["name", "docstatus", "modified"]
	for fn in ([d.title_field] if d.title_field else []) + [f for f, _l, _t in d.list_fields]:
		if meta.has_field(fn) and fn not in fields:
			fields.append(fn)
	if meta.has_field("currency") and "currency" not in fields:
		fields.append("currency")
	if meta.has_field("workflow_state"):  # a draft waiting for approval shows as that
		fields.append("workflow_state")
	if meta.has_field("status") and "status" not in fields:  # the badge's colour
		fields.append("status")
	rows = frappe.get_list(
		d.doctype, filters=filters, or_filters=or_f, fields=fields, order_by="modified desc",
		limit_start=cint(start), limit_page_length=21,
	)
	seen, out = set(), []
	for r in rows:  # a child-table filter can return a document twice
		if r.name not in seen:
			seen.add(r.name)
			out.append(r)
	more = len(out) > 20
	desk = f"/app/{_slug(d.doctype)}"
	if status in STATUS:
		desk += f"?docstatus={STATUS[status]}"
	return {"rows": out[:20], "more": more, "desk_list_url": desk}


def _view(d, doc) -> dict:
	from rx_ui.api.doc_actions import actions_of

	why = d.complex(doc)
	can_write = doc.docstatus == 0 and bool(frappe.has_permission(d.doctype, "write", doc=doc))
	slug = _slug(d.doctype)
	q = f"doctype={frappe.utils.quote(d.doctype)}&name={frappe.utils.quote(doc.name)}"
	return {
		"doctype": d.doctype,
		"name": doc.name,
		"docstatus": doc.docstatus,
		"status": doc.get("status") or ("Draft", "Submitted", "Cancelled")[doc.docstatus],
		"title": doc.get(d.title_field) if d.title_field else doc.name,
		"values": d.values_of(doc),
		"labels": d.labels_of(doc),
		"lines": d.lines_of(doc),
		"totals": d.totals(doc),
		"complex": why,
		"note": d.note(doc),
		"steps": d.steps(doc),
		"can_edit": can_write and not why,
		"can_submit": doc.docstatus == 0 and d.can_submit(doc) and not why,
		# a submitted one whose lines may still change (the desk's Update Items)
		"can_update": doc.docstatus == 1 and not why and d.can_update_items(doc),
		"state": doc.get("workflow_state") if doc.meta.has_field("workflow_state") else None,
		"desk_url": f"/app/{slug}/{frappe.utils.quote(doc.name)}",
		"print_url": f"/printview?{q}&trigger_print=1",
		"pdf_url": f"/api/method/frappe.utils.print_format.download_pdf?{q}",
		"modified": str(doc.modified),
		# cancel, delete, amend, hold / close / re-open… as this person may (rx_ui.api.doc_actions)
		"actions": actions_of(doc),
	}


@frappe.whitelist()
def get(key: str, name: str) -> dict:
	d = _d(key)
	doc = frappe.get_doc(d.doctype, name)
	doc.check_permission("read")
	return _view(d, doc)


def _build(d, data: dict, name: str | None, checking: bool = True):
	values = data.get("values") or {}
	lines = [frappe._dict(x) for x in (data.get("lines") or []) if x and x.get("item_code")] if d.lines else []
	if checking:
		d.check(values, lines)
	if name:
		doc = frappe.get_doc(d.doctype, name)
		doc.check_permission("write")
		if doc.docstatus != 0:
			frappe.throw(_("{0} is already submitted: open it in the desk to change it.").format(name))
		if why := d.complex(doc):
			frappe.throw(_("{0} can't be changed here: {1} Open it in the desk.").format(name, why))
		if data.get("modified") and str(doc.modified) != str(data["modified"]):
			frappe.throw(_("{0} was changed by someone else since you opened it. Open it again.").format(name))
	else:
		doc = d.new_doc(values, lines)
	d.apply(doc, values, lines)
	return doc


@frappe.whitelist(methods=["POST"])
def save(key: str, data, name: str | None = None, submit: int = 0) -> dict:
	d = _d(key)
	doc = _build(d, _json(data), name)
	doc.save() if not doc.is_new() else doc.insert()
	if cint(submit):
		d.submit(doc)
	return _view(d, doc)


@frappe.whitelist(methods=["POST"])
def preview(key: str, data, name: str | None = None) -> dict:
	"""The totals of what's typed, as saving would make them (taxes, discounts, ERPNext's
	rounding), without saving: the screen's totals while typing. Nothing to show (no items yet,
	a field still missing, anything ERPNext refuses): {"totals": None}."""
	d = _d(key)
	data = _json(data)
	if not d.lines or not any(flt(x.get("qty")) > 0 for x in (data.get("lines") or []) if x):
		return {"totals": None}
	if name:
		frappe.get_doc(d.doctype, name).check_permission("read")
	frappe.flags.mute_messages = True
	try:
		data["lines"] = [x for x in data.get("lines") or [] if x and flt(x.get("qty")) > 0]
		doc = _build(d, data, name, checking=False)
		out = {"totals": d.totals(doc), "labels": d.labels_of(doc), "values": d.values_of(doc)}
		if d.money and d.money.capped:
			from rx_ui.forms import money

			out["discount"] = {"given": money.discount_given(doc), "limit": money.discount_limit()}
		return out
	except (frappe.ValidationError, frappe.PermissionError, frappe.DoesNotExistError):
		return {"totals": None}
	finally:
		frappe.flags.mute_messages = False
		frappe.db.rollback()
		frappe.local.message_log = []


@frappe.whitelist(methods=["POST"])
def update_items(key: str, name: str, lines, modified: str | None = None) -> dict:
	"""A submitted document's lines changed (the desk's Update Items): quantities, rates,
	lines added or removed, within what's already received or billed."""
	d = _d(key)
	doc = frappe.get_doc(d.doctype, name)
	doc.check_permission("read")
	if doc.docstatus != 1 or d.complex(doc) or not d.can_update_items(doc):
		frappe.throw(_("{0}'s items can't be changed now.").format(name), frappe.PermissionError)
	if modified and str(doc.modified) != str(modified):
		frappe.throw(_("{0} was changed by someone else since you opened it. Open it again.").format(name))
	rows = [frappe._dict(x) for x in (_json(lines) or []) if x and x.get("item_code")]
	if not [r for r in rows if flt(r.get("qty")) > 0]:
		frappe.throw(_("Keep at least one item."))
	d.update_items(doc, rows)
	return _view(d, frappe.get_doc(d.doctype, name))


@frappe.whitelist(methods=["POST"])
def to_desk(key: str, data=None, name: str | None = None) -> dict:
	"""Save what's typed as a draft and give its desk address. A document that can't be
	edited here (submitted, complex) just opens; with nothing typed, the desk's new form."""
	d = _d(key)
	data = _json(data)
	if name:
		doc = frappe.get_doc(d.doctype, name)
		doc.check_permission("read")
		if doc.docstatus == 0 and not d.complex(doc) and data:
			doc = _build(d, data, name)
			doc.save()
		return {"url": f"/app/{_slug(d.doctype)}/{frappe.utils.quote(doc.name)}", "name": doc.name}
	if not data or not (any(v not in (None, "", 0) for v in (data.get("values") or {}).values()) or data.get("lines")):
		return {"url": f"/app/{_slug(d.doctype)}/new", "name": None}
	doc = _build(d, data, None)
	doc.insert()
	return {"url": f"/app/{_slug(d.doctype)}/{frappe.utils.quote(doc.name)}", "name": doc.name}
