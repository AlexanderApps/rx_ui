"""Shelves and areas (/rx/shelves), on rx_setup's shelf locations and logistic areas, for one
of the person's warehouses at a time (their branches' warehouses, stores included).

Shelves     Rx Shelf Location: code, zone, area, walk order (count sheets follow it), on / off,
            how many items sit there; search; add or change one; Make a block of shelves
            (aisles × shelves × positions, rx_setup.shelf_locations.generate: A-03-2, walk
            order following aisle, shelf, position; existing codes kept), previewed first
Not on a shelf  items with stock in the warehouse but no shelf there; tick some, put them
            on a shelf (rx_setup.shelf_locations.assign: their main spot)
Areas       Rx Logistic Area: type, slots (used / total, from the stock in each), what it
            accepts, picked from or not, fill order; add or change one; turn areas on for
            a warehouse (rx_setup.logistic_areas.enable), previewed first
"""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import cint, flt

LOCATION = "Rx Shelf Location"
CHILD = "Rx Item Location"
AREA = "Rx Logistic Area"
AREA_ROLES = ("System Manager", "Stock Manager", "Rx Setup Manager")
LOC_FIELDS = ("code", "zone", "area", "walk_order", "active", "aisle", "shelf", "position", "description")
AREA_FIELDS = ("area_type", "slots", "accepts", "pickable", "area_order", "disabled", "description")
TYPES = ("General", "Cold room", "Controlled", "Bulk", "Quarantine", "Receiving", "Dispatch")
ACCEPTS = ("Any", "Cold chain only", "Controlled only", "Room temp only")
PAGE = 100


def _on() -> bool:
	return "rx_setup" in frappe.get_installed_apps() and bool(frappe.db.exists("DocType", LOCATION))


def can_use(user: str | None = None) -> bool:
	return _on() and bool(frappe.has_permission(LOCATION, "create", user=user))


def can_areas(user: str | None = None) -> bool:
	user = user or frappe.session.user
	return _on() and (user == "Administrator" or bool(set(frappe.get_roles(user)) & set(AREA_ROLES)))


def _need() -> None:
	if not can_use():
		frappe.throw(_("Shelves are for stock managers and the owner."), frappe.PermissionError)


def warehouses() -> list[dict]:
	"""The person's stock warehouses (their branches'), stores too; no groups or transit."""
	f = {"is_group": 0, "disabled": 0, "warehouse_type": ("!=", "Transit")}
	from rx_setup.ui_api.scope import warehouses as scoped

	s = scoped()
	if s is not None:
		f["name"] = ("in", s or ["-"])
	meta = frappe.get_meta("Warehouse")
	fields = ["name", "warehouse_name"] + (["rx_use_areas"] if meta.has_field("rx_use_areas") else [])
	rows = frappe.get_list("Warehouse", filters=f, fields=fields, order_by="lft", limit_page_length=0)
	return [{"value": r.name, "label": r.warehouse_name, "areas": cint(r.get("rx_use_areas"))} for r in rows]


def _check_warehouse(warehouse: str) -> None:
	if warehouse not in {w["value"] for w in warehouses()}:
		frappe.throw(_("That warehouse isn't one of yours."), frappe.PermissionError)


def _unplaced_query(warehouse: str) -> str:
	return f"""from `tabBin` b join `tabItem` i on i.name = b.item_code
		where b.warehouse = %(wh)s and b.actual_qty > 0 and i.disabled = 0
		and not exists (select 1 from `tab{CHILD}` l where l.parent = b.item_code and l.parenttype = 'Item' and l.warehouse = %(wh)s)"""


