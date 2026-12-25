"""Transfers between branches (screen /rx/transfers), on rx_setup's transit flow.

Three things to do, each with rx_setup's own functions so its rules hold unchanged:

  send     a request from another branch (a Material Request, Material Transfer) whose
           stock comes from one of my warehouses: pick the batches, send. The Stock Entry
           is ERPNext's (make_stock_entry from the request); rx_setup.transfers.route sends it
           to the receiving branch's transit warehouse. Optionally a rider takes it
           (rx_delivery.create_from).
  push     stock straight to another branch (Stock Entry, Material Transfer), for someone in
           Push Transfers' role templates at both branches (rx_setup checks), through transit
           or not.
  receive  what's on its way to my branch: received, damaged, or still missing
           (rx_setup.transfers.receive); the rest marked lost by a manager (write_off_lost).

  approve  with rx_setup's approval on, a request waits for the sending branch's approver;
  decline  they can say no either way, with a reason (rx_setup.transfer_requests)
  asked    the person's branches' own requests: where each stands, stop / reopen
  recall   the sender takes stock back before any of it is received; the receiver refuses
  refuse   it on arrival and sends it back (rx_setup.transfer_requests, on the Arrive page)

The page calls rx_setup.transfer_requests' own functions for those; this module lists.
Asking another branch for stock is the Request stock form (rx_ui.forms.material_request).
Everything needs rx_setup (branches, transit); without it the screen isn't offered.
"""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, nowdate

MR, SE = "Material Request", "Stock Entry"


def _rx():
	from rx_setup.ui_api import transfers

	return transfers


def can_use(user: str | None = None) -> bool:
	if "rx_setup" not in frappe.get_installed_apps():
		return False
	user = user or frappe.session.user
	return bool(frappe.has_permission(SE, "create", user=user) or frappe.has_permission(SE, "read", user=user))


def _check():
	if not can_use():
		frappe.throw(_("You can't use transfers."), frappe.PermissionError)


def _my_warehouses() -> set[str] | None:
	"""The person's warehouses (None: every warehouse)."""
	from rx_setup.ui_api.scope import warehouses

	w = warehouses()
	return None if w is None else set(w)


def _tr():
	"""Transfer requests (rx_setup.ui_api.transfer_requests), on an rx_setup that has them."""
	try:
		from rx_setup.ui_api import transfer_requests

		return transfer_requests
	except ImportError:
		return None


def _my_branches() -> list[str] | None:
	from rx_setup.ui_api.scope import branches

	return branches()


def _mine(branch: str | None, mine: list[str] | None) -> bool:
	return mine is None or (branch in mine)


def _label(branch: str | None) -> str:
	if not branch:
		return ""
	return frappe.db.get_value("Rx Branch", branch, "branch_name") or branch


# ---- what's waiting ------------------------------------------------------------------------------
def _requests(waiting: bool = False) -> list[dict]:
	"""Submitted transfer requests still to send (or, waiting: still to approve), whose stock
	comes from one of my warehouses."""
	mine = _my_warehouses()
	TR = _tr()
	state_field = TR and frappe.get_meta(MR).has_field(TR.STATE)
	if waiting and not state_field:
		return []
	f = [
		["docstatus", "=", 1],
		["material_request_type", "=", "Material Transfer"],
		["status", "not in", ["Stopped", "Cancelled", "Transferred"]],
		["per_ordered", "<", 100],
	]
	if state_field:
		f.append([TR.STATE, "=", TR.WAITING] if waiting else [TR.STATE, "not in", [TR.WAITING, TR.DECLINED]])
	rows = frappe.get_list(MR, filters=f, fields=["name", "transaction_date", "schedule_date", "set_warehouse", "set_from_warehouse", "per_ordered", "owner"], order_by="schedule_date asc, name asc", limit_page_length=200)
	if not rows:
		return []
	lines = frappe.get_all(
		"Material Request Item",
		{"parent": ("in", [r.name for r in rows]), "parenttype": MR},
		["parent", "from_warehouse", "warehouse", "qty", "ordered_qty"],
	)
	T = _rx()
	out = []
	for r in rows:
		ls = [l for l in lines if l.parent == r.name and flt(l.qty) - flt(l.ordered_qty) > 0.0001]
		src = {l.from_warehouse or r.set_from_warehouse for l in ls} - {None}
		if not ls or not src or (mine is not None and not (src & mine)):
			continue
		to = r.set_warehouse or next((l.warehouse for l in ls if l.warehouse), None)
		fb, tb = T.branch_of(next(iter(src))), T.branch_of(to)
		out.append(
			{
				"name": r.name,
				"from_branch": fb,
				"from_label": _label(fb) or _wh_label(next(iter(src))),
				"to_branch": tb,
				"to_label": _label(tb) or _wh_label(to),
				"needed_by": str(r.schedule_date) if r.schedule_date else None,
				"overdue": bool(r.schedule_date and getdate(r.schedule_date) < getdate(nowdate())),
				"lines": len(ls),
				"asked_by": frappe.utils.get_fullname(r.owner),
				"part_sent": flt(r.per_ordered) > 0,
				# approve (waiting) or decline: the sending branch's approver (rx_setup)
				"can_decide": bool(TR) and T.can(fb, TR.APPROVE),
			}
		)
	return out


