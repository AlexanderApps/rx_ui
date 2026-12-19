"""Couriers and zones (/rx/couriers), on rx_delivery's Rx Courier, Rx Delivery Zone and
Rx Delivery Settings.

Couriers    each courier: employee / rider / third party / subcontractor, phone, how they
            record a run (driver page or handover note), vehicle, how they're paid; the last
            30 days (delivered, failed), out now, cash collected not yet cashed up; add or
            change one (rx_delivery keeps their Driver and Vehicle in step for Delivery Trips)
Zones       each zone: fee, fee per km, its neighbourhoods and landmarks, deliveries in the last
            30 days; add or change one
Setup       Rx Delivery Settings: the till's Deliver button, city and country code, how an
            unbilled order pays, what the courier sees, run links, delivery codes, the messages
            sent to customers; the accounts and fee item stay on the desk
"""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, nowdate

COURIER = "Rx Courier"
ZONE = "Rx Delivery Zone"
RXD = "Rx Delivery"
SETTINGS = "Rx Delivery Settings"
C_FIELDS = ("kind", "employee", "supplier", "company_name", "phone", "whatsapp", "records", "user", "plate", "vehicle_type", "pay_basis", "pay_rate", "net_at_cashup", "disabled")
C_CHECKS = ("net_at_cashup", "disabled")
Z_FIELDS = ("company", "fee", "fee_per_km", "areas", "disabled")
S_FIELDS = ("at_till", "city", "country_code", "so_payment", "driver_items", "run_link_hours", "run_link_one_phone", "ask_code", "msg_out", "msg_on_way", "msg_delivered", "msg_failed")
S_CHECKS = ("at_till", "driver_items", "run_link_one_phone", "ask_code")
LINKS = {"supplier": ("Supplier", "supplier_name"), "employee": ("Employee", "employee_name"), "user": ("User", "full_name")}


def _on() -> bool:
	return "rx_delivery" in frappe.get_installed_apps() and bool(frappe.db.exists("DocType", COURIER))


ROLES = {"Rx Dispatcher", "System Manager", "Sales Manager", "Stock Manager", "Rx Setup Manager"}


def can_use(user: str | None = None) -> bool:
	"""Dispatchers and managers (rx_delivery also lets sales and stock users change couriers, but
	how couriers are paid isn't a till job)."""
	user = user or frappe.session.user
	return _on() and (user == "Administrator" or bool(ROLES & set(frappe.get_roles(user)))) and bool(frappe.has_permission(COURIER, "write", user=user))


def _need() -> None:
	if not can_use():
		frappe.throw(_("Couriers and zones are for dispatchers and managers."), frappe.PermissionError)


def _meta_options(doctype: str, field: str) -> list[str]:
	return [o for o in (frappe.get_meta(doctype).get_field(field).options or "").split("\n") if o]


@frappe.whitelist()
def overview() -> dict:
	_need()
	since = add_days(nowdate(), -30)
	couriers = frappe.get_all(COURIER, fields=["name", "courier_name", *C_FIELDS, "vehicle"], order_by="disabled asc, courier_name asc")
	stats = {}
	for c, st, n in frappe.db.sql(f"select courier, status, count(*) from `tab{RXD}` where docstatus < 2 and posting_date >= %s and ifnull(courier, '') != '' group by courier, status", since):
		stats.setdefault(c, {})[st] = n
	out_now = dict(frappe.db.sql(f"select courier, count(*) from `tab{RXD}` where status = 'Out for delivery' and ifnull(courier, '') != '' group by courier"))
	held = dict(
		frappe.db.sql(
			f"""select courier, sum(collected_amount) from `tab{RXD}` where status = 'Delivered' and ifnull(cashup, '') = ''
			and collected_method in ('Cash', 'MoMo') and ifnull(courier, '') != '' group by courier"""
		)
	)
	names = {}
	for f, (dt, label) in LINKS.items():
		keys = [c.get(f) for c in couriers if c.get(f)]
		if keys:
			names[f] = dict(frappe.get_all(dt, {"name": ("in", keys)}, ["name", label], as_list=True))
	for c in couriers:
		s = stats.get(c.name, {})
		c.disabled, c.net_at_cashup, c.pay_rate = cint(c.disabled), cint(c.net_at_cashup), flt(c.pay_rate)
		c.delivered, c.failed = cint(s.get("Delivered")), cint(s.get("Failed"))
		c.out_now = cint(out_now.get(c.name))
		c.held = flt(held.get(c.name))
		for f in LINKS:
			c[f"{f}_label"] = names.get(f, {}).get(c.get(f)) if c.get(f) else None
	zones = frappe.get_all(ZONE, fields=["name", "zone_name", *Z_FIELDS], order_by="disabled asc, zone_name asc")
	zcount = dict(frappe.db.sql(f"select zone, count(*) from `tab{RXD}` where docstatus < 2 and posting_date >= %s and ifnull(zone, '') != '' group by zone", since))
	for z in zones:
		z.disabled, z.fee, z.fee_per_km = cint(z.disabled), flt(z.fee), flt(z.fee_per_km)
		z.deliveries = cint(zcount.get(z.name))
	return {
		"couriers": couriers,
		"zones": zones,
		"kinds": _meta_options(COURIER, "kind"),
		"records": _meta_options(COURIER, "records"),
		"vehicles": _meta_options(COURIER, "vehicle_type"),
		"pay_bases": _meta_options(COURIER, "pay_basis"),
		"can_zones": bool(frappe.has_permission(ZONE, "write")),
		"can_settings": bool(frappe.has_permission(SETTINGS, "write")),
		"currency": frappe.db.get_default("currency"),
	}