@frappe.whitelist()
def overview(warehouse: str | None = None) -> dict:
	"""The warehouses, the chosen one's zones, areas, counts."""
	_need()
	from rx_setup.ui_api.shelf_locations import enabled

	whs = warehouses()
	if not whs:
		return {"warehouses": [], "warehouse": None, "enabled": enabled()}
	if warehouse not in {w["value"] for w in whs}:
		from rx_ui import scope

		home = scope.branch_warehouse(scope.my_branch())
		warehouse = home if home in {w["value"] for w in whs} else whs[0]["value"]
	uses = next(w["areas"] for w in whs if w["value"] == warehouse)
	zones = [z for (z,) in frappe.db.sql(f"select distinct zone from `tab{LOCATION}` where warehouse = %s and ifnull(zone, '') != '' order by zone", warehouse)]
	return {
		"enabled": enabled(),
		"warehouses": whs,
		"warehouse": warehouse,
		"uses_areas": bool(uses),
		"zones": zones,
		"areas": [{"value": a.name, "label": a.area_name} for a in frappe.get_all(AREA, {"warehouse": warehouse, "disabled": 0}, ["name", "area_name"], order_by="area_order asc, area_name asc")],
		"shelves": frappe.db.count(LOCATION, {"warehouse": warehouse}),
		"unplaced": cint(frappe.db.sql(f"select count(*) {_unplaced_query(warehouse)}", {"wh": warehouse})[0][0]),
		"can_areas": can_areas(),
		"types": TYPES,
		"accepts": ACCEPTS,
	}


@frappe.whitelist()
def locations(warehouse: str, txt: str | None = None, zone: str | None = None, area: str | None = None, start: int = 0) -> dict:
	"""A warehouse's shelves in walk order, with how many items sit at each."""
	_need()
	_check_warehouse(warehouse)
	f = {"warehouse": warehouse}
	if zone:
		f["zone"] = zone
	if area:
		f["area"] = area
	or_filters = None
	if txt and txt.strip():
		t = f"%{txt.strip()}%"
		or_filters = [["code", "like", t], ["zone", "like", t], ["description", "like", t]]
	rows = frappe.get_all(LOCATION, filters=f, or_filters=or_filters, fields=["name", *LOC_FIELDS], order_by="walk_order asc, code asc", start=cint(start), limit=PAGE + 1)
	more = len(rows) > PAGE
	rows = rows[:PAGE]
	names = [r.name for r in rows]
	counts = dict(frappe.db.sql(f"select location, count(*) from `tab{CHILD}` where parenttype = 'Item' and location in %s group by location", (tuple(names),))) if names else {}
	areas = dict(frappe.get_all(AREA, {"warehouse": warehouse}, ["name", "area_name"], as_list=True))
	for r in rows:
		r.active, r.walk_order = cint(r.active), cint(r.walk_order)
		r.item_count = cint(counts.get(r.name))
		r.area_name = areas.get(r.area) if r.area else None
	return {"rows": rows, "more": more}


@frappe.whitelist()
def shelf_choices(warehouse: str) -> list[dict]:
	"""Every active shelf of a warehouse, to pick one."""
	_need()
	_check_warehouse(warehouse)
	rows = frappe.get_all(LOCATION, {"warehouse": warehouse, "active": 1}, ["name", "code", "zone"], order_by="walk_order asc, code asc", limit=2000)
	return [{"value": r.name, "label": r.code, "description": r.zone} for r in rows]


@frappe.whitelist()
def location_items(location: str) -> list[dict]:
	"""The items at one shelf (main spot or overflow)."""
	_need()
	wh = frappe.db.get_value(LOCATION, location, "warehouse")
	_check_warehouse(wh)
	return frappe.db.sql(
		f"""select l.parent item_code, i.item_name, l.main, ifnull(b.actual_qty, 0) qty, i.stock_uom
		from `tab{CHILD}` l join `tabItem` i on i.name = l.parent
		left join `tabBin` b on b.item_code = l.parent and b.warehouse = l.warehouse
		where l.parenttype = 'Item' and l.location = %s order by l.main desc, i.item_name limit 200""",
		location,
		as_dict=True,
	)


