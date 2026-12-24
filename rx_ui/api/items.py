"""Items (/rx): a new item in one short form, and an item's selling price and shelf from its
card (Item lookup).

  New item     name, group, generic (suggested from the name: rx_care's suggestions, a new one
               made with its ingredient, strength, form and ATC code when picked), dosage form,
               unit and the other units it comes in (Box = 100 Tablet), storage, controlled,
               a barcode, a selling price, and alternatives (items that can be given instead:
               the same generic, the same ATC class, or any item found). The code comes from
               rx_setup's item codes (the group's prefix and the next number), unless the site
               types codes. Batches and expiry follow the site's Item defaults (rx_setup).
               Everything else (suppliers, taxes, variants) stays in the desk.
  Price        (rx_setup's price roles, or desk access to Item Price)
               the item's selling prices on the person's tills' price lists: change one, or
               take what the pricing rule gives from the last cost (rx_setup.pricing), and
               optionally keep it (Fixed Price: automatic pricing leaves it alone). Saved as
               the desk would, so lists based on this one follow.
  Shelf        where the item sits in one of the person's warehouses (rx_setup's shelf
               locations), chosen from that warehouse's locations.
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import cint, flt

from rx_ui import scope

PRICE_ROLES = {"System Manager", "Rx Setup Manager", "Rx Setup User", "Sales Manager", "Rx Price Manager"}  # rx_setup.pricing.PAGE_ROLES


def _has(app: str) -> bool:
	return app in frappe.get_installed_apps()


def can_create(user: str | None = None) -> bool:
	return bool(frappe.has_permission("Item", "create", user=user))


def _price_role(user: str | None = None) -> bool:
	user = user or frappe.session.user
	return user == "Administrator" or bool(PRICE_ROLES & set(frappe.get_roles(user)))


def can_price(user: str | None = None) -> bool:
	"""rx_setup's Pricing page's people (its roles, whatever the desk permissions on Item
	Price), or anyone the desk lets edit Item Price."""
	return _price_role(user) or bool(frappe.has_permission("Item Price", "write", user=user))


def can_shelf(user: str | None = None) -> bool:
	if not _has("rx_setup") or not frappe.db.exists("DocType", "Rx Shelf Location"):
		return False
	from rx_setup.ui_api.shelf_locations import enabled

	return enabled() and bool(frappe.has_permission("Item", "write", user=user))


# ---- new item -------------------------------------------------------------------------------------
def _options(doctype: str, fieldname: str) -> list[str]:
	f = frappe.get_meta(doctype).get_field(fieldname)
	return [o for o in (f.options or "").split("\n") if o] if f else []


def _code_mode(group: str | None, current: str | None = None) -> dict:
	"""rx_setup's item codes: the mode and the next free code; current (a duplicate's
	original code) → in Typed mode a free copy of it (CODE-2)."""
	if not _has("rx_setup"):
		return {"mode": "Typed"}
	from rx_setup.ui_api.item_codes import next_code

	return next_code(group, current=current) if current else next_code(group)


@frappe.whitelist()
def new_context() -> dict:
	if not can_create():
		frappe.throw(_("You can't add items."), frappe.PermissionError)
	group = frappe.db.get_single_value("Stock Settings", "item_group")
	meta = frappe.get_meta("Item")
	return {
		"groups": frappe.get_all("Item Group", {"is_group": 0}, pluck="name", order_by="name"),
		"group": group if group and not frappe.db.get_value("Item Group", group, "is_group") else None,
		"uom": frappe.db.get_single_value("Stock Settings", "stock_uom") or "Nos",
		"dosage_forms": _options("Item", "rx_dosage_form"),
		"storage": _options("Item", "rx_storage"),
		"schedules": _options("Item", "rx_controlled_schedule"),
		"has": {f: meta.has_field(f) for f in ("rx_generic_name", "rx_dosage_form", "rx_storage", "rx_controlled", "rx_alternatives")},
		"suggests_generics": _has("rx_care"),
		"code": _code_mode(group),
		"price_list": _price_list(),
		"can_price": can_price(),
		"currency": frappe.db.get_value("Price List", _price_list(), "currency") if _price_list() else None,
	}


@frappe.whitelist()
def next_code(item_group: str | None = None) -> dict:
	"""The code the item would get in that group (a preview: nothing is reserved)."""
	return _code_mode(item_group)


@frappe.whitelist()
def search(kind: str, txt: str = "") -> list[dict]:
	"""Choices for the forms: units (UOM), bundle components, stock items (a count) or generics (Rx Generic)."""
	like = f"%{txt}%"
	if kind == "uom":
		rows = frappe.get_all("UOM", {"enabled": 1, "name": ("like", like)}, pluck="name", order_by="name", limit=20)
		return [{"value": r, "label": r} for r in rows]
	if kind == "component":  # what a product bundle can hold: items for sale, not bundles themselves
		bundles = frappe.get_all("Product Bundle", pluck="new_item_code")
		rows = frappe.get_list(
			"Item",
			{"disabled": 0, "is_sales_item": 1, "has_variants": 0, "name": ("not in", bundles or [""])},
			["name", "item_name"],
			or_filters=[["name", "like", like], ["item_name", "like", like]] if txt else None,
			order_by="item_name",
			limit_page_length=20,
		)
		return [{"value": r.name, "label": r.item_name, "description": r.name} for r in rows]
	if kind == "stock_item":  # what a stock count can list: stock items without serial numbers
		rows = frappe.get_list(
			"Item",
			{"disabled": 0, "is_stock_item": 1, "has_variants": 0, "has_serial_no": 0},
			["name", "item_name"],
			or_filters=[["name", "like", like], ["item_name", "like", like]] if txt else None,
			order_by="item_name",
			limit_page_length=20,
		)
		return [{"value": r.name, "label": r.item_name, "description": r.name} for r in rows]
	if kind == "generic" and frappe.db.exists("DocType", "Rx Generic"):
		rows = frappe.get_list("Rx Generic", or_filters=[["name", "like", like]], pluck="name", order_by="name", limit_page_length=20)
		return [{"value": r, "label": r} for r in rows]
	return []


@frappe.whitelist()
def generic_suggestions(item_name: str, item_code: str | None = None) -> list[dict]:
	"""The generics the item's name points to (rx_care's suggestions), best first: on file, or
	new (with what it would hold)."""
	if not can_create():
		frappe.throw(_("You can't add items."), frappe.PermissionError)
	if not _has("rx_care") or len((item_name or "").strip()) < 3:
		return []
	try:
		from rx_care.ui_api import suggest_generic as suggest_details

		return suggest_details(item_name, item_code)
	except Exception:  # noqa: BLE001 -- a suggestion is a nicety
		frappe.log_error(title="RxPharm Plus: generic suggestions")
		return []


@frappe.whitelist(methods=["POST"])
def pick_generic(generic: str, item_name: str | None = None) -> dict:
	"""A suggested generic chosen: a new one is made with what the suggestion says (rx_care),
	else found or made by name (rx_setup). Returns it with its form and ATC code."""
	if not can_create():
		frappe.throw(_("You can't add items."), frappe.PermissionError)
	if _has("rx_care"):
		from rx_care.ui_api import pick_generic as pick

		name = pick(generic, item_name)
	else:
		from rx_setup.ui_api.item_generic import use_generic

		name = use_generic(generic)
	g = frappe.db.get_value("Rx Generic", name, ["name", "dosage_form", "atc_code"], as_dict=True) or {}
	return {"name": name, "dosage_form": g.get("dosage_form"), "atc_code": g.get("atc_code")}


@frappe.whitelist()
def generic_info(generic: str) -> dict:
	g = frappe.db.get_value("Rx Generic", generic, ["name", "dosage_form", "atc_code"], as_dict=True) if frappe.db.exists("DocType", "Rx Generic") else None
	return {"name": generic, "dosage_form": g.dosage_form if g else None, "atc_code": g.atc_code if g else None}


@frappe.whitelist()
def alternative_suggestions(generic: str | None = None, atc_code: str | None = None, dosage_form: str | None = None) -> list[dict]:
	"""For a new item: items with the same generic (same form first), then the same ATC class
	(level 4, e.g. C08CA), sellable and not disabled. The matches rx_setup's alternatives
	engine makes by itself are shown so they can be listed on purpose; levels as there."""
	if not can_create():
		frappe.throw(_("You can't add items."), frappe.PermissionError)
	meta = frappe.get_meta("Item")
	if not meta.has_field("rx_generic_name"):
		return []
	out, seen = [], set()
	base = {"disabled": 0, "is_sales_item": 1, "has_variants": 0}
	fields = ["name", "item_name", "rx_generic_name", "rx_dosage_form", "rx_atc_code"]
	if generic:
		for r in frappe.get_all("Item", {**base, "rx_generic_name": generic}, fields, limit=20, order_by="item_name"):
			same_form = not dosage_form or not r.rx_dosage_form or r.rx_dosage_form == dosage_form
			out.append({"value": r.name, "label": r.item_name, "why": "Same medicine" if same_form else "Same medicine, other form", "rank": 1 if same_form else 3})
			seen.add(r.name)
	atc = (atc_code or (frappe.db.get_value("Rx Generic", generic, "atc_code") if generic else None) or "").strip().upper()
	if len(atc) >= 5:
		for r in frappe.get_all("Item", {**base, "rx_atc_code": ("like", f"{atc[:5]}%"), "name": ("not in", list(seen) or [""])}, fields, limit=15, order_by="item_name"):
			out.append({"value": r.name, "label": r.item_name, "why": "Same class (confirm)" if (r.rx_atc_code or "")[:7] != atc[:7] else "Same substance", "rank": 5 if (r.rx_atc_code or "")[:7] != atc[:7] else 2})
	return sorted(out, key=lambda x: (x["rank"], x["label"] or ""))[:20]


def _uoms(rows, stock_uom: str) -> list[dict]:
	out, seen = [], {stock_uom}
	for r in rows or []:
		uom, factor = (r.get("uom") or "").strip(), flt(r.get("factor"))
		if not uom:
			continue
		if uom in seen:
			frappe.throw(_("{0} is listed twice (or is the unit it's sold per).").format(uom))
		if not frappe.db.exists("UOM", uom):
			frappe.throw(_("No unit {0}.").format(uom))
		if factor <= 0:
			frappe.throw(_("How many {0} in a {1}?").format(stock_uom, uom))
		seen.add(uom)
		out.append({"uom": uom, "conversion_factor": factor})
	return out


@frappe.whitelist(methods=["POST"])
def create(values) -> dict:
	"""The new item, its barcode and its price; returns its code (the card opens on it)."""
	if not can_create():
		frappe.throw(_("You can't add items."), frappe.PermissionError)
	v = frappe._dict(frappe.parse_json(values) if isinstance(values, str) else values)
	name = (v.item_name or "").strip()
	if not name:
		frappe.throw(_("Give the item a name."))
	if not v.item_group:
		frappe.throw(_("Choose the item's group."))
	doc = frappe.new_doc("Item")
	doc.update({
		"item_name": name,
		"item_code": (v.item_code or "").strip().upper() or None,
		"item_group": v.item_group,
		"stock_uom": v.stock_uom or frappe.db.get_single_value("Stock Settings", "stock_uom") or "Nos",
		"is_stock_item": 1 if v.is_stock_item is None else cint(v.is_stock_item),
	})
	for f in ("rx_generic_name", "rx_dosage_form", "rx_storage"):
		if v.get(f) and doc.meta.has_field(f):
			doc.set(f, v.get(f))
	if doc.meta.has_field("rx_controlled") and cint(v.rx_controlled):
		doc.rx_controlled = 1
		if v.rx_controlled_schedule:
			doc.rx_controlled_schedule = v.rx_controlled_schedule
	if (v.barcode or "").strip():
		doc.append("barcodes", {"barcode": v.barcode.strip()})
	for u in _uoms(v.uoms, doc.stock_uom):
		doc.append("uoms", u)
	if v.alternatives and doc.meta.has_field("rx_alternatives"):
		for code in dict.fromkeys(v.alternatives):
			if code and frappe.db.exists("Item", code):
				doc.append("rx_alternatives", {"item": code})
	if not doc.item_code and _code_mode(v.item_group).get("mode") == "Typed":
		frappe.throw(_("Give the item a code: this site types item codes."))
	doc.insert()
	priced = None
	if flt(v.price) > 0 and can_price() and _price_list():
		ip = frappe.get_doc({"doctype": "Item Price", "item_code": doc.name, "price_list": _price_list(), "uom": doc.stock_uom, "price_list_rate": flt(v.price)})
		ip.flags.ignore_permissions = _price_role() and not frappe.has_permission("Item Price", "create")
		ip.insert()
		priced = ip.price_list_rate
	return {"item_code": doc.name, "item_name": doc.item_name, "price": priced}


# ---- duplicate ------------------------------------------------------------------------------------
# As the desk's Duplicate: the whole item copied (its units, defaults, taxes, reorder levels,
# alternatives… what the desk would copy: barcodes and other no-copy fields stay behind), under
# a new code from rx_setup's item codes (Typed: CODE-2), with the name and group given here.
def _source(item_code: str):
	if not can_create():
		frappe.throw(_("You can't add items."), frappe.PermissionError)
	src = frappe.get_doc("Item", item_code)
	src.check_permission("read")
	if src.variant_of:
		frappe.throw(_("{0} is a variant of {1}: make another variant from {1} in the desk.").format(src.name, src.variant_of))
	return src


@frappe.whitelist()
def duplicate_context(item_code: str) -> dict:
	src = _source(item_code)
	return {
		"item_code": src.name,
		"item_name": src.item_name,
		"item_group": src.item_group,
		"groups": frappe.get_all("Item Group", {"is_group": 0}, pluck="name", order_by="name"),
		"code": _code_mode(src.item_group, current=src.name),
	}


@frappe.whitelist(methods=["POST"])
def duplicate(item_code: str, item_name: str, item_group: str | None = None, code: str | None = None) -> dict:
	src = _source(item_code)
	name = (item_name or "").strip()
	if not name:
		frappe.throw(_("Give the copy a name."))
	group = item_group or src.item_group
	new = frappe.copy_doc(src)
	# as the desk does: a name or description that was only the code isn't carried over
	if new.description in (src.item_code, src.item_name):
		new.description = None
	new.item_name = name
	new.item_group = group
	typed = (code or "").strip().upper()
	if _code_mode(group, current=src.name).get("mode") == "Typed":
		if not typed or frappe.db.exists("Item", typed):
			frappe.throw(_("Give the copy a code of its own: this site types item codes."))
		new.item_code = typed
	else:
		new.item_code = src.name  # taken: rx_setup gives it the next free code on insert
	new.insert()
	return {"item_code": new.name, "item_name": new.item_name}


# ---- price ----------------------------------------------------------------------------------------
def _price_list() -> str | None:
	"""The list a new item's price goes on: the till's list for the person's branch, else the
	default selling list."""
	from rx_ui.api.stock import _price_lists

	lists = _price_lists()
	return lists[0] if lists else None


def _suggest(item_code: str, price_list: str) -> dict[str, dict]:
	"""uom -> what the pricing rule gives from the last cost (only where a rule prices this list)."""
	if not _has("rx_setup"):
		return {}
	try:
		from rx_setup.ui_api import pricing

		cfg = pricing.settings(price_list)
		if not cfg:
			return {}
		cost = pricing.last_costs([item_code], cfg).get(item_code)
		if not cost:
			return {}
		return {
			r["uom"]: {"price": r["computed"], "cost": cost[0], "from": cost[1], "markup": r["markup"], "vat": r["vat"] != 1}
			for r in pricing.proposal(item_code, cost[0], cfg)
		}
	except Exception:  # noqa: BLE001 -- a suggestion is a nicety
		frappe.log_error(title="RxPharm Plus: price suggestion")
		return {}


@frappe.whitelist()
def price_context(item_code: str) -> dict:
	if not can_price():
		frappe.throw(_("You can't change prices."), frappe.PermissionError)
	from rx_ui.api.stock import _price_lists

	it = frappe.db.get_value("Item", item_code, ["name", "item_name", "stock_uom"], as_dict=True)
	if not it:
		frappe.throw(_("No item {0}").format(item_code))
	fixed = frappe.get_meta("Item Price").has_field("rx_fixed_price")
	uoms = [it.stock_uom] + frappe.get_all("UOM Conversion Detail", {"parenttype": "Item", "parent": item_code, "uom": ("!=", it.stock_uom)}, pluck="uom")
	out = []
	for pl in _price_lists():
		rows = frappe.get_all(
			"Item Price",
			{"item_code": item_code, "price_list": pl, "customer": ("is", "not set"), "supplier": ("is", "not set"), "batch_no": ("is", "not set")},
			["name", "uom", "price_list_rate", "currency"] + (["rx_fixed_price"] if fixed else []),
		)
		have = {r.uom or it.stock_uom: r for r in rows}
		sugg = _suggest(item_code, pl)
		for u in uoms:
			r = have.get(u)
			if not r and u != it.stock_uom:
				continue  # a price per other unit only where one exists
			out.append({
				"price_list": pl, "uom": u, "name": r.name if r else None, "rate": flt(r.price_list_rate) if r else None,
				"fixed": bool(r and r.get("rx_fixed_price")), "suggest": sugg.get(u),
				"currency": (r.currency if r else None) or frappe.db.get_value("Price List", pl, "currency"),
			})
	return {"item_code": it.name, "item_name": it.item_name, "stock_uom": it.stock_uom, "rows": out, "fixed": fixed}


@frappe.whitelist(methods=["POST"])
def set_price(item_code: str, price_list: str, uom: str, rate: float, fixed: int = 0) -> dict:
	"""Set the item's general price on the list for the unit (made if missing). Saved as a
	document so lists that follow this one (rx_setup.pricing) follow."""
	if not can_price():
		frappe.throw(_("You can't change prices."), frappe.PermissionError)
	from rx_ui.api.stock import _price_lists

	if price_list not in _price_lists():
		frappe.throw(_("Not one of your tills' price lists: {0}").format(price_list), frappe.PermissionError)
	rate = flt(rate)
	if rate <= 0:
		frappe.throw(_("A price above zero, please."))
	name = frappe.db.get_value(
		"Item Price",
		{"item_code": item_code, "price_list": price_list, "uom": uom, "customer": ("is", "not set"), "supplier": ("is", "not set"), "batch_no": ("is", "not set")},
	)
	doc = frappe.get_doc("Item Price", name) if name else frappe.get_doc({"doctype": "Item Price", "item_code": item_code, "price_list": price_list, "uom": uom})
	doc.price_list_rate = rate
	if doc.meta.has_field("rx_fixed_price"):
		doc.rx_fixed_price = cint(fixed)
	if _price_role() and not frappe.has_permission("Item Price", "write"):
		doc.flags.ignore_permissions = True  # a price role: as rx_setup's Pricing page allows
	doc.save()
	return {"rate": doc.price_list_rate, "name": doc.name}


# ---- shelf ----------------------------------------------------------------------------------------
@frappe.whitelist()
def shelf_context(item_code: str, warehouse: str) -> dict:
	if not can_shelf():
		frappe.throw(_("Shelf locations aren't on, or you can't change items."), frappe.PermissionError)
	if warehouse not in {w["name"] for w in scope.my_warehouses()}:
		frappe.throw(_("Not one of your warehouses."), frappe.PermissionError)
	locs = frappe.get_all("Rx Shelf Location", {"warehouse": warehouse}, ["name", "code", "zone"], order_by="walk_order asc, code asc", limit=2000)
	cur = frappe.db.get_value("Rx Item Location", {"parenttype": "Item", "parent": item_code, "warehouse": warehouse, "main": 1}, "location")
	return {"locations": [{"value": l.name, "label": l.code, "description": l.zone or ""} for l in locs], "current": cur}


@frappe.whitelist(methods=["POST"])
def set_shelf(item_code: str, warehouse: str, location: str) -> dict:
	if not can_shelf():
		frappe.throw(_("Shelf locations aren't on, or you can't change items."), frappe.PermissionError)
	if frappe.db.get_value("Rx Shelf Location", location, "warehouse") != warehouse or warehouse not in {w["name"] for w in scope.my_warehouses()}:
		frappe.throw(_("That location isn't in one of your warehouses."), frappe.PermissionError)
	from rx_setup.ui_api.shelf_locations import assign

	assign([item_code], location, main=1)
	return {"shelf": frappe.db.get_value("Rx Shelf Location", location, "code")}
