"""Quote a request (/rx/quotes), with Rx Stock: a customer's request (their LPO, a tender
list, a photo of a written list) read into Rx Stock's Rx Quotation Import, reviewed line by
line, and approved into a draft Quotation. Rx Stock does the reading, matching, checks
(stock, price, below cost, short expiry, controlled) and the Quotation; this is the short
way through it.

listing     requests waiting (reading, to review), then the latest approved or rejected
start       a new import from an uploaded file (and the customer, if known), then read:
            at once for a spreadsheet, in the background for a PDF or photo
get         one request: its customer, reference, warnings and lines with their checks
save        the customer and each line's item, quantity, "offer instead" and whether it's
            quoted; prices, stock and checks worked out again
approve     the draft Quotation (Rx Stock's approve); reject; create the customer read off
            the request

Teaching columns for an unusual layout, the price list and the warehouse are in the desk.
"""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import cint, flt

from rx_ui import scope

DOCTYPE = "Rx Quotation Import"
WAITING = ("Draft", "Reading", "Needs Review")
BLOCKING = ("Choose an item", "Not for sale", "Disabled")


def can_use(user: str | None = None) -> bool:
	if "rx_stock" not in frappe.get_installed_apps() or not frappe.db.exists("DocType", DOCTYPE):
		return False
	from rx_stock.permissions import can_quote

	user = user or frappe.session.user
	return can_quote(user) and bool(frappe.has_permission(DOCTYPE, "create", user=user))


def _need() -> None:
	if not can_use():
		frappe.throw(_("You can't quote customers' requests."), frappe.PermissionError)


def _api():
	from rx_stock.quotation_import import api

	return api


def _json(v):
	return json.loads(v) if isinstance(v, str) else (v or [])


def _who(r) -> str:
	return r.get("customer_name") or r.party or r.party_text or _("Customer not known yet")


@frappe.whitelist()
def listing() -> dict:
	_need()
	fields = ["name", "status", "quotation_to", "party", "party_text", "reference_no", "creation", "quotation", "modified"]
	waiting = frappe.get_list(DOCTYPE, {"status": ("in", WAITING)}, fields, order_by="creation desc", limit_page_length=30)
	done = frappe.get_list(DOCTYPE, {"status": ("in", ("Approved", "Rejected"))}, fields, order_by="modified desc", limit_page_length=10)
	names = [r.name for r in waiting + done]
	counts = dict(frappe.db.sql("select parent, count(*) from `tabRx Quotation Import Line` where parent in %(p)s group by parent", {"p": names or [""]}))
	custs = {r.party for r in waiting + done if r.quotation_to == "Customer" and r.party}
	cname = dict(frappe.get_all("Customer", {"name": ("in", list(custs) or [""])}, ["name", "customer_name"], as_list=True))
	for r in waiting + done:
		r.customer_name = cname.get(r.party)
		r.who = _who(r)
		r.lines = cint(counts.get(r.name))
		r.creation = str(r.creation)
	return {"waiting": waiting, "done": done, "desk_list_url": "/app/rx-quotation-import"}


@frappe.whitelist(methods=["POST"])
def start(file_url: str, customer: str | None = None) -> dict:
	"""A new import of an uploaded request, read straight away."""
	_need()
	f = frappe.db.get_value("File", {"file_url": file_url}, ["name", "owner"], as_dict=True)
	if not f or (f.owner != frappe.session.user and not frappe.has_permission("File", "read", f.name)):
		frappe.throw(_("Upload the request again."))
	doc = frappe.new_doc(DOCTYPE)
	doc.quotation_to = "Customer"
	doc.party = customer or None
	doc.file = file_url
	doc.status = "Draft"
	doc.warehouse = scope.default_warehouse([w["name"] for w in scope.my_warehouses()])
	doc.insert()
	file = frappe.get_doc("File", f.name)
	if not file.attached_to_name:  # the upload, now the request's own file
		file.attached_to_doctype, file.attached_to_name = DOCTYPE, doc.name
		file.save(ignore_permissions=True)
	_api().read_file(doc.name)
	return get(doc.name)


def _alts(text: str | None) -> list[dict]:
	"""'CODE (12 · same generic), …' as choices."""
	out = []
	for part in (text or "").split("), "):
		part = part.strip().rstrip(")")
		if not part:
			continue
		code, _sep, rest = part.partition(" (")
		qty, _sep, label = rest.partition(" · ")
		out.append({"value": code, "qty": flt(qty), "label": label})
	names = dict(frappe.get_all("Item", {"name": ("in", [o["value"] for o in out] or [""])}, ["name", "item_name"], as_list=True))
	for o in out:
		o["item_name"] = names.get(o["value"]) or o["value"]
	return out


