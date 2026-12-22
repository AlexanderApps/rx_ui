"""Deliveries (/rx/deliveries), on rx_delivery: the dispatch board made simple.

  Waiting         deliveries not yet on a trip, by zone: pack, a pharmacist checks the
                  controlled ones, tick some, pick a courier, Send out (rx_delivery's
                  make_trip, then the trip submitted: they're out for delivery). Without the
                  right to submit trips, the trip stays a draft for someone who has.
  Out             by trip: each stop recorded Delivered (who received it, what was
                  collected) or Not delivered (why), for couriers without the driver page.
  Not delivered   Try again (back to waiting) or Returned (a draft return of the sale).
  Delivered today and what couriers hold: each opens their cash-up (rx_ui.api.cashup).

The same deliveries as the desk's dispatch board: everything the person may read, held
to their branches' warehouses when rx_setup limits them to branches (a delivery not yet
tied to a warehouse shows to them too). One on a cancelled trip is waiting again, as on
the board. rx_delivery's own functions do the work and check the permissions; this
module picks and shapes.
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, nowdate

from rx_ui import scope

RXD = "Rx Delivery"
TRIP = "Delivery Trip"
FIELDS = [
	"name", "status", "customer", "customer_name", "phone", "whatsapp", "zone", "address", "address_display",
	"gps_code", "landmark", "payment", "amount_to_collect", "fee", "grand_total", "currency", "items_summary",
	"controlled", "cold_chain", "checked_by", "posting_date", "source_type", "source", "latitude", "longitude",
	"trip", "courier", "out_at", "delivered_at", "received_by", "collected_amount", "collected_method",
	"failure_reason", "failure_note", "failed_at", "packed_at", "warehouse", "creation",
]  # fmt: skip


def can_use(user: str | None = None) -> bool:
	return "rx_delivery" in frappe.get_installed_apps() and bool(frappe.has_permission(RXD, "read", user=user))


def _whs() -> list[str] | None:
	"""Every warehouse of the person's branches (stores too); None: no branch limit."""
	if not scope.has_rx():
		return None
	from rx_setup.ui_api.scope import warehouses

	return warehouses()


def _scope_sql() -> tuple[str, dict]:
	whs = _whs()
	if whs is None:
		return "", {}
	return " and (ifnull(warehouse, '') = '' or warehouse in %(whs)s)", {"whs": tuple(whs) or ("",)}


def _mine(name: str) -> bool:
	whs = _whs()
	return whs is None or (frappe.db.get_value(RXD, name, "warehouse") or "") in ("", *whs)


def _list(filters: dict, order_by: str = "posting_date asc, creation asc", limit: int = 300) -> list[dict]:
	whs = _whs()
	return frappe.get_list(
		RXD,
		filters=filters,
		or_filters=None if whs is None else [["warehouse", "in", whs or [""]], ["warehouse", "is", "not set"]],
		fields=FIELDS,
		order_by=order_by,
		limit=limit,
	)


def _dead_trips() -> set[str]:
	"""Cancelled trips that still hold open deliveries (rx_delivery puts them back in a job)."""
	return set(
		frappe.db.sql_list(
			"""select distinct d.trip from `tabRx Delivery` d join `tabDelivery Trip` t on t.name = d.trip
			where t.docstatus = 2 and d.status in ('Out for delivery', 'Pending', 'Packed')"""
		)
	)


def badge(user: str | None = None) -> int:
	"""Waiting for a courier, plus not delivered (to decide), at the person's branches."""
	if not can_use(user):
		return 0
	try:
		from rx_delivery.ui_api import OPEN

		where, args = _scope_sql()
		return cint(
			frappe.db.sql(
				f"""select count(*) from `tabRx Delivery` d where docstatus < 2 {where} and (status = 'Failed'
				or (status in %(open)s and (ifnull(trip, '') = ''
					or exists (select 1 from `tabDelivery Trip` t where t.name = d.trip and t.docstatus = 2))))""",
				{**args, "open": tuple(OPEN)},
			)[0][0]
		)
	except Exception:  # noqa: BLE001 -- a badge
		return 0


def _couriers() -> dict[str, frappe._dict]:
	return {
		c.name: c
		for c in frappe.get_all(
			"Rx Courier", {"disabled": 0}, ["name", "courier_name", "kind", "phone", "records", "vehicle_type", "driver"], order_by="courier_name"
		)
	}


def _trip_info(names: set[str], couriers: dict) -> dict[str, dict]:
	if not names:
		return {}
	by_driver = {c.driver: c for c in couriers.values() if c.driver}
	out = {}
	for t in frappe.get_all(TRIP, {"name": ("in", list(names))}, ["name", "docstatus", "driver", "driver_name", "departure_time", "status"]):
		c = by_driver.get(t.driver)
		out[t.name] = {
			"name": t.name,
			"draft": t.docstatus == 0,
			"courier": c.name if c else None,
			"courier_name": (c.courier_name if c else None) or t.driver_name,
			"phone": c.phone if c else None,
			"records": c.records if c else None,
			"departure": str(t.departure_time) if t.departure_time else None,
		}
	return out