def _wh_label(warehouse: str | None) -> str:
	return (frappe.db.get_value("Warehouse", warehouse, "warehouse_name") or warehouse) if warehouse else ""


ASKED_DAYS = 30  # finished requests stay listed this long


def _asked() -> list[dict]:
	"""Transfer requests my branches made: open ones, and those finished in the last month."""
	TR = _tr()
	if not TR or not frappe.get_meta(MR).has_field(TR.STATE):
		return []
	mine = _my_warehouses()
	since = frappe.utils.add_days(nowdate(), -ASKED_DAYS)
	rows = frappe.get_list(
		MR,
		filters=[["docstatus", "=", 1], ["material_request_type", "=", "Material Transfer"]],
		or_filters=[["status", "not in", ["Transferred", "Cancelled", "Stopped"]], ["modified", ">=", since]],
		fields=["name", "schedule_date", "set_warehouse", "set_from_warehouse", "status", "per_ordered", "owner", "modified", TR.STATE, "rx_transfer_reason", "rx_transfer_by"],
		order_by="modified desc",
		limit_page_length=100,
	)
	if not rows:
		return []
	lines = frappe.get_all(
		"Material Request Item", {"parent": ("in", [r.name for r in rows]), "parenttype": MR}, ["parent", "from_warehouse", "warehouse"]
	)
	T = _rx()
	out = []
	for r in rows:
		ls = [l for l in lines if l.parent == r.name]
		to = r.set_warehouse or next((l.warehouse for l in ls if l.warehouse), None)
		src = r.set_from_warehouse or next((l.from_warehouse for l in ls if l.from_warehouse), None)
		fb, tb = T.branch_of(src), T.branch_of(to)
		# my branches' requests, and any I raised myself
		if mine is not None and to not in mine and r.owner != frappe.session.user:
			continue
		# between two places: the source may be a store that belongs to no branch (Main Stores)
		if not src or (fb and fb == tb):
			continue
		st = TR.state(r)
		out.append(
			{
				"name": r.name,
				"from_branch": fb,
				"from_label": _label(fb) or _wh_label(src),
				"to_label": _label(tb) or _wh_label(to),
				"needed_by": str(r.schedule_date) if r.schedule_date else None,
				"lines": len(ls),
				"asked_by": frappe.utils.get_fullname(r.owner),
				"state": st,
				"part_sent": 0 < flt(r.per_ordered) < 100,
				"reason": r.rx_transfer_reason if st == TR.DECLINED else None,
				"decided_by": frappe.utils.get_fullname(r.rx_transfer_by) if r.rx_transfer_by else None,
				"can_stop": st in (TR.WAITING, "To Send") and T.can(tb),
				"can_reopen": st == "Stopped" and T.can(tb),
			}
		)
	order = {TR.DECLINED: 0, TR.WAITING: 1, "To Send": 2, "Stopped": 3, "Done": 4}
	return sorted(out, key=lambda x: order.get(x["state"], 5))


def _source_of(stock_entry: str) -> str | None:
	return frappe.db.get_value("Stock Entry Detail", {"parent": stock_entry, "parenttype": SE}, "s_warehouse", order_by="idx asc")


def _transit() -> tuple[list[dict], list[dict]]:
	"""Transfers on their way: (arriving at my branches, sent from my branches), one per Stock Entry."""
	from rx_setup.ui_api.goods_in_transit import data

	mine = _my_branches()
	T = _rx()
	by: dict[str, dict] = {}
	for r in data(frappe._dict()):
		e = by.setdefault(
			r.stock_entry,
			{
				"name": r.stock_entry,
				"sent_on": str(r.posting_date),
				"days": r.days,
				"overdue": bool(r.flag),
				"from_branch": r.from_branch,
				# a store that belongs to no branch (Main Stores): by its warehouse
				"from_label": _label(r.from_branch) or _wh_label(_source_of(r.stock_entry)),
				"to_branch": r.to_branch,
				"to_label": _label(r.to_branch),
				"delivery": r.delivery or None,
				"lines": 0,
			},
		)
		e["lines"] += 1
	arriving, sent = [], []
	for e in by.values():
		if _mine(e["to_branch"], mine):
			e["can_receive"] = T.can(e["to_branch"], T.RECEIVE)
			arriving.append(e)
		elif _mine(e["from_branch"], mine):
			sent.append(e)
	return arriving, sent


def _with_states(rows: list[dict]) -> list[dict]:
	st = _rx().statuses([r["name"] for r in rows])
	for r in rows:
		r.update(st.get(r["name"]) or {})
	return rows


SENT_DAYS = 30  # finished transfers stay listed under Sent this long