@frappe.whitelist()
def get(name: str) -> dict:
	_need()
	doc = frappe.get_doc(DOCTYPE, name)
	doc.check_permission("read")
	cust = doc.party if doc.quotation_to == "Customer" else None
	alt_names = dict(frappe.get_all("Item", {"name": ("in", [r.alternative for r in doc.items if r.alternative] or [""])}, ["name", "item_name"], as_list=True))
	lines = []
	for r in doc.items:
		checks = [c for c in (r.checks or "").split("\n") if c]
		lines.append(
			{
				"idx": r.idx,
				"description": r.description,
				"customer_code": r.customer_code,
				"item_code": r.item_code,
				"item_name": r.item_name,
				"qty": flt(r.qty),
				"rate": flt(r.rate) if r.rate is not None else None,
				"target_rate": flt(r.target_rate) or None,
				"available": flt(r.available) if r.available is not None else None,
				"alternative": r.alternative,
				"alternative_name": alt_names.get(r.alternative),
				"alternatives": _alts(r.alternatives),
				"include": cint(r.include),
				"checks": [{"text": c, "blocking": c.startswith(BLOCKING)} for c in checks],
				"confidence": flt(r.confidence),
				"matched_by": r.match_method,
			}
		)
	quoted = [x for x in lines if x["include"]]
	total = sum(flt(x["rate"]) * flt(x["qty"]) for x in quoted if x["rate"] and x["item_code"])
	q = doc.quotation
	co = scope.default_company()
	return {
		"name": doc.name,
		"status": doc.status,
		"quotation_to": doc.quotation_to,
		"party": doc.party,
		"customer_name": frappe.db.get_value("Customer", cust, "customer_name") if cust else None,
		"party_text": doc.party_text,
		"reference_no": doc.reference_no,
		"reference_date": str(doc.reference_date) if doc.reference_date else None,
		"warehouse": doc.warehouse,
		"price_list": _api()._price_list(doc) if doc.status == "Needs Review" else doc.price_list,
		"warnings": [w for w in (doc.warnings or "").split("\n") if w],
		"lines": lines,
		"total": flt(total, 2),
		"currency": frappe.get_cached_value("Company", co, "default_currency") if co else None,
		"editable": doc.status == "Needs Review" and bool(frappe.has_permission(DOCTYPE, "write", doc=doc)),
		"can_create_customer": bool(frappe.has_permission("Customer", "create")),
		"file": doc.file,
		"quotation": q,
		"quotation_url": f"/app/quotation/{frappe.utils.quote(q)}" if q else None,
		"quotation_pdf": f"/api/method/frappe.utils.print_format.download_pdf?doctype=Quotation&name={frappe.utils.quote(q)}" if q else None,
		"desk_url": f"/app/rx-quotation-import/{frappe.utils.quote(doc.name)}",
		"modified": str(doc.modified),
	}


@frappe.whitelist(methods=["POST"])
def save(name: str, lines, customer: str | None = None, modified: str | None = None) -> dict:
	"""The person's choices on each line; prices, stock and checks worked out again."""
	_need()
	api = _api()
	doc = api._doc(name)
	if doc.status != "Needs Review":
		frappe.throw(_("This request is {0}.").format(doc.status))
	if modified and str(doc.modified) != str(modified):
		frappe.throw(_("{0} was changed by someone else since you opened it. Open it again.").format(name))
	if customer is not None:
		if customer and not frappe.db.exists("Customer", customer):
			frappe.throw(_("No customer {0}").format(customer))
		doc.quotation_to, doc.party = "Customer", customer or None
	by_idx = {cint(x.get("idx")): x for x in _json(lines)}
	for r in doc.items:
		x = by_idx.get(r.idx)
		if not x:
			continue
		code = x.get("item_code") or None
		if code and not frappe.db.exists("Item", code):
			frappe.throw(_("Line {0}: no item {1}").format(r.idx, code))
		r.item_code = code
		r.qty = flt(x.get("qty")) or 1
		r.alternative = x.get("alternative") or None
		r.include = cint(x.get("include"))
	api._flag(doc, api._settings())
	doc.save()
	return get(name)


@frappe.whitelist(methods=["POST"])
def approve(name: str, lines=None, customer: str | None = None, modified: str | None = None) -> dict:
	_need()
	if lines is not None:
		save(name, lines, customer, modified)
	_api().approve(name)
	return get(name)


@frappe.whitelist(methods=["POST"])
def reject(name: str) -> dict:
	_need()
	_api().reject(name)
	return get(name)


@frappe.whitelist(methods=["POST"])
def create_customer(name: str, customer_name: str) -> dict:
	_need()
	if not (customer_name or "").strip():
		frappe.throw(_("Type the customer's name."))
	_api().create_customer(name, customer_name)
	return get(name)


@frappe.whitelist()
def items(txt: str = "") -> list[dict]:
	"""Items that can be quoted, for a line's item."""
	_need()
	txt = (txt or "").strip()
	or_f = [["name", "like", f"%{txt}%"], ["item_name", "like", f"%{txt}%"]] if txt else None
	rows = frappe.get_list("Item", {"disabled": 0, "is_sales_item": 1, "has_variants": 0}, ["name", "item_name"], or_filters=or_f, order_by="item_name", limit_page_length=20)
	return [{"value": r.name, "label": r.item_name, "description": r.name} for r in rows]


def badge(user: str | None = None) -> int:
	"""Requests read and waiting for review."""
	return frappe.db.count(DOCTYPE, {"status": "Needs Review"})
