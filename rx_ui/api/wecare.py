"""WeCare (/rx/wecare), with Rx Care: medication therapy management — patients followed up on
their long-term medicines on a schedule, and short-term courses (malaria, typhoid, an
infection) checked until they've recovered.

queue       the follow-ups due (overdue first) or upcoming, each with what it's for (a
            course check or the regular review), and the patients suggested: those who
            bought a course medicine (Add course / Enrol) and those on several chronic
            medicines or with low days covered (Enrol). Rx Care's own (rx_care.ui_api.
            wecare_queue), for the branch the person is working at or all of theirs.
badge       follow-ups due today or overdue (the sidebar and Home)
enrolment   a patient's WeCare (/rx/wecare/<enrolment>): their long-term conditions and
            schedule, consent, their courses, their follow-ups; pause, end, restart
enrol       a new enrolment or changes to one (/rx/wecare/new?patient=, /rx/wecare/<name>/edit):
            long-term conditions, how often, the next review, consent, who is responsible

Pharmacists only, as in Rx Care.
"""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import cint, date_diff, flt, today

from rx_ui import scope

ENROLMENT, FOLLOW_UP, COURSE, CONDITION = "Rx WeCare Enrolment", "Rx WeCare Follow-up", "Rx WeCare Course", "Rx Condition"
PLAN = "WeCare - My Medication Plan"
SUMMARY = "WeCare - Prescriber Summary"
EDIT = ("follow_up_every", "next_review", "consent", "consent_type", "consent_date", "confidential", "pharmacist", "branch", "note")
SHOWS = ("Due", "Upcoming", "Suggested")
KINDS = ("Long-term", "Courses")


def can_use(user: str | None = None) -> bool:
	if "rx_care" not in frappe.get_installed_apps():
		return False
	from rx_care import ui_api

	return hasattr(ui_api, "wecare_queue") and ui_api.is_pharmacist(user)


def _need() -> None:
	if not can_use():
		frappe.throw(_("WeCare is for pharmacists."), frappe.PermissionError)


def badge(user: str | None = None) -> int:
	from rx_care.ui_api import wecare_badge

	b = wecare_badge(user)
	return cint(b.get("count")) if b else 0


def _s(v):
	return str(v) if v else None


@frappe.whitelist()
def queue(show: str = "Due", kind: str | None = None, scope_: str = "branch") -> dict:
	_need()
	from rx_care.ui_api import wecare_queue

	show = show if show in SHOWS else "Due"
	kind = kind if kind in KINDS else None
	branch = scope.my_branch() if scope_ == "branch" else None
	rows = []
	for r in wecare_queue(show, branch=branch, kind=kind):
		if show == "Suggested":
			course = r.get("kind") == "course"
			rows.append({
				"patient": r.patient, "patient_name": r.patient_name or r.patient, "phone": r.get("phone"), "branch": r.get("branch"),
				"reason": r.get("reason"), "course": course, "enrolment": r.get("enrolment"), "invoice": r.get("invoice"),
				"date": _s(r.get("posting_date")),
			})
		else:
			rows.append({
				"name": r.name, "patient": r.patient, "patient_name": r.patient_name or r.patient, "phone": r.get("phone"), "branch": r.get("branch"),
				"next_follow_up": _s(r.next_follow_up), "days": cint(r.days), "for": r.get("due_for"), "kind": r.get("kind"),
				"last_follow_up": _s(r.last_follow_up), "last_adherence": r.get("last_adherence"), "no_consent": not r.get("consent"),
				"pharmacist": r.get("pharmacist"),
			})
	counts = {show: len(rows)}
	for other in SHOWS:
		if other != show and other != "Upcoming":
			counts[other] = len(wecare_queue(other, branch=branch, kind=kind))
	return {
		"counts": counts,
		"show": show,
		"kind": kind,
		"branch": branch,
		"branches": len(scope.my_branches() or []) != 1,
		"rows": rows,
		"overdue": sum(1 for r in rows if show != "Suggested" and r["days"] < 0),
		"desk": {"queue": "/app/query-report/WeCare Queue", "enrolments": "/app/rx-wecare-enrolment"},
	}