def _sent(on_the_way: list[dict]) -> list[dict]:
	"""Stock sent from my warehouses: what's still on its way, then the rest of the last 30 days
	(received, refused, recalled, moved straight in), the newest first. Write-offs into an
	Expired-Damaged warehouse aren't transfers and stay out."""
	T = _rx()
	mine = _my_warehouses()
	if mine is not None and not mine:
		return []
	open_by = {e["name"]: e for e in on_the_way}
	entries = frappe.get_all(
		SE,
		filters=[["purpose", "=", "Material Transfer"], ["docstatus", "in", [1, 2]], ["outgoing_stock_entry", "is", "not set"]],
		or_filters=[["posting_date", ">=", frappe.utils.add_days(nowdate(), -SENT_DAYS)], ["name", "in", list(open_by) or [""]]],
		fields=["name", "docstatus", "add_to_transit", "posting_date", "owner"],
		order_by="posting_date desc, creation desc",
		limit=300,
	)
	entries = [e for e in entries if e.docstatus == 1 or e.add_to_transit]  # a cancelled straight move never happened
	rows: dict[str, list] = {}
	if entries:
		for d in frappe.get_all(
			"Stock Entry Detail",
			{"parent": ("in", [e.name for e in entries]), "parenttype": SE},
			["parent", "s_warehouse", "t_warehouse", "rx_final_warehouse"],
			order_by="idx asc",
		):
			rows.setdefault(d.parent, []).append(d)
	today = getdate(nowdate())
	out = []
	for e in entries:
		lines = rows.get(e.name) or []
		src = next((r.s_warehouse for r in lines if r.s_warehouse), None)
		final = next((r.rx_final_warehouse or r.t_warehouse for r in lines if r.rx_final_warehouse or r.t_warehouse), None)
		if not src or not final or (mine is not None and src not in mine) or T.is_transit(src):
			continue
		if T.not_for_sale(final) or (T.is_transit(final) and not e.add_to_transit):
			continue  # a write-off, or stuck in a transit warehouse without being sent
		fb, tb = T.branch_of(src), T.branch_of(final)
		row = open_by.get(e.name) or {
			"name": e.name,
			"sent_on": str(e.posting_date),
			"days": (today - getdate(e.posting_date)).days,
			"overdue": False,
			"from_branch": fb,
			"from_label": _label(fb) or _wh_label(src),
			"to_branch": tb,
			"delivery": None,
			"lines": len(lines),
		}
		# where it went: the branch, or the warehouse when it moved straight in
		row["to_label"] = _label(tb) if e.add_to_transit and tb != fb else _wh_label(final)
		row["transit"] = bool(e.add_to_transit)
		out.append(row)
	return _with_states(out)


def counts() -> dict:
	"""For the boot (the sidebar's badge): requests to send and transfers I can receive."""
	if not can_use():
		return {}
	try:
		arriving, _sent = _transit()
		return {
			"to_send": len(_requests()),
			"to_approve": len([r for r in _requests(waiting=True) if r["can_decide"]]),
			"arriving": len([a for a in arriving if a.get("can_receive")]),
		}
	except Exception:  # noqa: BLE001 -- a count never stops the app loading
		frappe.log_error(title="RxPharm Plus: transfer counts")
		return {}


@frappe.whitelist()
def overview() -> dict:
	_check()
	T = _rx()
	arriving, sent = _transit()
	mine = _my_branches()
	branches = frappe.get_all("Rx Branch", pluck="name", order_by="name")
	push_from = [b for b in branches if T.can(b, T.PUSH)]
	TR = _tr()
	return {
		"to_send": _requests(),
		"to_approve": _requests(waiting=True),
		"asked": _asked(),
		"approval": bool(TR and TR.approval_on()),
		"can_decide_any": bool(TR) and any(T.can(b, TR.APPROVE) for b in (mine or branches)),
		"arriving": _with_states(arriving),
		"sent": _sent(sent),
		"drafts": _drafts(),
		"can_push": bool(push_from) and bool(frappe.has_permission(SE, "create")),
		"has_transit": bool(T.transit_kind()),
		"my_branches": mine,
	}


# ---- sending for a request ----------------------------------------------------------------------
def batches(item_code: str, warehouse: str) -> list[dict]:
	"""Batches of the item with stock in the warehouse, earliest expiry first (expired left out)."""
	from erpnext.stock.doctype.batch.batch import get_batch_qty

	qty = {r["batch_no"]: flt(r["qty"]) for r in get_batch_qty(item_code=item_code, warehouse=warehouse) or [] if flt(r.get("qty")) > 0}
	if not qty:
		return []
	today = getdate(nowdate())
	rows = frappe.get_all("Batch", {"name": ("in", list(qty)), "disabled": 0}, ["name", "expiry_date"])
	out = [
		{"batch_no": b.name, "qty": qty[b.name], "expiry_date": str(b.expiry_date) if b.expiry_date else None}
		for b in rows
		if not (b.expiry_date and getdate(b.expiry_date) < today)
	]
	out.sort(key=lambda b: (not b["expiry_date"], b["expiry_date"] or "", b["batch_no"]))
	return out


# ---- logistic areas (rx_setup.logistic_areas) -----------------------------------------------------------
def _la():
	"""Logistic areas (rx_setup.ui_api.logistic_areas) when the Logistic Area dimension exists."""
	try:
		from rx_setup.ui_api import logistic_areas
	except ImportError:
		return None
	return logistic_areas if logistic_areas.fields() else None


