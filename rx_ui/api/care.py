"""Patient care, with Rx Care: refills due (/rx/refills) and recording vitals (/rx/vitals).

Refills due are Rx Care's own (rx_care.medication.due: active medication overdue or due
within the week, only what the person may see), grouped by patient, for the branch they're
working at or all of theirs. Each patient can be called, sold to at the till (POS Next
opens with them chosen: rx_setup's /pos?customer=), given vitals, or opened on their card.

Vitals are saved as Rx Care's Health Check, so its checks apply unchanged: plausible
ranges, both blood pressure numbers, flags worked out on save, confidential tests only by
a pharmacist and with the patient's consent. The check is submitted when the person may,
otherwise saved for a pharmacist.
"""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import cint, flt, nowdate, nowtime

from rx_ui import scope

MED = "Rx Chronic Medication"
CHECK = "Rx Health Check"
VITALS = ("bp_systolic", "bp_diastolic", "pulse", "spo2", "temperature", "height", "weight")


def _care() -> bool:
	return "rx_care" in frappe.get_installed_apps()


def can_refills(user: str | None = None) -> bool:
	return _care() and bool(frappe.has_permission(MED, "read", user=user or frappe.session.user))


def can_vitals(user: str | None = None) -> bool:
	return _care() and bool(frappe.has_permission(CHECK, "create", user=user or frappe.session.user))


def refills_badge(user: str | None = None) -> int:
	from rx_care.ui_api import refills_badge as home_badge

	b = home_badge(user)
	return cint(b.get("count")) if b else 0


# ---- refills due --------------------------------------------------------------------------------
@frappe.whitelist()
def refills(scope_: str = "branch", within: int = 7) -> dict:
	"""Patients with medication overdue or due within `within` days, most overdue first."""
	if not can_refills():
		frappe.throw(_("You can't see refills."), frappe.PermissionError)
	from rx_care.ui_api import refills_due as due

	branch = scope.my_branch() if scope_ == "branch" else None
	rows = due(within=cint(within) or 7, branch=branch)
	people: dict[str, dict] = {}
	for r in rows:
		p = people.setdefault(
			r.patient,
			{"patient": r.patient, "patient_name": r.patient_name or r.patient, "phone": r.phone, "branch": r.branch, "meds": [], "worst": r.days},
		)
		p["worst"] = min(p["worst"], r.days)
		p["meds"].append(
			{
				"name": r.name,
				"medicine": r.medicine,
				"dose": " ".join(x for x in (r.dose, r.frequency) if x) or None,
				"condition": r.condition,
				"days": r.days,
				"next_due": str(r.next_due),
				"last_brand": r.last_brand,
				"brand_changed": bool(r.brand_changed),
				"adherence": flt(r.adherence) if r.adherence is not None else None,
			}
		)
	out = sorted(people.values(), key=lambda p: p["worst"])
	return {
		"branch": branch,
		"branches": len(scope.my_branches() or []) != 1,
		"patients": out,
		"overdue": sum(1 for p in out if p["worst"] < 0),
		"till": _till(),
		"vitals": can_vitals(),
	}


def _till() -> bool:
	"""May open the till (Rx Home's Open POS tile is theirs)."""
	from rx_ui.api.boot import links

	return any(l["key"] == "link/pos" for l in links())


# ---- vitals -------------------------------------------------------------------------------------
@frappe.whitelist()
def vitals_context(patient: str) -> dict:
	"""What the form needs: the patient, the tests they may record, the last check."""
	if not can_vitals():
		frappe.throw(_("You can't record vitals."), frappe.PermissionError)
	frappe.get_doc("Customer", patient).check_permission("read")
	from rx_care.ui_api import is_pharmacist

	c = frappe.db.get_value("Customer", patient, ["name", "customer_name", "gender", "rx_date_of_birth", "rx_allergies", "mobile_no"], as_dict=True)
	pharmacist = is_pharmacist()
	tests = frappe.get_all(
		"Rx Test Type",
		{"enabled": 1},
		["name", "result_type", "unit", "normal_low", "normal_high", "confidential"],
		order_by="display_order asc, name asc",
	)
	last = None
	if frappe.has_permission(CHECK, "read"):
		from rx_care.ui_api import recent_readings

		got = recent_readings(patient, limit=1)
		if got:
			x = got[0]
			last = {"name": x.name, "date": str(x.check_date), "bp": f"{x.bp_systolic}/{x.bp_diastolic}" if x.bp_systolic else None, "bp_flag": x.bp_flag}
	return {
		"patient": c.name,
		"patient_name": c.customer_name,
		"sex": c.gender,
		"date_of_birth": str(c.rx_date_of_birth) if c.rx_date_of_birth else None,
		"allergies": c.rx_allergies,
		"genders": frappe.get_all("Gender", pluck="name", order_by="name"),
		# a confidential test only a pharmacist records
		"tests": [t for t in tests if pharmacist or not t.confidential],
		"pharmacist": pharmacist,
		"last": last,
		"can_submit": bool(frappe.has_permission(CHECK, "submit")),
	}


@frappe.whitelist(methods=["POST"])
def record_vitals(patient: str, values=None, tests=None, note: str | None = None, consent: int = 0, date_of_birth: str | None = None, sex: str | None = None) -> dict:
	"""Save the check (Rx Care's rules apply), submitted when the person may."""
	if not can_vitals():
		frappe.throw(_("You can't record vitals."), frappe.PermissionError)
	values = json.loads(values) if isinstance(values, str) else (values or {})
	tests = json.loads(tests) if isinstance(tests, str) else (tests or [])
	doc = frappe.new_doc(CHECK)
	doc.patient = patient
	doc.check_date = nowdate()
	doc.check_time = nowtime()
	b = scope.my_branch()
	if b and frappe.db.exists("Branch", b):
		doc.branch = b
	for f in VITALS:
		v = values.get(f)
		if v not in (None, ""):
			doc.set(f, flt(v) if f in ("temperature", "height", "weight") else cint(v))
	for t in tests:
		if not t.get("test"):
			continue
		doc.append("tests", {"test": t["test"], "result": t.get("result") or None, "value": t.get("value") if t.get("value") not in ("", None) else None, "comment": t.get("comment") or None})
	doc.note = (note or "").strip() or None
	doc.consent = cint(consent)
	if date_of_birth:
		doc.date_of_birth = date_of_birth
	if sex:
		doc.sex = sex
	doc.insert()
	submitted = False
	if frappe.has_permission(CHECK, "submit", doc=doc):
		doc.submit()
		submitted = True
	flags = {f: doc.get(f) for f in ("bp_flag", "pulse_flag", "spo2_flag", "temperature_flag", "bmi_flag") if doc.get(f)}
	return {
		"name": doc.name,
		"submitted": submitted,
		"bmi": doc.bmi,
		"flags": flags,
		"tests": [{"test": r.test, "result": r.result or (f"{r.value:g} {r.unit or ''}".strip() if r.value is not None else None), "flag": r.flag} for r in doc.tests],
	}