@frappe.whitelist(methods=["POST"])
def save_location(values, name: str | None = None) -> dict:
	"""Add or change a shelf (Rx Setup checks the code is new in the warehouse)."""
	_need()
	v = json.loads(values) if isinstance(values, str) else (values or {})
	if name:
		doc = frappe.get_doc(LOCATION, name)
		_check_warehouse(doc.warehouse)
	else:
		_check_warehouse(v.get("warehouse"))
		doc = frappe.new_doc(LOCATION)
		doc.warehouse = v["warehouse"]
		doc.active = 1
		if not v.get("walk_order"):
			doc.walk_order = cint(frappe.db.sql(f"select max(walk_order) from `tab{LOCATION}` where warehouse = %s", doc.warehouse)[0][0]) + 1
	for f in LOC_FIELDS:
		if f not in v:
			continue
		if f in ("walk_order", "active"):
			doc.set(f, cint(v[f]))
		else:
			doc.set(f, (str(v[f]).strip() if v[f] is not None else "") or None)
	if not doc.code:
		frappe.throw(_("Give the shelf a code, e.g. A-03-2 or Fridge 1."))
	doc.save()
	return {"name": doc.name, "code": doc.code}


def _codes(aisles: str, shelves: int, positions: int, pad: int) -> list[str]:
	from rx_setup.ui_api.shelf_locations import letters as _letters

	out = []
	for a in _letters(aisles):
		for s in range(1, shelves + 1):
			for p in range(1, positions + 1) if positions else [None]:
				out.append(f"{a}-{str(s).zfill(pad)}" + (f"-{p}" if p else ""))
	return out


@frappe.whitelist(methods=["POST"])
def make_block(warehouse: str, aisles: str, shelves: int = 1, positions: int = 0, zone: str | None = None, area: str | None = None, pad: int = 2, preview: int = 1) -> dict:
	"""A block of shelving: with preview, the codes it would make (and those already there);
	otherwise rx_setup makes them, then the area is set on the new ones."""
	_need()
	_check_warehouse(warehouse)
	shelves, positions, pad = cint(shelves) or 1, cint(positions), cint(pad) or 2
	codes = _codes(aisles, shelves, positions, pad)
	if not codes:
		frappe.throw(_("Give the aisles, e.g. A-F or A,B,D or 1-4."))
	if len(codes) > 2000:
		frappe.throw(_("That's {0} shelves: at most 2,000 at a time.").format(len(codes)))
	if area and frappe.db.get_value(AREA, area, "warehouse") != warehouse:
		frappe.throw(_("{0} is an area of another warehouse.").format(area))
	have = set(frappe.get_all(LOCATION, {"warehouse": warehouse, "code": ("in", codes)}, pluck="code"))
	new = [c for c in codes if c not in have]
	if cint(preview):
		return {"new": len(new), "kept": len(have), "sample": new[:4] + (["…", new[-1]] if len(new) > 5 else new[4:5])}
	from rx_setup.ui_api.shelf_locations import generate

	r = generate(warehouse, aisles, shelves, positions, (zone or "").strip() or None, pad)
	if area and new:
		frappe.db.sql(f"update `tab{LOCATION}` set area = %s where warehouse = %s and code in %s", (area, warehouse, tuple(new)))
	return r


@frappe.whitelist()
def unplaced(warehouse: str, txt: str | None = None, start: int = 0) -> dict:
	"""Items with stock in the warehouse but no shelf there, most stock first."""
	_need()
	_check_warehouse(warehouse)
	cond = ""
	args = {"wh": warehouse, "start": cint(start), "n": PAGE + 1}
	if txt and txt.strip():
		cond = "and (i.name like %(t)s or i.item_name like %(t)s)"
		args["t"] = f"%{txt.strip()}%"
	rows = frappe.db.sql(
		f"select i.name item_code, i.item_name, b.actual_qty qty, i.stock_uom {_unplaced_query(warehouse)} {cond} order by b.actual_qty desc limit %(start)s, %(n)s",
		args,
		as_dict=True,
	)
	return {"rows": rows[:PAGE], "more": len(rows) > PAGE}