def _holdings(item_code: str, warehouse: str, has_batch: bool) -> list[dict] | None:
	"""Where the item's stock is in the warehouse, by area: [{area, label, type, batch_no, qty}]
	(stock units), pickable areas in walking order; None: the warehouse has no areas."""
	LA = _la()
	if not LA or not LA.uses_areas(warehouse):
		return None
	order = {a.name: a for a in LA.areas(warehouse) if a.pickable and a.area_type not in LA.HOLDING}
	if has_batch:
		rows = [r for r in LA.batch_area_qty(warehouse, item_code) if r.area in order]
	else:
		rows = [frappe._dict(area=a, batch_no=None, qty=q) for (a, i), q in LA.area_qty(warehouse, item_code).items() if a in order and q > 0]
	rows.sort(key=lambda r: (order[r.area].area_order or 0, order[r.area].area_name))
	return [{"area": r.area, "label": order[r.area].area_name, "type": order[r.area].area_type, "batch_no": r.batch_no, "qty": flt(r.qty)} for r in rows]


def _check_area(area: str | None, warehouse: str, label: str) -> str | None:
	if not area:
		return None
	LA = _la()
	a = LA and frappe.db.get_value(LA.AREA, area, ["warehouse", "pickable", "area_type", "area_name"], as_dict=True)
	if not a or a.warehouse != warehouse:
		frappe.throw(_("{0}: that area isn't in {1}.").format(label, warehouse))
	if not a.pickable or a.area_type in LA.HOLDING:
		frappe.throw(_("{0}: stock in {1} is on hold; move it to another area first.").format(label, a.area_name))
	return area


def _stock(item_code: str, warehouse: str) -> float:
	return flt(frappe.db.get_value("Bin", {"item_code": item_code, "warehouse": warehouse}, "actual_qty"))


@frappe.whitelist()
def request(name: str) -> dict:
	"""A request to send: its lines, what's left, and the batches at hand."""
	_check()
	mr = frappe.get_doc(MR, name)
	mr.check_permission("read")
	if mr.docstatus != 1 or mr.material_request_type != "Material Transfer":
		frappe.throw(_("{0} isn't a submitted transfer request.").format(name))
	T = _rx()
	TR = _tr()
	flags = {
		r.name: r
		for r in frappe.get_all("Item", {"name": ("in", [i.item_code for i in mr.items])}, ["name", "has_batch_no", "stock_uom"])
	}
	lines = []
	for i in mr.items:
		left = flt(i.qty) - flt(i.ordered_qty)
		if left <= 0.0001:
			continue
		src = i.from_warehouse or mr.set_from_warehouse
		f = flags.get(i.item_code) or frappe._dict()
		lines.append(
			{
				"mr_item": i.name,
				"item_code": i.item_code,
				"item_name": i.item_name,
				"uom": i.uom,
				"stock_uom": i.stock_uom,
				"conversion_factor": flt(i.conversion_factor) or 1,
				"asked": flt(i.qty),
				"left": left,
				"from_warehouse": src,
				"to_warehouse": i.warehouse,
				"in_stock": _stock(i.item_code, src) / (flt(i.conversion_factor) or 1),
				"has_batch_no": cint(f.get("has_batch_no")),
				"batches": batches(i.item_code, src) if f.get("has_batch_no") else [],
				# where it is in the warehouse, by area (None: no areas there)
				"areas": _holdings(i.item_code, src, bool(f.get("has_batch_no"))),
			}
		)
	src = mr.set_from_warehouse or (lines[0]["from_warehouse"] if lines else None)
	to = mr.set_warehouse or (lines[0]["to_warehouse"] if lines else None)
	fb, tb = T.branch_of(src), T.branch_of(to)
	return {
		"name": mr.name,
		"from_branch": fb,
		"from_label": _label(fb) or _wh_label(src),  # a store that belongs to no branch: by name
		"to_branch": tb,
		"to_label": _label(tb) or _wh_label(to),
		"can_pick": bool(frappe.has_permission("Pick List", "create")),
		"pick_list": frappe.db.get_value("Pick List", {"material_request": mr.name, "docstatus": 0}, "name"),
		"needed_by": str(mr.schedule_date) if mr.schedule_date else None,
		"asked_by": frappe.utils.get_fullname(mr.owner),
		"lines": lines,
		"asked_lines": len(mr.items),
		# rx_setup.transfer_requests: waiting for approval can't be sent; the approver decides
		"state": TR.state(mr) if TR else "To Send",
		"can_decide": bool(TR) and TR.is_between_branches(mr) and T.can(fb, TR.APPROVE),
		"can_send": T.can(fb) and bool(frappe.has_permission(SE, "create")) and (not TR or TR.state(mr) == "To Send"),
		"through_transit": bool(T.transit_of(tb)) and fb != tb,
		"rider": _rider_ok(),
	}


def _rider_ok() -> bool:
	return "rx_delivery" in frappe.get_installed_apps() and bool(frappe.has_permission("Rx Delivery", "create"))


def _rider(se_name: str) -> str | None:
	from rx_delivery.ui_api import create_from

	return create_from("Stock Entry", se_name)


