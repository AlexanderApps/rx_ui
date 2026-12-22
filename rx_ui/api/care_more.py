"""More of Rx Care in /rx: patients' long-term medication and referrals.

Medication (/rx/medication)   who takes what long-term (Rx Chronic Medication): find a
                              patient's, put a patient on a medicine (condition, dose, how
                              often, how long a refill lasts, who prescribed it), change it,
                              pause, stop or restart it. Sales of the medicine to the patient
                              add refills (Rx Care, on the sale).
Referrals (/rx/referrals)     a referral to a facility or doctor (Rx Referral) with what of
                              the patient's record goes with it (readings, tests, notes,
                              medication), printed with Rx Care's health record.
The health record             the patient's printable record (Rx Care's), from their card.

Rx Care's permissions throughout: confidential conditions and tests only for pharmacists.
"""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, nowdate

MED = "Rx Chronic Medication"
REF = "Rx Referral"
MED_FIELDS = ("condition", "item", "dose", "frequency", "qty_per_refill", "days_supply", "prescriber", "facility", "start_date", "note")


def _care() -> bool:
	return "rx_care" in frappe.get_installed_apps()


def can_medication(user: str | None = None) -> bool:
	return _care() and bool(frappe.has_permission(MED, "create", user=user or frappe.session.user))


def can_refer(user: str | None = None) -> bool:
	return _care() and bool(frappe.has_permission(REF, "create", user=user or frappe.session.user))


def can_record(user: str | None = None) -> bool:
	return _care() and bool(frappe.has_permission("Rx Health Check", "read", user=user or frappe.session.user))


def _need(ok: bool, what: str) -> None:
	if not ok:
		frappe.throw(_("You can't {0}.").format(what), frappe.PermissionError)


def record_url(patient: str) -> str:
	"""Rx Care's printable record: readings and notes of the last year, the medication."""
	from frappe.utils import add_months, quote

	return (
		f"/api/method/rx_care.ui_api.record_view?patient={quote(patient)}&from_date={add_months(nowdate(), -12)}&to_date={nowdate()}"
		"&measures=bp,pulse,spo2,temperature,body&notes=1&medications=1"
	)


# ---- medication ----------------------------------------------------------------------------------
@frappe.whitelist()
def medication_list(txt: str = "", status: str = "Active") -> dict:
	_need(can_medication(), _("see patients' medication"))
	f = {"status": status} if status in ("Active", "Paused", "Stopped") else {}
	or_f = [["patient_name", "like", f"%{txt}%"], ["patient", "like", f"%{txt}%"], ["item_name", "like", f"%{txt}%"], ["generic", "like", f"%{txt}%"]] if txt else None
	rows = frappe.get_list(
		MED,
		filters=f,
		or_filters=or_f,
		fields=["name", "patient", "patient_name", "item_name", "generic", "condition", "dose", "frequency", "status", "next_due"],
		order_by="patient_name asc, creation asc",
		limit_page_length=300,
	)
	today = getdate(nowdate())
	by: dict[str, dict] = {}
	for r in rows:
		p = by.setdefault(r.patient, {"patient": r.patient, "patient_name": r.patient_name, "meds": []})
		p["meds"].append(
			{
				"name": r.name,
				"medicine": r.generic or r.item_name,
				"brand": r.item_name if r.generic else None,
				"condition": r.condition,
				"dose": " ".join(x for x in (r.dose, r.frequency) if x) or None,
				"status": r.status,
				"days": (getdate(r.next_due) - today).days if r.next_due else None,
			}
		)
	return {"patients": list(by.values()), "count": len(rows), "can_refer": can_refer()}


def _options() -> dict:
	from rx_care.ui_api import is_pharmacist

	f = {} if is_pharmacist() else {"confidential": 0}
	return {"conditions": frappe.get_all("Rx Condition", f, pluck="name", order_by="name")}


@frappe.whitelist()
def medication(name: str | None = None, patient: str | None = None) -> dict:
	_need(can_medication(), _("put patients on medication"))
	if name:
		d = frappe.get_doc(MED, name)
		d.check_permission("read")
		values = {f: d.get(f) for f in MED_FIELDS}
		values["start_date"] = str(d.start_date) if d.start_date else None
		return {
			**_options(),
			"name": d.name,
			"patient": d.patient,
			"patient_name": d.patient_name,
			"item_name": d.item_name,
			"status": d.status,
			"values": values,
			"last_refill": str(d.last_refill) if d.last_refill else None,
			"next_due": str(d.next_due) if d.next_due else None,
			"adherence": flt(d.adherence) if d.adherence is not None else None,
			"refills": [{"date": str(r.refill_date), "qty": flt(r.qty), "days": cint(r.days_supply), "invoice": r.get("invoice")} for r in sorted(d.refills, key=lambda r: r.refill_date, reverse=True)][:10],
			"editable": bool(frappe.has_permission(MED, "write", doc=d)),
			"desk_url": f"/app/rx-chronic-medication/{frappe.utils.quote(d.name)}",
		}
	out = {**_options(), "name": None, "status": "Active", "values": {"start_date": nowdate(), "days_supply": 30}, "editable": True}
	if patient:
		out["patient"] = patient
		out["patient_name"] = frappe.db.get_value("Customer", patient, "customer_name")
	return out