@frappe.whitelist(methods=["POST"])
def place(items, location: str) -> dict:
	"""Put items on a shelf: their main spot in its warehouse (rx_setup.shelf_locations.assign)."""
	_need()
	items = json.loads(items) if isinstance(items, str) else (items or [])
	_check_warehouse(frappe.db.get_value(LOCATION, location, "warehouse"))
	if not items:
		frappe.throw(_("Tick the items to put on the shelf."))
	if len(items) > 200:
		frappe.throw(_("At most 200 items at a time."))
	from rx_setup.ui_api.shelf_locations import assign

	return assign(items, location, 1)


# ---- areas ------------------------------------------------------------------------------------------
def _need_areas() -> None:
	_need()
	if not can_areas():
		frappe.throw(_("Areas are set up by stock managers and the owner."), frappe.PermissionError)


@frappe.whitelist()
def areas(warehouse: str) -> dict:
	"""A warehouse's areas with slots used and how many items are held in each."""
	_need()
	_check_warehouse(warehouse)
	from rx_setup.ui_api.logistic_areas import area_qty, slots_used

	rows = frappe.get_all(AREA, {"warehouse": warehouse}, ["name", "area_name", *AREA_FIELDS], order_by="disabled asc, area_order asc, area_name asc")
	qty = area_qty(warehouse)
	shelves = dict(frappe.db.sql(f"select area, count(*) from `tab{LOCATION}` where warehouse = %s and ifnull(area, '') != '' group by area", warehouse))
	for r in rows:
		used, unknown = slots_used(r.name, qty)
		r.slots, r.area_order, r.pickable, r.disabled = cint(r.slots), cint(r.area_order), cint(r.pickable), cint(r.disabled)
		r.used = used
		r.unknown = len(unknown)
		r.item_count = len({i for (a, i), q in qty.items() if a == r.name and q > 0})
		r.shelves = cint(shelves.get(r.name))
	return {"rows": rows}


@frappe.whitelist(methods=["POST"])
def turn_on_areas(warehouse: str, rows, preview: int = 1) -> dict:
	"""Turn logistic areas on for a warehouse, or add areas to it (rx_setup.logistic_areas.enable)."""
	_need_areas()
	_check_warehouse(warehouse)
	rows = json.loads(rows) if isinstance(rows, str) else (rows or [])
	spec = [
		{"name": (r.get("area_name") or "").strip(), "type": r.get("area_type") or "General", "slots": cint(r.get("slots")), "accepts": r.get("accepts") or "Any"}
		for r in rows
		if (r.get("area_name") or "").strip()
	]
	if not spec:
		frappe.throw(_("Name at least one area."))
	from rx_setup.ui_api.logistic_areas import enable

	return enable(warehouse, spec, cint(preview))


@frappe.whitelist(methods=["POST"])
def save_area(values, name: str) -> dict:
	"""Change an area (its name stays: stock is recorded against it)."""
	_need_areas()
	doc = frappe.get_doc(AREA, name)
	_check_warehouse(doc.warehouse)
	v = json.loads(values) if isinstance(values, str) else (values or {})
	for f in AREA_FIELDS:
		if f not in v:
			continue
		if f in ("slots", "area_order", "pickable", "disabled"):
			doc.set(f, cint(v[f]))
		elif f == "area_type" and v[f] not in TYPES or f == "accepts" and v[f] not in ACCEPTS:
			frappe.throw(_("{0} isn't one of the choices.").format(v[f]))
		else:
			doc.set(f, (v[f] or "").strip() or None if f == "description" else v[f])
	if doc.slots < 0:
		frappe.throw(_("Slots can't be below zero."))
	doc.save(ignore_permissions=True)
	return {"name": doc.name}