def _lines(lines) -> list[frappe._dict]:
	lines = json.loads(lines) if isinstance(lines, str) else (lines or [])
	out = [frappe._dict(l) for l in lines if flt((l or {}).get("qty")) > 0]
	if not out:
		frappe.throw(_("Nothing to send: enter a quantity on at least one line."))
	return out


def _set_batch(row, batch_no: str | None, has_batch: bool, label: str):
	if has_batch:
		if not batch_no:
			frappe.throw(_("{0}: choose the batch.").format(label))
		row.batch_no = batch_no
		row.use_serial_batch_fields = 1


@frappe.whitelist(methods=["POST"])
def send(name: str, lines, rider: int = 0) -> dict:
	"""Send for a request: lines = [{mr_item, qty, batch_no, area}] (a request line can come
	twice, in two batches or areas). area: where in the warehouse it's taken from; empty:
	rx_setup picks the area(s) holding it. Submitted at once: the stock leaves now."""
	_check()
	from erpnext.stock.doctype.material_request.material_request import make_stock_entry

	lines = _lines(lines)
	mr = frappe.get_doc(MR, name)
	mr.check_permission("read")
	se = make_stock_entry(name)
	mapped = {r.material_request_item: r.as_dict() for r in se.items}
	left = {i.name: flt(i.qty) - flt(i.ordered_qty) for i in mr.items}
	has_batch = {r.name: cint(r.has_batch_no) for r in frappe.get_all("Item", {"name": ("in", [i.item_code for i in mr.items])}, ["name", "has_batch_no"])}
	asked: dict[str, float] = {}
	rows = []
	for l in lines:
		src = mapped.get(l.mr_item)
		if not src:
			frappe.throw(_("A line isn't on {0}, or is already sent.").format(name))
		asked[l.mr_item] = asked.get(l.mr_item, 0) + flt(l.qty)
		if asked[l.mr_item] > left.get(l.mr_item, 0) + 0.0001:
			frappe.throw(_("{0}: only {1} left to send.").format(src.get("item_name"), frappe.format(left[l.mr_item])))
		row = {k: v for k, v in src.items() if k not in ("name", "idx", "parent", "creation", "modified", "serial_and_batch_bundle")}
		cf = flt(row.get("conversion_factor")) or 1
		row.update(qty=flt(l.qty), transfer_qty=flt(l.qty) * cf)
		row = frappe._dict(row)
		_set_batch(row, l.get("batch_no"), has_batch.get(row.item_code), row.get("item_name") or row.item_code)
		if area := _check_area(l.get("area"), row.s_warehouse, row.get("item_name") or row.item_code):
			row[_la().fields()[0]] = area
		rows.append(row)
	se.set("items", rows)
	se.insert()
	se.submit()
	out = {"name": se.name, "through_transit": bool(se.add_to_transit), "delivery": None}
	if cint(rider) and se.add_to_transit and _rider_ok():
		out["delivery"] = _rider(se.name)
	return out


@frappe.whitelist(methods=["POST"])
def pick_list(name: str, lines) -> str:
	"""A Pick List for the request with the lines as chosen here (batch, area, quantity), for
	printing (Rx Pick List). The request's draft one is replaced, else a new one is made;
	it stays a draft: sending is still done here."""
	_check()
	lines = _lines(lines)
	mr = frappe.get_doc(MR, name)
	mr.check_permission("read")
	items = {i.name: i for i in mr.items}
	has_batch = {r.name: cint(r.has_batch_no) for r in frappe.get_all("Item", {"name": ("in", [i.item_code for i in mr.items])}, ["name", "has_batch_no"])}
	existing = frappe.db.get_value("Pick List", {"material_request": name, "docstatus": 0}, "name")
	pl = frappe.get_doc("Pick List", existing) if existing else frappe.new_doc("Pick List")
	if not existing:
		pl.update({"company": mr.company, "purpose": "Material Transfer", "material_request": name, "pick_manually": 1})
	pl.pick_manually = 1
	pl.set("locations", [])
	for l in lines:
		i = items.get(l.mr_item)
		if not i:
			frappe.throw(_("A line isn't on {0}.").format(name))
		src = i.from_warehouse or mr.set_from_warehouse
		if has_batch.get(i.item_code) and not l.get("batch_no"):
			frappe.throw(_("{0}: choose the batch.").format(i.item_name))
		cf = flt(i.conversion_factor) or 1
		pl.append(
			"locations",
			{
				"item_code": i.item_code,
				"item_name": i.item_name,
				"warehouse": src,
				"qty": flt(l.qty),
				"uom": i.uom,
				"stock_uom": i.stock_uom,
				"conversion_factor": cf,
				"stock_qty": flt(l.qty) * cf,
				"batch_no": l.get("batch_no") if has_batch.get(i.item_code) else None,
				"use_serial_batch_fields": 1,
				"material_request": name,
				"material_request_item": i.name,
				"rx_area": _check_area(l.get("area"), src, i.item_name),
			},
		)
	pl.save()
	return pl.name


