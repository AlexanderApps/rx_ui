"""Adverse reaction reports (/rx/adr), with Rx Care: its Rx ADR Report (the FDA's "Blue
Form"), in a short form a pharmacist can fill at the counter.

list        open reports (Draft, Ready) by due date, then the latest sent or closed
new         the reporter (the pharmacist and their branch), today
patient     date of birth, gender, latest weight, and their sales of the last 90 days
products    suspected-product rows from one of those sales (batch, expiry, maker...)
save        create or update the report: what happened, how serious, the patient, the
            products, the reporter. A new report with a patient gets their other medicines
            (3 months' purchases, chronic medications) as Rx Care fills them.
status      Rx Care's own steps: Ready (needs the FDA's minimum), Sent to FDA, Closed

Everything else on the form (dechallenge, the other medicines, follow-up, emailing the FDA)
is in the desk; the report opens there with what was typed. Pharmacists only, as in Rx Care.
"""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, today

DOCTYPE = "Rx ADR Report"
EDIT = (
	"report_type", "learned_on", "reaction", "reaction_start", "reaction_stop", "outcome",
	"death", "life_threatening", "disability", "disability_detail", "hospitalisation", "other_serious", "other_serious_detail",
	"patient", "patient_name", "sex", "date_of_birth", "age", "weight", "pregnant",
	"reporter_name", "profession", "reporter_phone", "reporter_email", "institution_address", "treatment_centre", "branch",
)
CHECKS = ("death", "life_threatening", "disability", "hospitalisation", "other_serious")
PRODUCT = ("sales_invoice", "item", "brand", "generic", "batch_no", "expiry_date", "manufacturer", "source", "indication", "prescribed", "dosage", "days", "route", "date_started", "date_stopped")
SHOWN = ("name", "status", "report_type", "patient_name", "reaction", "serious", "learned_on", "due_date", "sent_on", "on_time")
PRINT_FORMAT = "Rx ADR Report (FDA)"


def can_use(user: str | None = None) -> bool:
	if "rx_care" not in frappe.get_installed_apps():
		return False
	from rx_care.ui_api import is_pharmacist

	return is_pharmacist(user)


def _need() -> None:
	if not can_use():
		frappe.throw(_("Adverse reaction reports are for pharmacists."), frappe.PermissionError)


def _json(v):
	return json.loads(v) if isinstance(v, str) else (v or {})


def _row(r) -> dict:
	r = frappe._dict(r)
	r.serious = cint(r.serious)
	for k in ("learned_on", "due_date", "sent_on"):
		r[k] = str(r[k]) if r.get(k) else None
	r.days_left = (getdate(r.due_date) - getdate(today())).days if r.due_date and r.status in ("Draft", "Ready") else None
	return r


@frappe.whitelist()
def listing() -> dict:
	_need()
	open_ = frappe.get_list(DOCTYPE, {"status": ("in", ("Draft", "Ready"))}, list(SHOWN), order_by="due_date asc, creation asc", limit_page_length=50)
	done = frappe.get_list(DOCTYPE, {"status": ("in", ("Sent to FDA", "Closed"))}, list(SHOWN), order_by="modified desc", limit_page_length=10)
	return {"open": [_row(r) for r in open_], "done": [_row(r) for r in done], "desk_list_url": "/app/rx-adr-report"}


@frappe.whitelist()
def new() -> dict:
	_need()
	from rx_care.ui_api import reporter_defaults

	return {"values": {"report_type": "Adverse reaction", "learned_on": today(), **reporter_defaults()}, "options": _options()}


def _options() -> dict:
	meta = frappe.get_meta(DOCTYPE)
	sel = lambda f: [o for o in (meta.get_field(f).options or "").split("\n") if o]  # noqa: E731
	pmeta = frappe.get_meta("Rx ADR Product")
	return {"report_type": sel("report_type"), "outcome": sel("outcome"), "pregnant": sel("pregnant"), "route": [o for o in (pmeta.get_field("route").options or "").split("\n") if o]}


@frappe.whitelist()
def patient(customer: str, learned_on: str | None = None) -> dict:
	_need()
	from rx_care.ui_api import patient_details, sales_of

	name = frappe.db.get_value("Customer", customer, "customer_name")
	if not name:
		frappe.throw(_("No customer {0}").format(customer))
	return {"patient_name": name, **patient_details(customer), "sales": [{**s, "posting_date": str(s.posting_date), "grand_total": flt(s.grand_total)} for s in sales_of(customer, learned_on)]}


