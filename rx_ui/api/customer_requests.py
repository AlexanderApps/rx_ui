"""Customer requests (/rx/requests), on rx_stock's Rx Customer Request: products promised to
a named customer, followed until given or closed.

List        each request: customer and phone, branch, needed by (late ones flagged), what's
            asked and how far along (open / ready: stock arrived / partly given / given /
            closed); search by name, phone or product, by status and branch
New         customer (found by name or phone, or just a name and phone), address, needed by,
            the products (our items, or typed freely) and how many, a note; saving pings each
            product, so the demand shows in Asked for
A request   its lines: given so far, arrived, unavailable, given something else instead; Give
            (hand-over without a sale; a sale to the customer gives lines by itself), Something
            else (what the branch has instead now), Not available; call or WhatsApp the
            customer; managers close it with a reason, or reopen it
All through rx_stock.requests, so its rules and notices apply.
"""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, today

REQ, LINE = "Rx Customer Request", "Rx Customer Request Item"
OPEN = ("Open", "Ready", "Partly Fulfilled")
STATUSES = ("Open", "Ready", "Partly Fulfilled", "Fulfilled", "Closed")
PAGE = 100


def _on() -> bool:
	return "rx_stock" in frappe.get_installed_apps() and bool(frappe.db.exists("DocType", REQ))


def can_use(user: str | None = None) -> bool:
	return _on() and bool(frappe.has_permission(REQ, "write", user=user))


def badge(user: str | None = None) -> int:
	"""Requests whose stock has arrived (Ready) or that are late, at the person's branches."""
	if not can_use(user):
		return 0
	from rx_stock import ui_api as P

	mine = P.my_branches(user)
	cond = "and branch in %(b)s" if mine else ""
	return cint(
		frappe.db.sql(
			f"""select count(*) from `tab{REQ}` where status in %(open)s {cond}
			and (status = 'Ready' or (needed_by is not null and needed_by < %(today)s))""",
			{"open": OPEN, "b": tuple(mine or [""]), "today": today()},
		)[0][0]
	)


def _need() -> None:
	if not can_use():
		frappe.throw(_("You can't see customer requests."), frappe.PermissionError)


@frappe.whitelist()
def overview(status: str | None = "active", branch: str | None = None, txt: str | None = None, start: int = 0) -> dict:
	_need()
	from rx_stock import ui_api as P
	from rx_stock.ui_api import can_close_request as can_close, phone_key

	f = {}
	if status == "active":
		f["status"] = ("in", OPEN)
	elif status == "late":
		f.update({"status": ("in", OPEN), "needed_by": ("<", today())})
	elif status in STATUSES:
		f["status"] = status
	if branch:
		f["branch"] = branch
	or_filters = None
	if txt and txt.strip():
		t = txt.strip()
		digits = phone_key(t)
		or_filters = [["customer_name", "like", f"%{t}%"], ["name", "like", f"%{t}%"]]
		hits = frappe.get_all(LINE, {"parenttype": REQ, "product": ("like", f"%{t}%")}, pluck="parent", limit=200)
		if len(digits) >= 4:  # phones are typed with spaces and dashes
			hits += frappe.db.sql(
				f"select name from `tab{REQ}` where replace(replace(replace(phone, ' ', ''), '-', ''), '+', '') like %s limit 200",
				(f"%{digits[-7:]}%",),
				pluck=True,
			)
		if hits:
			or_filters.append(["name", "in", hits])
	rows = frappe.get_all(REQ, filters=f, or_filters=or_filters, fields=["name", "customer_name", "phone", "customer", "branch", "needed_by", "status", "creation", "closed_reason"], order_by="modified desc", start=cint(start), limit=PAGE + 1)
	more = len(rows) > PAGE
	rows = rows[:PAGE]
	# open ones first, soonest needed first (no date last), then the rest newest first
	rows.sort(key=lambda r: (r.status not in OPEN, r.needed_by is None if r.status in OPEN else False, str(r.needed_by or "") if r.status in OPEN else "", -r.creation.timestamp() if r.status not in OPEN else 0))
	lines = {}
	if rows:
		for l in frappe.get_all(LINE, {"parenttype": REQ, "parent": ("in", [r.name for r in rows])}, ["parent", "product", "qty", "fulfilled_qty", "line_status"], order_by="idx"):
			lines.setdefault(l.parent, []).append(l)
	t = getdate(today())
	for r in rows:
		ls = lines.get(r.name, [])
		r.lines = [{"product": l.product, "qty": flt(l.qty), "given": flt(l.fulfilled_qty), "status": l.line_status} for l in ls]
		r.late = bool(r.needed_by and r.status in OPEN and getdate(r.needed_by) < t)
		r.created = str(r.creation)[:10]
		r.needed_by = str(r.needed_by) if r.needed_by else None
		del r["creation"]
	counts = dict(frappe.db.sql(f"select status, count(*) from `tab{REQ}`" + (" where branch = %s" if branch else "") + " group by status", (branch,) if branch else ()))
	late = frappe.db.count(REQ, {"status": ("in", OPEN), "needed_by": ("<", today()), **({"branch": branch} if branch else {})})
	return {
		"rows": rows,
		"more": more,
		"counts": {**{s: cint(counts.get(s)) for s in STATUSES}, "active": sum(cint(counts.get(s)) for s in OPEN), "late": late},
		"branches": P.my_branches(),
		"can_close": can_close(),
	}