# ---- pushing stock ------------------------------------------------------------------------------------
@frappe.whitelist()
def push_context() -> dict:
	"""Where the person may push stock from, and where it can go: another branch, into any of
	its warehouses for sale (its shelf first: Retail, then Stores), or another of the same
	branch's warehouses for sale (the store to the shop: within)."""
	_check()
	T = _rx()
	branches = frappe.get_all("Rx Branch", ["name", "branch_name"], order_by="branch_name")
	from_ = [b for b in branches if T.can(b.name, T.PUSH)]
	whs = []
	mine = _my_warehouses()
	for b in from_:
		for r in T.branch_rows(b.name):
			w = r.warehouse
			if w and not T.is_transit(w) and not T.not_for_sale(w) and (mine is None or w in mine):
				whs.append({"name": w, "label": frappe.db.get_value("Warehouse", w, "warehouse_name") or w, "branch": b.name})
	within = {b.name: _for_sale(T, b.name) for b in from_}  # where stock can move to inside a branch
	return {
		"warehouses": whs,
		"within": within,
		"to": [
			{"value": b.name, "label": b.branch_name or b.name, "shelf": T.shelf_of(b.name), "transit": bool(T.transit_of(b.name)), "warehouses": _for_sale(T, b.name)}
			for b in branches
		],
		"rider": _rider_ok(),
	}


@frappe.whitelist()
def push_items(warehouse: str, txt: str = "") -> list[dict]:
	"""Items with stock in the warehouse, by code, name or barcode."""
	_check()
	txt = (txt or "").strip()
	if not txt:
		return []
	codes = frappe.get_all("Item Barcode", {"barcode": txt}, pluck="parent", limit=5)
	f = {"disabled": 0, "is_stock_item": 1, "has_variants": 0}
	if codes:
		items = frappe.get_list("Item", filters={**f, "name": ("in", codes)}, fields=["name", "item_name", "stock_uom", "has_batch_no"], limit_page_length=5)
	else:
		items = frappe.get_list(
			"Item", filters=f, or_filters=[["name", "like", f"%{txt}%"], ["item_name", "like", f"%{txt}%"]],
			fields=["name", "item_name", "stock_uom", "has_batch_no"], order_by="item_name asc", limit_page_length=20,
		)
	from rx_ui.forms.base import units_of

	units = units_of([i.name for i in items])
	out = []
	for i in items:
		st = _stock(i.name, warehouse)
		if st <= 0:
			continue
		out.append(
			{
				"item_code": i.name,
				"item_name": i.item_name,
				"uom": i.stock_uom,
				"stock_uom": i.stock_uom,
				"conversion_factor": 1,
				"uoms": units.get(i.name) or [{"uom": i.stock_uom, "factor": 1.0}],
				"in_stock": st,
				"has_batch_no": cint(i.has_batch_no),
				"batches": batches(i.name, warehouse) if i.has_batch_no else [],
			}
		)
	return out


@frappe.whitelist(methods=["POST"])
def push(
	from_warehouse: str,
	to_branch: str | None = None,
	lines=None,
	through_transit: int = 1,
	rider: int = 0,
	to_warehouse: str | None = None,
	name: str | None = None,
	draft: int = 0,
) -> dict:
	"""Send stock straight to another branch: lines = [{item_code, qty, uom, batch_no}] (uom:
	one of the item's units, its stock unit when none). Into the branch's shelf warehouse, or
	the warehouse chosen, through its transit warehouse when asked (rx_setup.route).
	to_warehouse within the branch: its store to its shop, straight, no transit, no rider.
	draft: saved, not sent (nothing moves, nobody's told); name: a draft saved before, sent or
	saved again with these lines."""
	_check()
	T = _rx()
	lines = _lines(lines)
	if to_warehouse and T.branch_of(to_warehouse) == T.branch_of(from_warehouse):
		to = _within(T, from_warehouse, to_warehouse)
		to_branch = T.branch_of(from_warehouse)
		through_transit, rider = 0, 0
	elif to_warehouse:
		# another branch's store (or shop): through its transit, received into that warehouse
		to_branch = T.branch_of(to_warehouse)
		if not to_branch or to_warehouse not in {w["name"] for w in _for_sale(T, to_branch)}:
			frappe.throw(_("{0} isn't a branch's warehouse for sale.").format(to_warehouse))
		to = to_warehouse
	else:
		to = T.shelf_of(to_branch)
		if not to:
			frappe.throw(_("{0} has no warehouse to receive into.").format(to_branch))
		if T.branch_of(from_warehouse) == to_branch:
			frappe.throw(_("That's the same branch: choose which of its warehouses."))
	company = frappe.db.get_value("Warehouse", from_warehouse, "company")
	se = _draft_doc(name) if name else frappe.new_doc(SE)
	se.stock_entry_type = "Material Transfer"
	se.purpose = "Material Transfer"
	se.company = company
	se.from_warehouse = from_warehouse
	se.to_warehouse = to
	se.add_to_transit = 1 if cint(through_transit) and T.transit_of(to_branch) else 0
	se.set("items", [])
	from rx_ui.forms.base import units_of

	flags = {r.name: r for r in frappe.get_all("Item", {"name": ("in", [l.item_code for l in lines])}, ["name", "item_name", "stock_uom", "has_batch_no"])}
	units = units_of([l.item_code for l in lines])
	for l in lines:
		f = flags.get(l.item_code)
		if not f:
			frappe.throw(_("Unknown item {0}.").format(l.item_code))
		unit = next((u for u in units.get(l.item_code) or [] if u["uom"] == (l.get("uom") or f.stock_uom)), None)
		if not unit:
			frappe.throw(_("{0} isn't one of {1}'s units.").format(l.get("uom"), f.item_name or l.item_code))
		row = frappe._dict(
			item_code=l.item_code, qty=flt(l.qty), uom=unit["uom"], stock_uom=f.stock_uom, conversion_factor=unit["factor"],
			transfer_qty=flt(l.qty) * unit["factor"], s_warehouse=from_warehouse, t_warehouse=to,
		)
		_set_batch(row, l.get("batch_no"), cint(f.has_batch_no), f.item_name or l.item_code)
		se.append("items", row)
	se.set_missing_values()
	se.save() if name else se.insert()
	if cint(draft):
		return {"name": se.name, "draft": True}
	se.submit()
	out = {"name": se.name, "through_transit": bool(se.add_to_transit), "delivery": None}
	if cint(rider) and se.add_to_transit and _rider_ok():
		out["delivery"] = _rider(se.name)
	return out