@frappe.whitelist()
def products(invoice: str, patient: str | None = None) -> list[dict]:
	_need()
	from rx_care.ui_api import products_from

	return [{k: (str(v) if k in ("expiry_date", "date_started") and v else v) for k, v in r.items()} for r in products_from(invoice, patient)]


def _view(doc) -> dict:
	from rx_care.ui_api import adr_missing as missing

	editable = doc.status in ("Draft", "Ready") and bool(frappe.has_permission(DOCTYPE, "write", doc=doc))
	q = f"doctype={frappe.utils.quote(DOCTYPE)}&name={frappe.utils.quote(doc.name)}&format={frappe.utils.quote(PRINT_FORMAT)}"
	values = {f: doc.get(f) for f in EDIT}
	for f in ("learned_on", "reaction_start", "reaction_stop", "date_of_birth"):
		values[f] = str(values[f]) if values[f] else None
	for f in CHECKS:
		values[f] = cint(values[f])
	return {
		"name": doc.name,
		"status": doc.status,
		"serious": cint(doc.serious),
		"due_date": str(doc.due_date) if doc.due_date else None,
		"sent_on": str(doc.sent_on) if doc.sent_on else None,
		"sent_method": doc.sent_method,
		"fda_reference": doc.fda_reference,
		"values": values,
		"products": [{k: (str(r.get(k)) if r.get(k) and k in ("expiry_date", "date_started", "date_stopped") else r.get(k)) for k in PRODUCT} for r in doc.products],
		"other_medicines": len(doc.other_medicines or []),
		"missing": missing(doc),
		"editable": editable,
		"modified": str(doc.modified),
		"desk_url": f"/app/rx-adr-report/{frappe.utils.quote(doc.name)}",
		"print_url": f"/printview?{q}&trigger_print=1",
		"pdf_url": f"/api/method/frappe.utils.print_format.download_pdf?{q}",
		"options": _options(),
	}


@frappe.whitelist()
def get(name: str) -> dict:
	_need()
	doc = frappe.get_doc(DOCTYPE, name)
	doc.check_permission("read")
	return _view(doc)


@frappe.whitelist(methods=["POST"])
def save(values, products=None, name: str | None = None, modified: str | None = None) -> dict:
	_need()
	values = _json(values)
	rows = [r for r in (_json(products) if products is not None else []) if (r or {}).get("brand")]
	if name:
		doc = frappe.get_doc(DOCTYPE, name)
		doc.check_permission("write")
		if doc.status not in ("Draft", "Ready"):
			frappe.throw(_("{0} has been sent to the FDA: add a follow-up in the desk.").format(name))
		if modified and str(doc.modified) != str(modified):
			frappe.throw(_("{0} was changed by someone else since you opened it. Open it again.").format(name))
	else:
		doc = frappe.new_doc(DOCTYPE)
		doc.status = "Draft"
	for f in EDIT:
		if f in values:
			v = values[f]
			doc.set(f, cint(v) if f in CHECKS else (v if v not in ("",) else None))
	if not cint(doc.disability):
		doc.disability_detail = None
	if not cint(doc.other_serious):
		doc.other_serious_detail = None
	if products is not None:
		doc.set("products", [{k: r.get(k) or None for k in PRODUCT} for r in rows])
	if doc.is_new() and doc.patient and not doc.get("other_medicines"):
		from rx_care.ui_api import other_medicines

		exclude = [r.item for r in doc.products if r.item]
		doc.set("other_medicines", other_medicines(doc.patient, str(doc.learned_on or today()), exclude))
	if doc.status == "Ready" and _missing(doc):  # a Ready report edited below the minimum goes back to Draft
		doc.status = "Draft"
	doc.save() if not doc.is_new() else doc.insert()
	return _view(doc)


def _missing(doc) -> list[str]:
	from rx_care.ui_api import adr_missing as missing

	return missing(doc)


@frappe.whitelist(methods=["POST"])
def status(name: str, status: str, sent_on: str | None = None, method: str | None = None, reference: str | None = None) -> dict:
	_need()
	from rx_care.ui_api import set_adr_status as set_status

	set_status(name, status, sent_on=sent_on, method=method, reference=reference)
	return _view(frappe.get_doc(DOCTYPE, name))


def badge(user: str | None = None) -> int:
	"""Reports due to the FDA within 2 days or late (Rx Care's Rx Home badge)."""
	from rx_care.ui_api import adr_badge as home_badge

	b = home_badge(user)
	return cint(b.get("count")) if b else 0