@frappe.whitelist(methods=["POST"])
def save_medication(values, patient: str | None = None, name: str | None = None) -> dict:
	_need(can_medication(), _("put patients on medication"))
	v = frappe._dict(json.loads(values) if isinstance(values, str) else values)
	if name:
		d = frappe.get_doc(MED, name)
		d.check_permission("write")
	else:
		if not patient or not frappe.db.exists("Customer", patient):
			frappe.throw(_("Choose the patient."))
		d = frappe.new_doc(MED)
		d.patient = patient
		d.patient_name = frappe.db.get_value("Customer", patient, "customer_name")
		d.status = "Active"
	for f in MED_FIELDS:
		if f in v:
			d.set(f, v.get(f) if v.get(f) not in ("",) else None)
	if not d.condition:
		frappe.throw(_("Choose what it's for (the condition)."))
	if not d.item:
		frappe.throw(_("Choose the medicine."))
	if cint(d.days_supply) <= 0:
		frappe.throw(_("Say how many days a refill lasts."))
	d.item_name = frappe.db.get_value("Item", d.item, "item_name")
	d.save() if not d.is_new() else d.insert()
	return medication(d.name)


@frappe.whitelist(methods=["POST"])
def set_medication_status(name: str, status: str) -> dict:
	_need(can_medication(), _("change patients' medication"))
	if status not in ("Active", "Paused", "Stopped"):
		frappe.throw(_("Unknown status {0}").format(status))
	d = frappe.get_doc(MED, name)
	d.check_permission("write")
	d.status = status
	d.save()
	return medication(name)


@frappe.whitelist()
def conditions(txt: str = "") -> list[dict]:
	_need(can_medication(), _("put patients on medication"))
	return [{"value": c, "label": c} for c in _options()["conditions"] if txt.lower() in c.lower()][:30]


# ---- referrals -----------------------------------------------------------------------------------
@frappe.whitelist()
def referral_list(txt: str = "") -> dict:
	_need(can_refer(), _("refer patients"))
	or_f = [["patient_name", "like", f"%{txt}%"], ["referred_to", "like", f"%{txt}%"], ["name", "like", f"%{txt}%"]] if txt else None
	rows = frappe.get_list(REF, or_filters=or_f, fields=["name", "patient", "patient_name", "referred_to", "urgency", "referral_date", "reason"], order_by="referral_date desc, creation desc", limit_page_length=50)
	for r in rows:
		r.referral_date = str(r.referral_date)
		r.print_url = f"/api/method/rx_care.ui_api.record_view?referral={frappe.utils.quote(r.name)}"
	return {"rows": rows, "desk_list_url": "/app/rx-referral"}


@frappe.whitelist()
def referral_context(patient: str | None = None) -> dict:
	_need(can_refer(), _("refer patients"))
	from rx_care.ui_api import record_options as options

	o = options()
	return {
		"measures": o["measures"],
		"tests": [t.name for t in o["tests"]],
		"patient": patient,
		"patient_name": frappe.db.get_value("Customer", patient, "customer_name") if patient else None,
		"today": nowdate(),
	}


@frappe.whitelist(methods=["POST"])
def save_referral(values) -> dict:
	_need(can_refer(), _("refer patients"))
	v = frappe._dict(json.loads(values) if isinstance(values, str) else values)
	if not v.patient or not frappe.db.exists("Customer", v.patient):
		frappe.throw(_("Choose the patient."))
	if not (v.referred_to or "").strip():
		frappe.throw(_("Say who the patient is referred to."))
	from frappe.utils import add_months

	d = frappe.get_doc(
		{
			"doctype": REF,
			"patient": v.patient,
			"patient_name": frappe.db.get_value("Customer", v.patient, "customer_name"),
			"referred_to": v.referred_to.strip(),
			"urgency": v.urgency if v.urgency in ("Routine", "Urgent", "Emergency") else "Routine",
			"referral_date": nowdate(),
			"reason": (v.reason or "").strip() or None,
			"from_date": v.from_date or add_months(nowdate(), -6),
			"to_date": v.to_date or nowdate(),
			"measures": ", ".join(v.measures or []),
			"tests": ", ".join(v.tests or []),
			"include_notes": cint(v.include_notes),
			"include_medications": cint(v.include_medications),
		}
	)
	try:
		from rx_ui import scope

		branch = scope.my_branch()
		erp_branch = frappe.db.get_value("Rx Branch", branch, "erpnext_branch") if branch and frappe.db.exists("DocType", "Rx Branch") else None
		if erp_branch:
			d.branch = erp_branch
	except Exception:  # noqa: BLE001 -- the branch is a nicety
		pass
	d.insert()
	return {"name": d.name, "print_url": f"/api/method/rx_care.ui_api.record_view?referral={frappe.utils.quote(d.name)}"}