# ---- drafts of stock sent without a request --------------------------------------------------------------
def _draft_doc(name: str):
	"""A draft transfer of stock sent without a request, that the person may change."""
	doc = frappe.get_doc(SE, name)
	if doc.docstatus != 0 or doc.purpose != "Material Transfer" or any(r.get("material_request") for r in doc.items):
		frappe.throw(_("{0} isn't a draft transfer.").format(name))
	doc.check_permission("write")
	src = doc.get("from_warehouse") or next((r.s_warehouse for r in doc.items if r.s_warehouse), None)
	mine = _my_warehouses()
	if mine is not None and src and src not in mine:
		frappe.throw(_("{0} leaves from {1}, not one of your warehouses.").format(name, src), frappe.PermissionError)
	return doc


def _drafts() -> list[dict]:
	"""Drafts of stock sent without a request, leaving from my warehouses: the newest first."""
	mine = _my_warehouses()
	f = {"docstatus": 0, "purpose": "Material Transfer", "outgoing_stock_entry": ("is", "not set")}
	if mine is not None:
		if not mine:
			return []
		f["from_warehouse"] = ("in", list(mine))
	out = []
	T = _rx()
	for d in frappe.get_all(SE, f, ["name", "from_warehouse", "to_warehouse", "add_to_transit", "modified", "owner"], order_by="modified desc", limit=100):
		rows = frappe.get_all("Stock Entry Detail", {"parent": d.name}, ["material_request", "t_warehouse", "rx_final_warehouse"], limit=200)
		if any(r.material_request for r in rows):
			continue  # sent for a request: finished from the request
		to = next((r.rx_final_warehouse or r.t_warehouse for r in rows if r.rx_final_warehouse or r.t_warehouse), None) or d.to_warehouse
		tb = T.branch_of(to) if to else None
		out.append(
			{
				"name": d.name,
				"from_label": _wh_label(d.from_warehouse),
				"to_label": _wh_label(to) if to else "",
				"to_branch": tb,
				"lines": len(rows),
				"transit": bool(d.add_to_transit),
				"modified": str(d.modified),
				"by": frappe.utils.get_fullname(d.owner),
			}
		)
	return out


@frappe.whitelist()
def push_draft(name: str) -> dict:
	"""A draft to finish on Send stock: where from and to, and its lines as they were saved."""
	_check()
	doc = _draft_doc(name)
	from rx_ui.forms.base import units_of

	rows = doc.items
	units = units_of([r.item_code for r in rows])
	src = doc.get("from_warehouse") or next((r.s_warehouse for r in rows if r.s_warehouse), None)
	to = next((r.get("rx_final_warehouse") or r.t_warehouse for r in rows if r.get("rx_final_warehouse") or r.t_warehouse), None) or doc.get("to_warehouse")
	batch = {r.name: cint(r.has_batch_no) for r in frappe.get_all("Item", {"name": ("in", [r.item_code for r in rows] or [""])}, ["name", "has_batch_no"])}
	return {
		"name": doc.name,
		"from_warehouse": src,
		"to_warehouse": to,
		"to_branch": _rx().branch_of(to) if to else None,
		"through_transit": bool(doc.add_to_transit),
		"modified": str(doc.modified),
		"lines": [
			{
				"item_code": r.item_code,
				"item_name": r.item_name,
				"qty": flt(r.qty),
				"uom": r.uom or r.stock_uom,
				"stock_uom": r.stock_uom,
				"conversion_factor": flt(r.conversion_factor) or 1,
				"uoms": units.get(r.item_code) or [{"uom": r.stock_uom, "factor": 1.0}],
				"batch_no": r.get("batch_no"),
				"has_batch_no": batch.get(r.item_code, 0),
				"in_stock": _stock(r.item_code, src) if src else 0,
				"batches": batches(r.item_code, src) if src and batch.get(r.item_code) else [],
			}
			for r in rows
		],
	}