def _view(doc) -> dict:
	from rx_stock.ui_api import REQUEST_REASONS as REASONS, can_close_request as can_close

	items = [d.item for d in doc.items if d.item] + [d.substituted_with for d in doc.items if d.substituted_with]
	names = dict(frappe.get_all("Item", {"name": ("in", items)}, ["name", "item_name"], as_list=True)) if items else {}
	return {
		"name": doc.name,
		"customer_name": doc.customer_name,
		"phone": doc.phone,
		"address": doc.address,
		"customer": doc.customer,
		"branch": doc.branch,
		"needed_by": str(doc.needed_by) if doc.needed_by else None,
		"status": doc.status,
		"notes": doc.notes,
		"late": bool(doc.needed_by and doc.status in OPEN and getdate(doc.needed_by) < getdate(today())),
		"closed_reason": doc.closed_reason,
		"anonymised": cint(doc.anonymised),
		"created": str(doc.creation)[:16],
		"ready_on": str(doc.ready_on)[:16] if doc.ready_on else None,
		"lines": [
			{
				"row": d.name,
				"product": d.product,
				"item": d.item,
				"item_name": names.get(d.item),
				"qty": flt(d.qty),
				"given": flt(d.fulfilled_qty),
				"status": d.line_status,
				"instead": d.substituted_with,
				"instead_name": names.get(d.substituted_with),
			}
			for d in doc.items
		],
		"can_close": can_close(),
		"reasons": list(REASONS),
		"wa": _wa(doc.phone),
	}


def _wa(phone: str | None) -> str | None:
	import re

	digits = re.sub(r"\D", "", phone or "")
	if not digits:
		return None
	code = (frappe.db.get_single_value("Rx Delivery Settings", "country_code") if frappe.db.exists("DocType", "Rx Delivery Settings") else None) or "233"
	if digits.startswith("0"):
		digits = code + digits[1:]
	return f"https://wa.me/{digits}"


@frappe.whitelist()
def request(name: str) -> dict:
	_need()
	doc = frappe.get_doc(REQ, name)
	doc.check_permission("read")
	return _view(doc)


@frappe.whitelist()
def find_customers(txt: str = "") -> list[dict]:
	_need()
	from rx_stock.ui_api import find_customers as find

	return find(txt)


@frappe.whitelist()
def find_products(txt: str = "") -> dict:
	"""Our items and earlier asks for what's being typed (rx_stock's suggestions)."""
	_need()
	from rx_stock.ui_api import suggest

	return suggest(txt)


@frappe.whitelist(methods=["POST"])
def create(values) -> dict:
	"""A new request with its lines; rx_stock pings each product on save."""
	_need()
	from rx_stock import ui_api as P
	from rx_stock.ui_api import customer_by_phone

	v = json.loads(values) if isinstance(values, str) else (values or {})
	lines = [l for l in v.get("lines") or [] if (l.get("product") or "").strip() or l.get("item")]
	if not (v.get("customer_name") or "").strip() or not (v.get("phone") or "").strip():
		frappe.throw(_("Give the customer's name and phone."))
	if not lines:
		frappe.throw(_("Add what they asked for."))
	items = []
	for l in lines:
		item = l.get("item") or None
		product = (l.get("product") or "").strip() or (frappe.db.get_value("Item", item, "item_name") if item else "")
		if flt(l.get("qty") or 1) <= 0:
			frappe.throw(_("{0}: how many?").format(product))
		items.append({"product": product, "item": item, "qty": flt(l.get("qty")) or 1})
	branch = v.get("branch") or P.my_branch()
	if branch and branch not in P.my_branches():
		frappe.throw(_("That isn't one of your branches."), frappe.PermissionError)
	doc = frappe.get_doc(
		{
			"doctype": REQ,
			"customer_name": v["customer_name"].strip(),
			"phone": v["phone"].strip(),
			"address": (v.get("address") or "").strip() or None,
			"customer": v.get("customer") or customer_by_phone(v["phone"]) or None,
			"branch": branch,
			"needed_by": v.get("needed_by") or None,
			"notes": (v.get("notes") or "").strip() or None,
			"items": items,
		}
	).insert()
	return {"name": doc.name}


@frappe.whitelist(methods=["POST"])
def act(name: str, action: str, row: str | None = None, qty: float | None = None, item: str | None = None, reason: str | None = None) -> dict:
	"""give (row, qty in total) / instead (row, item) / unavailable (row) / available (row) /
	close (reason) / reopen, through rx_stock.requests."""
	_need()
	from rx_stock import ui_api as S

	if action == "give":
		S.fulfil_request(name, {row: flt(qty)})
	elif action == "instead":
		S.substitute_request(name, row, item)
	elif action in ("unavailable", "available"):
		S.request_unavailable(name, row, 1 if action == "unavailable" else 0)
	elif action == "close":
		S.close_request(name, reason)
	elif action == "reopen":
		S.reopen_request(name)
	else:
		frappe.throw(_("Unknown action."))
	return _view(frappe.get_doc(REQ, name))


@frappe.whitelist()
def instead(name: str) -> list[dict]:
	"""For each pending line, what the branch has instead now (rx_setup's alternatives)."""
	_need()
	from rx_stock.ui_api import request_alternatives as alternatives

	out = []
	for x in alternatives(name):
		out.append({"row": x["row"], "product": x["product"], "alts": [{"value": a.get("item_code") or a.get("item"), "label": a.get("item_name") or a.get("item_code"), "description": f"{flt(a.get('qty_here')):g} here" + (f" · {a.get('reason')}" if a.get("reason") else "")} for a in x["alts"]]})
	return out