@frappe.whitelist()
def board() -> dict:
	if not can_use():
		frappe.throw(_("You can't see deliveries."), frappe.PermissionError)
	from rx_delivery.ui_api import OPEN, is_pharmacist

	couriers = _couriers()
	open_ = _list({"status": ("in", OPEN)})
	dead = _dead_trips()
	if dead:
		frappe.enqueue(
			"rx_delivery.ui_api.heal_cancelled", queue="short", job_id="rx_delivery:heal_cancelled", deduplicate=True,
			enqueue_after_commit=True,
		)
	waiting = [d for d in open_ if not d.trip or d.trip in dead]
	for d in waiting:
		d.trip = None
	drafts_d = [d for d in open_ if d.trip]
	out = _list({"status": "Out for delivery"}, order_by="out_at asc, creation asc")
	failed = _list({"status": "Failed"}, order_by="failed_at desc")
	today = getdate(nowdate())
	done = [
		d for d in _list({"status": "Delivered", "delivered_at": (">=", str(today))}, order_by="delivered_at desc", limit=100)
	]
	trips = _trip_info({d.trip for d in drafts_d + out if d.trip}, couriers)

	def group(rows):
		by: dict[str, dict] = {}
		for d in rows:
			t = trips.get(d.trip) or {"name": d.trip, "draft": False, "courier_name": None}
			by.setdefault(d.trip, {**t, "stops": []})["stops"].append(d)
		return sorted(by.values(), key=lambda t: t.get("departure") or "")

	for d in done:
		c = couriers.get(d.courier)
		d.courier_name = c.courier_name if c else d.courier

	held = []
	if frappe.has_permission("Rx Courier Cash-up", "create"):
		for r in frappe.db.sql(
			"""select courier, count(*) n, sum(case when collected_method in ('Cash','MoMo') then collected_amount else 0 end) amount
			from `tabRx Delivery` where status = 'Delivered' and ifnull(courier, '') != '' and ifnull(cashup, '') = ''
			{where} group by courier order by amount desc""".format(where=_scope_sql()[0]),
			_scope_sql()[1],
			as_dict=True,
		):
			c = couriers.get(r.courier)
			held.append({"courier": r.courier, "courier_name": c.courier_name if c else r.courier, "count": cint(r.n), "amount": flt(r.amount)})

	return {
		"waiting": waiting,
		"drafts": group(drafts_d),
		"out": group(out),
		"failed": failed,
		"done": done,
		"held": held,
		"couriers": [
			{"name": c.name, "label": c.courier_name, "kind": c.kind, "phone": c.phone, "records": c.records} for c in couriers.values()
		],
		"zones": frappe.get_all("Rx Delivery Zone", {"disabled": 0}, pluck="name", order_by="name"),
		"pharmacist": is_pharmacist(),
		"can_write": bool(frappe.has_permission(RXD, "write")),
		"can_trip": bool(frappe.has_permission(TRIP, "create")),
		"can_send": bool(frappe.has_permission(TRIP, "submit")),
		"reasons": _reasons(),
		"currency": (waiting or out or [{}])[0].get("currency") if (waiting or out) else None,
	}


def _reasons() -> list[str]:
	from rx_delivery.ui_api import FAIL_REASONS as REASONS

	return list(REASONS)


def _send(trip: str) -> bool:
	"""Submit the trip (out for delivery) when the person may; else it stays a draft."""
	if not frappe.has_permission(TRIP, "submit"):
		return False
	t = frappe.get_doc(TRIP, trip)
	if t.docstatus == 0:
		t.submit()
	return True


@frappe.whitelist(methods=["POST"])
def send(deliveries, courier: str) -> dict:
	"""A trip for the courier with these deliveries, in this order; sent out when allowed."""
	from rx_delivery.ui_api import make_trip

	names = frappe.parse_json(deliveries) if isinstance(deliveries, str) else deliveries
	for n in names or []:
		if not _mine(n):
			frappe.throw(_("{0} isn't from one of your branches.").format(n), frappe.PermissionError)
	if _dead_trips() & set(frappe.get_all(RXD, {"name": ("in", names or [""])}, pluck="trip")):
		from rx_delivery.ui_api import heal_cancelled

		heal_cancelled()  # off their cancelled trip first, as the board's job would
	trip = make_trip(names, courier)
	return {"trip": trip, "sent": _send(trip)}


@frappe.whitelist(methods=["POST"])
def send_trip(trip: str) -> dict:
	"""A draft trip (made here or on the dispatch board) sent out."""
	frappe.has_permission(TRIP, "submit", throw=True)
	return {"trip": trip, "sent": _send(trip)}
