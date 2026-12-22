"""Item names (/rx/item-names): the wording suppliers use on their invoices, and customers on
their requests, for our items (rx_stock's Rx Supplier Item Alias), so an imported invoice or
request matches by itself next time.

Suppliers / Customers  each saved wording: whose, the words (as rx_stock compares them:
            lower case, punctuation dropped), our item, how many times it was confirmed, when;
            search, by supplier or customer; change the item (a wrong match), remove one (stock
            and purchase managers), add one before the first invoice comes
Rx_stock learns these itself whenever someone confirms a line of an imported invoice or request.
"""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import cint

ALIAS = "Rx Supplier Item Alias"
PAGE = 100
KINDS = {"supplier": ("Supplier", "supplier_name"), "customer": ("Customer", "customer_name")}


def _on() -> bool:
	return "rx_stock" in frappe.get_installed_apps() and bool(frappe.db.exists("DocType", ALIAS))


def can_use(user: str | None = None) -> bool:
	return _on() and bool(frappe.has_permission(ALIAS, "write", user=user))


def _need() -> None:
	if not can_use():
		frappe.throw(_("You can't change item names."), frappe.PermissionError)


def _norm(text: str | None) -> str:
	from rx_stock.ui_api import normalise_name as norm

	return norm(text)


def _kind(kind: str) -> str:
	if kind not in KINDS:
		frappe.throw(_("Suppliers or customers."))
	return kind


@frappe.whitelist()
def overview(kind: str = "supplier", party: str | None = None, txt: str | None = None, start: int = 0) -> dict:
	_need()
	kind = _kind(kind)
	other = "customer" if kind == "supplier" else "supplier"
	f = {kind: ("is", "set")}
	if party:
		f[kind] = party
	or_filters = None
	if txt and txt.strip():
		t = f"%{_norm(txt) or txt.strip()}%"
		or_filters = [["normalized_text", "like", t], ["item_code", "like", t]]
	rows = frappe.get_all(ALIAS, filters=f, or_filters=or_filters, fields=["name", kind, "normalized_text", "item_code", "times_confirmed", "modified"], order_by="modified desc", start=cint(start), limit=PAGE + 1)
	more = len(rows) > PAGE
	rows = rows[:PAGE]
	dt, label = KINDS[kind]
	parties = {r[kind] for r in rows if r[kind]}
	pnames = dict(frappe.get_all(dt, {"name": ("in", list(parties))}, ["name", label], as_list=True)) if parties else {}
	items = {r.item_code for r in rows}
	inames = dict(frappe.get_all("Item", {"name": ("in", list(items))}, ["name", "item_name"], as_list=True)) if items else {}
	out = [
		{
			"name": r.name,
			"party": r[kind],
			"party_name": pnames.get(r[kind]) or r[kind],
			"text": r.normalized_text,
			"item_code": r.item_code,
			"item_name": inames.get(r.item_code) or r.item_code,
			"times": cint(r.times_confirmed),
			"modified": str(r.modified)[:10],
		}
		for r in rows
	]
	counts = {k: frappe.db.count(ALIAS, {k: ("is", "set")}) for k in KINDS}
	top = frappe.db.sql(f"select `{kind}`, count(*) n from `tab{ALIAS}` where ifnull(`{kind}`, '') != '' group by `{kind}` order by n desc limit 50")
	tnames = dict(frappe.get_all(dt, {"name": ("in", [t[0] for t in top])}, ["name", label], as_list=True)) if top else {}
	return {
		"rows": out,
		"more": more,
		"counts": counts,
		"parties": [{"value": p, "label": f"{tnames.get(p) or p} ({n})"} for p, n in top],
		"can_remove": bool(frappe.has_permission(ALIAS, "delete")),
		"other": other,
	}


@frappe.whitelist()
def search(kind: str, txt: str = "") -> list[dict]:
	"""Suppliers, customers or items to pick."""
	_need()
	t = f"%{(txt or '').strip()}%"
	if kind == "item":
		rows = frappe.get_list("Item", {"disabled": 0, "has_variants": 0}, ["name", "item_name"], or_filters=[["name", "like", t], ["item_name", "like", t]], order_by="item_name", limit_page_length=20)
		return [{"value": r.name, "label": r.item_name, "description": r.name} for r in rows]
	dt, label = KINDS[_kind(kind)]
	rows = frappe.get_list(dt, {"disabled": 0}, ["name", label], or_filters=[["name", "like", t], [label, "like", t]], order_by=label, limit_page_length=20)
	return [{"value": r.name, "label": r.get(label) or r.name, "description": r.name if r.get(label) != r.name else None} for r in rows]


@frappe.whitelist(methods=["POST"])
def save(values, name: str | None = None) -> dict:
	"""Add a wording (kind, party, text, item), or point a saved one at another item."""
	_need()
	v = json.loads(values) if isinstance(values, str) else (values or {})
	item = v.get("item_code")
	if not item or not frappe.db.exists("Item", item):
		frappe.throw(_("Choose our item."))
	if name:
		doc = frappe.get_doc(ALIAS, name)
		doc.item_code = item
		doc.save()
		return {"name": doc.name}
	kind = _kind(v.get("kind") or "supplier")
	party = v.get("party")
	if not party or not frappe.db.exists(KINDS[kind][0], party):
		frappe.throw(_("Choose the {0}.").format(_(kind)))
	key = _norm(v.get("text"))
	if not key:
		frappe.throw(_("Type the words they use."))
	if same := frappe.db.get_value(ALIAS, {kind: party, "normalized_text": key}, ["name", "item_code"], as_dict=True):
		frappe.throw(_("{0} already has \"{1}\" (for {2}): change that one.").format(party, key, same.item_code))
	doc = frappe.get_doc({"doctype": ALIAS, kind: party, "normalized_text": key, "item_code": item, "times_confirmed": 0}).insert()
	return {"name": doc.name, "text": key}


@frappe.whitelist(methods=["POST"])
def remove(name: str) -> dict:
	_need()
	if not frappe.has_permission(ALIAS, "delete"):
		frappe.throw(_("Stock and purchase managers remove item names."), frappe.PermissionError)
	frappe.delete_doc(ALIAS, name)
	return {"removed": name}
