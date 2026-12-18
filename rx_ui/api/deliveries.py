"""Deliveries (/rx/deliveries), on rx_delivery: the dispatch board made simple.

  Waiting         deliveries not yet on a trip, by zone: pack, a pharmacist checks the
                  controlled ones, tick some, pick a courier, Send out (rx_delivery's
                  make_trip, then the trip submitted: they're out for delivery). Without the
                  right to submit trips, the trip stays a draft for someone who has.
  Out             by trip: each stop recorded Delivered (who received it, what was
                  collected) or Not delivered (why), for couriers without the driver page.
  Not delivered   Try again (back to waiting) or Returned (a draft return of the sale).
  Delivered today and the cash couriers hold (cash-up stays in the desk).

Only the person's branches' deliveries (sent from their warehouses). rx_delivery's own
functions do the work and check the permissions; this module picks and shapes.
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


def _mine() -> list[str]:
	return [w["name"] for w in scope.my_warehouses()]


def _list(filters: dict, order_by: str = "posting_date asc, creation asc", limit: int = 300) -> list[dict]:
	whs = _mine()
	return frappe.get_list(
		RXD,
		filters={**filters, "warehouse": ("in", whs or [""])},
		fields=FIELDS,
		order_by=order_by,
		limit=limit,
	)


def badge(user: str | None = None) -> int:
	"""Waiting for a courier, plus not delivered (to decide), at the person's branches."""
	if not can_use(user):
		return 0
	try:
		from rx_delivery.delivery import OPEN

		whs = _mine()
		if not whs:
			return 0
		return frappe.db.count(RXD, {"warehouse": ("in", whs), "status": ("in", OPEN), "trip": ("is", "not set")}) + frappe.db.count(
			RXD, {"warehouse": ("in", whs), "status": "Failed"}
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
	from rx_delivery.delivery import OPEN, is_pharmacist

	couriers = _couriers()
	open_ = _list({"status": ("in", OPEN)})
	waiting = [d for d in open_ if not d.trip]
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
			and warehouse in %(whs)s group by courier having amount > 0 order by amount desc""",
			{"whs": tuple(_mine()) or ("",)},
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
	from rx_delivery.driver import REASONS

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
	from rx_delivery.trips import make_trip

	names = frappe.parse_json(deliveries) if isinstance(deliveries, str) else deliveries
	whs = set(_mine())
	for n in names or []:
		if frappe.db.get_value(RXD, n, "warehouse") not in whs:
			frappe.throw(_("{0} isn't from one of your branches.").format(n), frappe.PermissionError)
	trip = make_trip(names, courier)
	return {"trip": trip, "sent": _send(trip)}


@frappe.whitelist(methods=["POST"])
def send_trip(trip: str) -> dict:
	"""A draft trip (made here or on the dispatch board) sent out."""
	frappe.has_permission(TRIP, "submit", throw=True)
	return {"trip": trip, "sent": _send(trip)}