# ---- a patient's WeCare ---------------------------------------------------------------------------


def _desk(doctype: str, name: str) -> str:
	return f"/app/{frappe.scrub(doctype).replace('_', '-')}/{frappe.utils.quote(name)}"


def _print(doctype: str, name: str, fmt: str) -> str:
	return f"/printview?doctype={frappe.utils.quote(doctype)}&name={frappe.utils.quote(name)}&format={frappe.utils.quote(fmt)}&no_letterhead=0"


def _courses(enrolment: str) -> list[dict]:
	out = []
	for c in frappe.get_list(COURSE, {"enrolment": enrolment}, ["name", "condition", "status", "start_date", "end_date", "first_check", "end_check",
			"next_check", "last_check", "outcome_date", "sales_invoice", "referral"], order_by="start_date desc, creation desc", limit_page_length=0):
		meds = frappe.get_all("Rx WeCare Course Medicine", {"parenttype": COURSE, "parent": c.name}, ["medicine", "dose", "frequency", "days"], order_by="idx")
		out.append({**{k: _s(v) if k.endswith(("_date", "_check")) else v for k, v in c.items()},
			"open": c.status == "Active",
			"days_to_check": date_diff(c.next_check, today()) if c.next_check and c.status == "Active" else None,
			"medicines": [{"medicine": m.medicine, "detail": " · ".join(x for x in (m.dose, m.frequency, f"{m.days} days" if m.days else None) if x)} for m in meds]})
	return sorted(out, key=lambda c: (not c["open"],))


def _follow_ups(enrolment: str) -> list[dict]:
	rows = frappe.get_list(FOLLOW_UP, {"enrolment": enrolment, "docstatus": ("<", 2)}, ["name", "docstatus", "follow_up_date", "follow_up_type", "channel",
		"adherence_result", "referral", "pharmacist"], order_by="follow_up_date desc, creation desc", limit_page_length=20)
	names = [r.name for r in rows]
	problems, courses = {}, {}
	if names:
		for p in frappe.get_all("Rx WeCare Problem", {"parenttype": FOLLOW_UP, "parent": ("in", names)}, ["parent", "category"]):
			problems.setdefault(p.parent, []).append(p.category)
		for c in frappe.get_all("Rx WeCare Course Check", {"parenttype": FOLLOW_UP, "parent": ("in", names)}, ["parent", "condition", "outcome"]):
			courses.setdefault(c.parent, []).append(f"{c.condition}: {c.outcome}" if c.outcome else c.condition)
	return [{"name": r.name, "draft": r.docstatus == 0, "date": _s(r.follow_up_date), "type": r.follow_up_type, "channel": r.channel,
		"adherence": r.adherence_result, "referral": r.referral, "problems": problems.get(r.name, []), "courses": courses.get(r.name, []),
		"print": _print(FOLLOW_UP, r.name, PLAN) if r.docstatus == 1 else None} for r in rows]


@frappe.whitelist()
def enrolment(name: str) -> dict:
	_need()
	e = frappe.get_doc(ENROLMENT, name)
	e.check_permission("read")
	phone = frappe.db.get_value("Customer", e.patient, "mobile_no")
	follow_ups = _follow_ups(e.name)
	last = next((f for f in follow_ups if not f["draft"]), None)
	return {
		"name": e.name,
		"patient": e.patient,
		"patient_name": e.patient_name or e.patient,
		"phone": phone,
		"status": e.status,
		"end_reason": e.end_reason,
		"pharmacist": e.pharmacist,
		"pharmacist_name": frappe.utils.get_fullname(e.pharmacist) if e.pharmacist else None,
		"branch": e.branch,
		"conditions": [r.condition for r in e.conditions],
		"follow_up_every": cint(e.follow_up_every),
		"next_review": _s(e.next_review),
		"next_follow_up": _s(e.next_follow_up),
		"days": date_diff(e.next_follow_up, today()) if e.next_follow_up and e.status == "Active" else None,
		"course_only": cint(e.course_only),
		"consent": cint(e.consent),
		"consent_type": e.consent_type,
		"consent_date": _s(e.consent_date),
		"confidential": cint(e.confidential),
		"note": e.note,
		"last_follow_up": _s(e.last_follow_up),
		"last_adherence": last["adherence"] if last else None,
		"draft": next((f["name"] for f in follow_ups if f["draft"]), None),
		"courses": _courses(e.name),
		"follow_ups": follow_ups,
		"print": {"plan": last["print"], "summary": _print(FOLLOW_UP, last["name"], SUMMARY)} if last else None,
		"editable": bool(frappe.has_permission(ENROLMENT, "write", doc=e)),
		"desk": _desk(ENROLMENT, e.name),
	}