@frappe.whitelist()
def search_link(field: str, txt: str = "") -> list[dict]:
	"""Suppliers, employees or users for a courier's form."""
	_need()
	if field not in LINKS:
		frappe.throw(_("Not a field to search."))
	dt, label = LINKS[field]
	f = {"enabled": 1} if dt == "User" else ({"status": "Active"} if dt == "Employee" else {"disabled": 0})
	if dt == "User":
		f["user_type"] = "System User"
	t = f"%{(txt or '').strip()}%"
	rows = frappe.get_list(dt, filters=f, or_filters=[["name", "like", t], [label, "like", t]], fields=["name", label], limit_page_length=20, order_by=f"{label} asc")
	return [{"value": r.name, "label": r.get(label) or r.name, "description": r.name if r.get(label) and r.get(label) != r.name else None} for r in rows]


@frappe.whitelist(methods=["POST"])
def save_courier(values, name: str | None = None) -> dict:
	_need()
	v = json.loads(values) if isinstance(values, str) else (values or {})
	if name:
		doc = frappe.get_doc(COURIER, name)
	else:
		label = " ".join((v.get("courier_name") or "").split())
		if not label:
			frappe.throw(_("Give the courier's name."))
		if frappe.db.exists(COURIER, label):
			frappe.throw(_("{0} is already a courier.").format(label))
		doc = frappe.new_doc(COURIER)
		doc.courier_name = label
	for f in C_FIELDS:
		if f not in v:
			continue
		if f in C_CHECKS:
			doc.set(f, cint(v[f]))
		elif f == "pay_rate":
			doc.pay_rate = flt(v[f])
		else:
			doc.set(f, (str(v[f]).strip() if v[f] is not None else "") or None)
	if flt(doc.pay_rate) < 0:
		frappe.throw(_("The pay rate can't be below zero."))
	if doc.pay_basis and not doc.supplier and doc.kind != "Employee":
		frappe.throw(_("Choose the supplier they're paid as: paying per run makes a purchase invoice."))
	doc.save()
	return {"name": doc.name}


@frappe.whitelist(methods=["POST"])
def save_zone(values, name: str | None = None) -> dict:
	_need()
	if not frappe.has_permission(ZONE, "write"):
		frappe.throw(_("You can't change zones."), frappe.PermissionError)
	v = json.loads(values) if isinstance(values, str) else (values or {})
	if name:
		doc = frappe.get_doc(ZONE, name)
	else:
		label = " ".join((v.get("zone_name") or "").split())
		if not label:
			frappe.throw(_("Give the zone a name."))
		if frappe.db.exists(ZONE, label):
			frappe.throw(_("{0} is already a zone.").format(label))
		doc = frappe.new_doc(ZONE)
		doc.zone_name = label
	for f in Z_FIELDS:
		if f not in v:
			continue
		if f == "disabled":
			doc.disabled = cint(v[f])
		elif f in ("fee", "fee_per_km"):
			doc.set(f, flt(v[f]))
		elif f == "areas":
			doc.areas = "\n".join(x.strip() for x in (v[f] or "").splitlines() if x.strip()) or None
		else:
			doc.set(f, v[f] or None)
	if flt(doc.fee) < 0 or flt(doc.fee_per_km) < 0:
		frappe.throw(_("Fees can't be below zero."))
	doc.save()
	return {"name": doc.name}


@frappe.whitelist()
def settings() -> dict:
	_need()
	s = frappe.get_cached_doc(SETTINGS)
	links = {f: s.get(f) for f in ("fee_item", "pay_on_delivery", "cash_mode", "momo_mode")}
	return {
		"values": {f: (cint(s.get(f)) if f in S_CHECKS else s.get(f)) for f in S_FIELDS},
		"links": links,
		"so_payments": _meta_options(SETTINGS, "so_payment"),
		"can_settings": bool(frappe.has_permission(SETTINGS, "write")),
	}


@frappe.whitelist(methods=["POST"])
def save_settings(values) -> dict:
	_need()
	if not frappe.has_permission(SETTINGS, "write"):
		frappe.throw(_("You can't change delivery settings."), frappe.PermissionError)
	v = json.loads(values) if isinstance(values, str) else (values or {})
	s = frappe.get_single(SETTINGS)
	for f in S_FIELDS:
		if f not in v:
			continue
		if f in S_CHECKS:
			s.set(f, cint(v[f]))
		elif f == "run_link_hours":
			s.run_link_hours = max(cint(v[f]), 1)
		else:
			s.set(f, v[f] if v[f] not in ("",) else None)
	s.save()
	frappe.clear_document_cache(SETTINGS, SETTINGS)
	return settings()
