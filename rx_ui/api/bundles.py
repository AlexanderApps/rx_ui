"""Product bundles (/rx/items/bundles), ERPNext's Product Bundle: several items sold as one
(a starter kit, a malaria pack). The bundle is an item of its own, not kept in stock; selling
it takes its components out of stock (ERPNext does that on the sale).

list     the bundles, with their components and price
context  one bundle (or a new one): its name, group, components and price, and what the
         components come to at their own prices (a hint for the bundle's price)
save     a new bundle: its item (not a stock item, for sale, the group's code) and the bundle;
         or changes to one: components, description, price, turned off. The price goes on the
         person's till list, as for a new item.
"""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import cint, flt

from rx_ui.api import items as I

PB = "Product Bundle"


def can_use(user: str | None = None) -> bool:
	user = user or frappe.session.user
	return bool(frappe.has_permission(PB, "create", user=user)) and bool(frappe.has_permission("Item", "create", user=user))


def _need() -> None:
	if not can_use():
		frappe.throw(_("You can't make product bundles."), frappe.PermissionError)


def _price(item_code: str, uom: str | None = None) -> float | None:
	pl = I._price_list()
	if not pl:
		return None
	f = {"item_code": item_code, "price_list": pl, "customer": ("is", "not set"), "batch_no": ("is", "not set")}
	rows = frappe.get_all("Item Price", f, ["uom", "price_list_rate"])
	stock_uom = frappe.get_cached_value("Item", item_code, "stock_uom")
	for r in rows:
		if (r.uom or stock_uom) == (uom or stock_uom):
			return flt(r.price_list_rate)
	return None


@frappe.whitelist()
def listing() -> dict:
	_need()
	rows = frappe.get_list(PB, fields=["name", "new_item_code", "description", "disabled"], order_by="modified desc", limit_page_length=100)
	names = dict(frappe.get_all("Item", {"name": ("in", [r.new_item_code for r in rows] or [""])}, ["name", "item_name"], as_list=True))
	counts = dict(frappe.db.sql("select parent, count(*) from `tabProduct Bundle Item` where parent in %(p)s group by parent", {"p": [r.name for r in rows] or [""]}))
	for r in rows:
		r.item_name = names.get(r.new_item_code) or r.new_item_code
		r.components = cint(counts.get(r.name))
		r.price = _price(r.new_item_code)
	return {"rows": rows, "currency": _currency(), "desk_list_url": "/app/product-bundle"}


def _currency() -> str | None:
	pl = I._price_list()
	return frappe.db.get_value("Price List", pl, "currency") if pl else None


@frappe.whitelist()
def component(item_code: str) -> dict:
	_need()
	it = frappe.db.get_value("Item", item_code, ["name", "item_name", "stock_uom", "is_stock_item", "disabled"], as_dict=True)
	if not it or it.disabled:
		frappe.throw(_("No item {0}").format(item_code))
	return {"item_code": it.name, "item_name": it.item_name, "uom": it.stock_uom, "price": _price(it.name), "stock": bool(it.is_stock_item)}


@frappe.whitelist()
def context(name: str | None = None) -> dict:
	_need()
	new = I.new_context()
	out = {
		"groups": new["groups"],
		"group": new["group"],
		"code": new["code"],
		"price_list": new["price_list"],
		"can_price": new["can_price"],
		"currency": new["currency"],
	}
	if name:
		doc = frappe.get_doc(PB, name)
		doc.check_permission("read")
		it = frappe.db.get_value("Item", doc.new_item_code, ["item_name", "item_group"], as_dict=True) or {}
		out.update(
			{
				"name": doc.name,
				"item_code": doc.new_item_code,
				"item_name": it.get("item_name"),
				"item_group": it.get("item_group"),
				"description": doc.description,
				"disabled": cint(doc.disabled),
				"price": _price(doc.new_item_code),
				"rows": [
					{**component(r.item_code), "qty": flt(r.qty), "uom": r.uom or frappe.get_cached_value("Item", r.item_code, "stock_uom")}
					for r in doc.items
				],
				"desk_url": f"/app/product-bundle/{frappe.utils.quote(doc.name)}",
			}
		)
	return out


def _rows(rows) -> list[dict]:
	rows = json.loads(rows) if isinstance(rows, str) else (rows or [])
	out, seen = [], set()
	for r in rows:
		code = (r or {}).get("item_code")
		if not code:
			continue
		if code in seen:
			frappe.throw(_("{0} is in the bundle twice: put the quantity on one line.").format(code))
		seen.add(code)
		if flt(r.get("qty")) <= 0:
			frappe.throw(_("{0}: the quantity must be above zero.").format(code))
		if frappe.db.exists(PB, {"new_item_code": code}):
			frappe.throw(_("{0} is a bundle itself: a bundle can't hold another.").format(code))
		out.append({"item_code": code, "qty": flt(r["qty"]), "uom": r.get("uom") or frappe.get_cached_value("Item", code, "stock_uom")})
	if len(out) < 1:
		frappe.throw(_("Add the items in the bundle."))
	if len(out) == 1 and out[0]["qty"] == 1:
		frappe.throw(_("A bundle of one item, once, is just the item: add another, or more of it."))
	return out


def _set_price(item_code: str, price: float, uom: str) -> float | None:
	pl = I._price_list()
	if not pl or flt(price) <= 0 or not I.can_price():
		return None
	existing = frappe.db.get_value("Item Price", {"item_code": item_code, "price_list": pl, "uom": uom, "customer": ("is", "not set"), "batch_no": ("is", "not set")}, "name")
	ip = frappe.get_doc("Item Price", existing) if existing else frappe.get_doc({"doctype": "Item Price", "item_code": item_code, "price_list": pl, "uom": uom})
	ip.price_list_rate = flt(price)
	ip.flags.ignore_permissions = I._price_role() and not frappe.has_permission("Item Price", "write" if existing else "create")
	ip.save() if existing else ip.insert()
	return ip.price_list_rate


@frappe.whitelist(methods=["POST"])
def save(values, rows, name: str | None = None) -> dict:
	_need()
	v = frappe._dict(json.loads(values) if isinstance(values, str) else values)
	comps = _rows(rows)
	if name:
		doc = frappe.get_doc(PB, name)
		doc.check_permission("write")
		item_code = doc.new_item_code
		if (v.item_name or "").strip() and v.item_name.strip() != frappe.db.get_value("Item", item_code, "item_name"):
			it = frappe.get_doc("Item", item_code)
			it.item_name = v.item_name.strip()
			it.save()
	else:
		label = (v.item_name or "").strip()
		if not label:
			frappe.throw(_("Give the bundle a name."))
		made = I.create({"item_name": label, "item_group": v.item_group, "item_code": v.item_code, "is_stock_item": 0, "stock_uom": "Nos" if frappe.db.exists("UOM", "Nos") else None})
		item_code = made["item_code"]
		doc = frappe.new_doc(PB)
		doc.new_item_code = item_code
	if item_code in {c["item_code"] for c in comps}:
		frappe.throw(_("A bundle can't hold itself."))
	doc.description = (v.description or "").strip() or None
	doc.disabled = cint(v.disabled)
	doc.set("items", comps)
	doc.save() if not doc.is_new() else doc.insert()
	priced = _set_price(item_code, flt(v.price), frappe.get_cached_value("Item", item_code, "stock_uom")) if v.price not in (None, "") else None
	return {"name": doc.name, "item_code": item_code, "price": priced}