def _long_term() -> list[str]:
	from rx_care.ui_api import is_pharmacist

	f = {"kind": ("!=", "Short-term")}
	if not is_pharmacist():
		f["confidential"] = 0
	return frappe.get_all(CONDITION, f, pluck="name", order_by="name")


@frappe.whitelist()
def enrol_context(patient: str | None = None, name: str | None = None) -> dict:
	"""The enrolment form: a new one for the patient (or where they're enrolled already), or
	an enrolment's values to change."""
	_need()
	out = {"conditions": _long_term(), "consent_types": ["Verbal", "Written"]}
	if name:
		e = frappe.get_doc(ENROLMENT, name)
		e.check_permission("write")
		return {**out, "name": e.name, "patient": e.patient, "patient_name": e.patient_name,
			"values": {**{k: _s(e.get(k)) if k in ("next_review", "consent_date") else e.get(k) for k in EDIT}, "conditions": [r.condition for r in e.conditions]}}
	values = {"follow_up_every": 30, "next_review": today(), "consent": 0, "consent_type": None, "consent_date": today(), "confidential": 0,
		"pharmacist": frappe.session.user, "branch": scope.my_branch(), "note": None, "conditions": []}
	if patient:
		frappe.get_doc("Customer", patient).check_permission("read")
		existing = frappe.get_all(ENROLMENT, {"patient": patient, "status": ("in", ("Active", "Paused"))}, pluck="name", limit=1)
		return {**out, "name": None, "patient": patient, "patient_name": frappe.db.get_value("Customer", patient, "customer_name"),
			"enrolled": existing[0] if existing else None, "values": values}
	return {**out, "name": None, "patient": None, "values": values}


@frappe.whitelist(methods=["POST"])
def enrol(values, patient: str | None = None, name: str | None = None) -> dict:
	_need()
	v = frappe._dict(json.loads(values) if isinstance(values, str) else values)
	if name:
		e = frappe.get_doc(ENROLMENT, name)
		e.check_permission("write")
	else:
		if not patient or not frappe.db.exists("Customer", patient):
			frappe.throw(_("Choose the patient."))
		e = frappe.new_doc(ENROLMENT)
		e.patient = patient
		e.patient_name = frappe.db.get_value("Customer", patient, "customer_name")
		e.status = "Active"
	for k in EDIT:
		if k in v:
			e.set(k, v.get(k) if v.get(k) != "" else None)
	if not cint(e.consent):
		e.consent_type = None
	if "conditions" in v:
		e.set("conditions", [{"condition": c} for c in dict.fromkeys(v.conditions or []) if c])
	if e.branch and not frappe.db.exists("Branch", e.branch):
		e.branch = None
	e.save() if not e.is_new() else e.insert()
	return enrolment(e.name)


@frappe.whitelist(methods=["POST"])
def set_status(name: str, status: str, reason: str | None = None) -> dict:
	"""Pause (no follow-ups due), end (with why) or restart an enrolment."""
	_need()
	if status not in ("Active", "Paused", "Ended"):
		frappe.throw(_("Unknown status {0}").format(status))
	e = frappe.get_doc(ENROLMENT, name)
	e.check_permission("write")
	e.status = status
	e.end_reason = (reason or "").strip() or None if status == "Ended" else None
	if status == "Ended" and not e.end_reason:
		frappe.throw(_("Say why WeCare is ending for this patient."))
	e.save()
	return enrolment(name)