@frappe.whitelist(methods=["POST"])
def discard_push(name: str) -> None:
	"""Throw a draft away (nothing had moved)."""
	_check()
	doc = _draft_doc(name)
	frappe.delete_doc(SE, doc.name, ignore_permissions=True)


def _for_sale(T, branch: str) -> list[dict]:
	"""The branch's warehouses for sale, its shelf (where stock goes by default) first."""
	shelf = T.shelf_of(branch)
	rows = [r.warehouse for r in T.branch_rows(branch) if r.warehouse and not T.is_transit(r.warehouse) and not T.not_for_sale(r.warehouse)]
	rows.sort(key=lambda w: w != shelf)
	return [{"name": w, "label": frappe.db.get_value("Warehouse", w, "warehouse_name") or w} for w in rows]


def _within(T, from_warehouse: str, to_warehouse: str) -> str:
	"""A move inside one branch: another of its warehouses for sale, which the person may send
	from too (a warehouse they're kept to, as for sending)."""
	branch = T.branch_of(from_warehouse)
	if not branch or not T.can(branch, T.PUSH):
		frappe.throw(_("You can't move stock from {0}.").format(from_warehouse), frappe.PermissionError)
	ok = {r.warehouse for r in T.branch_rows(branch) if r.warehouse and not T.is_transit(r.warehouse) and not T.not_for_sale(r.warehouse)}
	if to_warehouse == from_warehouse or to_warehouse not in ok or from_warehouse not in ok:
		frappe.throw(_("{0} isn't another of {1}'s warehouses for sale.").format(to_warehouse, branch))
	return to_warehouse


# ---- receiving ------------------------------------------------------------------------------------------
@frappe.whitelist()
def arrival(name: str) -> dict:
	"""A transfer: where it stands and its steps, what was sent, and, while it's on its way,
	what's still to come and whether I may receive it."""
	_check()
	T = _rx()
	se = frappe.get_doc(SE, name)
	se.check_permission("read")
	if se.purpose != "Material Transfer" or se.get("outgoing_stock_entry"):
		frappe.throw(_("{0} isn't stock sent between warehouses.").format(name))
	fb = T.branch_from(se)
	src = next((r.s_warehouse for r in se.items if r.s_warehouse), None)
	final = next((r.get("rx_final_warehouse") or r.t_warehouse for r in se.items if r.get("rx_final_warehouse") or r.t_warehouse), None)
	tb = T.branch_of(final) if final else None
	straight = not se.add_to_transit
	out = {
		"name": name,
		"sent_on": str(se.posting_date),
		"sent_by": frappe.utils.get_fullname(se.owner),
		"from_branch": fb,
		"from_label": _label(fb) or _wh_label(src),
		"to_branch": tb,
		"to_label": _wh_label(final) if straight or tb == fb else _label(tb),
		"to_warehouse": _wh_label(final),
		"transit": not straight,
		"status": T.status(name),
		"sent": [
			{"item_code": r.item_code, "item_name": r.item_name, "batch_no": r.get("batch_no"), "qty": flt(r.qty), "uom": r.uom}
			for r in se.items
		],
		"lines": [],
		"can_receive": False,
		"can_write_off": False,
		"can_recall": False,
		"recall_why": None,
		"can_refuse": False,
		"damaged_warehouse": None,
		"received_before": [],
		"delivery": None,
		"desk_url": f"/app/stock-entry/{name}",
	}
	if straight or se.docstatus != 1:
		return out
	info = T.in_transit(name)
	notes = frappe.get_all(SE, {"outgoing_stock_entry": name, "docstatus": 1}, ["name", "posting_date", "rx_receipt_note"], order_by="creation")
	if frappe.db.exists("DocType", "Rx Delivery"):
		out["delivery"] = frappe.db.get_value("Rx Delivery", {"source_type": SE, "source": name, "status": ("!=", "Cancelled")}, ["name", "status"], as_dict=True)
	out.update(
		to_branch=info["branch"],
		to_label=_label(info["branch"]),
		lines=info["lines"],
		can_receive=info["can_receive"],
		can_write_off=info["can_write_off"],
		# take it back (the sender, before any of it is received) or send it back (the receiver)
		can_recall=bool(info.get("can_recall")) and bool(info["lines"]),
		recall_why=info.get("recall_why"),
		can_refuse=bool(_tr()) and info["can_receive"] and bool(info["lines"]),
		damaged_warehouse=info["damaged_warehouse"],
		received_before=[{"name": n.name, "on": str(n.posting_date), "note": n.get("rx_receipt_note")} for n in notes],
	)
	return out


@frappe.whitelist(methods=["POST"])
def receive(name: str, lines) -> dict:
	"""lines = [{ste_detail, received, damaged}]: rx_setup receives it (damaged to the branch's
	Expired-Damaged, the rest stays on its way)."""
	_check()
	T = _rx()
	lines = json.loads(lines) if isinstance(lines, str) else lines
	got = T.receive(name, lines)
	left = T.in_transit(name)["lines"]
	return {"entry": got, "still_on_the_way": len(left)}


@frappe.whitelist(methods=["POST"])
def write_off(name: str) -> dict:
	_check()
	got = _rx().write_off_lost(name)
	return {"entry": got}
