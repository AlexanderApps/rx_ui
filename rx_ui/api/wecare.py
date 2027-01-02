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
follow_up   a follow-up (/rx/wecare/follow-up/new?enrolment=, /rx/wecare/follow-up/<name>): opens
            filled in (Rx Care's), saved as a draft or submitted; then Report ADR (the /rx/adr
            form, filled in) and Refer (a referral, the courses not better referred)
course      a short-term course (/rx/wecare/course/new?enrolment=&invoice=, /rx/wecare/course/<name>):
            the condition, medicines and days, the start and the checks, filled in from a sale
            of a course medicine; closed as lost to follow-up here (other outcomes come from
            a follow-up)
start       where a course for a patient goes: their enrolment, or enrol first
card        the customer card's WeCare: status, next follow-up, open courses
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

	rows = frappe.get_all(CONDITION, {} if is_pharmacist() else {"confidential": 0}, ["name", "kind"], order_by="name")
	return [r.name for r in rows if (r.kind or "Long-term") != "Short-term"]  # a condition not yet given a kind is long-term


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


# ---- a follow-up ------------------------------------------------------------------------------------

TABLES = {
	"medications": ("medicine", "item", "source", "dose", "frequency", "taking", "adherence", "issue", "chronic_medication", "course"),
	"courses": ("course", "condition", "check", "finished", "doses_missed", "symptoms", "side_effects", "adherence", "outcome", "check_again"),
	"problems": ("category", "medicine", "item", "details", "severity", "adr_report"),
	"interventions": ("intervention", "addressed_to", "detail", "outcome", "from_follow_up"),
}
HEAD = ("follow_up_type", "follow_up_date", "channel", "missed_doses", "missed_reason", "adherence_result", "plan", "next_follow_up")
OPTIONS = {
	"types": (FOLLOW_UP, "follow_up_type"),
	"channels": (FOLLOW_UP, "channel"),
	"missed_reasons": (FOLLOW_UP, "missed_reason"),
	"results": (FOLLOW_UP, "adherence_result"),
	"sources": ("Rx WeCare Medication", "source"),
	"taking": ("Rx WeCare Medication", "taking"),
	"categories": ("Rx WeCare Problem", "category"),
	"severities": ("Rx WeCare Problem", "severity"),
	"interventions": ("Rx WeCare Intervention", "intervention"),
	"addressed_to": ("Rx WeCare Intervention", "addressed_to"),
	"outcomes": ("Rx WeCare Intervention", "outcome"),
	"finished": ("Rx WeCare Course Check", "finished"),
	"symptoms": ("Rx WeCare Course Check", "symptoms"),
}


def _options() -> dict:
	out = {}
	for k, (dt, f) in OPTIONS.items():
		df = frappe.get_meta(dt).get_field(f)
		out[k] = [o for o in (df.options or "").split("\n") if o] if df else []
	return out


def _row(r, fields) -> dict:
	return {"name": r.get("name") if not str(r.get("name") or "").startswith("new-") else None,
		**{f: _s(r.get(f)) if f == "check_again" else r.get(f) for f in fields}}


def _shape(d, ref: str | None = None) -> dict:
	"""A follow-up (saved or not) as the screen reads it."""
	e = frappe.db.get_value(ENROLMENT, d.enrolment, ["name", "patient", "patient_name", "course_only", "status", "consent"], as_dict=True)
	submitted = d.docstatus == 1
	return {
		"name": None if d.is_new() else d.name,
		"docstatus": d.docstatus,
		"enrolment": d.enrolment,
		"enrolment_status": e.status,
		"patient": d.patient,
		"patient_name": d.patient_name or e.patient_name,
		"phone": frappe.db.get_value("Customer", d.patient, "mobile_no"),
		"course_only": cint(e.course_only),
		"consent": cint(e.consent),
		"refill_adherence": flt(d.refill_adherence) if d.refill_adherence is not None else None,
		"values": {f: _s(d.get(f)) if f in ("follow_up_date", "next_follow_up") else d.get(f) for f in HEAD},
		**{t: [_row(r, fields) for r in d.get(t) or []] for t, fields in TABLES.items()},
		"referral": d.referral,
		"referral_print": f"/api/method/rx_care.ui_api.record_view?referral={frappe.utils.quote(d.referral)}" if d.referral else None,
		"print": {"plan": _print(FOLLOW_UP, d.name, PLAN), "summary": _print(FOLLOW_UP, d.name, SUMMARY)} if submitted else None,
		"editable": d.docstatus == 0,
		"desk": _desk(FOLLOW_UP, d.name) if not d.is_new() else f"/app/rx-wecare-enrolment/{frappe.utils.quote(d.enrolment)}",
		"options": _options(),
		"adr": ref,
	}


@frappe.whitelist()
def follow_up(name: str | None = None, enrolment: str | None = None) -> dict:
	"""A follow-up to fill in: its own, the enrolment's draft if one is waiting, or a new one
	filled in from the patient's medicines and courses (not saved until it is)."""
	_need()
	if name:
		d = frappe.get_doc(FOLLOW_UP, name)
		d.check_permission("read")
		return _shape(d)
	if not enrolment:
		frappe.throw(_("Which patient's WeCare?"))
	draft = frappe.get_all(FOLLOW_UP, {"enrolment": enrolment, "docstatus": 0}, pluck="name", order_by="creation desc", limit=1)
	if draft:
		return follow_up(draft[0])
	from rx_care.ui_api import wecare_new_follow_up

	d = frappe.get_doc(wecare_new_follow_up(enrolment))
	return _shape(d)


@frappe.whitelist(methods=["POST"])
def save_follow_up(data, name: str | None = None, enrolment: str | None = None, submit: int = 0) -> dict:
	"""Save the follow-up as typed (a draft), and submit it when asked."""
	_need()
	v = frappe._dict(json.loads(data) if isinstance(data, str) else data)
	if name:
		d = frappe.get_doc(FOLLOW_UP, name)
		d.check_permission("write")
		if d.docstatus != 0:
			frappe.throw(_("{0} is already submitted.").format(name))
	else:
		if not enrolment:
			frappe.throw(_("Which patient's WeCare?"))
		e = frappe.get_doc(ENROLMENT, enrolment)
		e.check_permission("read")
		d = frappe.new_doc(FOLLOW_UP)
		d.update({"enrolment": e.name, "patient": e.patient, "patient_name": e.patient_name, "branch": e.branch})
	for f in HEAD:
		if f in (v.get("values") or {}):
			x = v["values"][f]
			d.set(f, x if x not in ("",) else None)
	for t, fields in TABLES.items():
		if t in v:
			d.set(t, [{f: (r.get(f) if r.get(f) not in ("",) else None) for f in fields} for r in v[t] or [] if any(r.get(f) for f in fields)])
	d.save() if not d.is_new() else d.insert()
	if cint(submit):
		d.submit()
	return _shape(d)


@frappe.whitelist()
def suggestion(refill=None, missed=None, courses=None, course_only: int = 0) -> str | None:
	_need()
	from rx_care.ui_api import wecare_suggestion

	return wecare_suggestion(refill, missed, courses, course_only)


@frappe.whitelist(methods=["POST"])
def report_adr(follow_up: str, problem: str) -> dict:
	"""An ADR report (draft) for a reaction found at the follow-up, opened in /rx/adr."""
	_need()
	from rx_care.ui_api import wecare_make_adr

	return {"name": wecare_make_adr(follow_up, problem)}


@frappe.whitelist(methods=["POST"])
def refer(follow_up: str, referred_to: str, urgency: str = "Routine", reason: str | None = None) -> dict:
	"""A referral from the follow-up (its problems the reason, the patient's medicines with it);
	courses not better are referred."""
	_need()
	from rx_care.ui_api import wecare_make_referral

	wecare_make_referral(follow_up, referred_to, urgency, reason)
	return globals()["follow_up"](follow_up)


# ---- a course ------------------------------------------------------------------------------------------

COURSE_EDIT = ("condition", "start_date", "first_check", "end_check", "outcome_note")
MED_FIELDS = ("item", "medicine", "dose", "frequency", "days", "qty")


def _short_term() -> list[dict]:
	return frappe.get_all(CONDITION, {"kind": "Short-term"}, ["name", "usual_days", "first_check_day", "end_check_after"], order_by="name")


def _course(d) -> dict:
	e = frappe.db.get_value(ENROLMENT, d.enrolment, ["patient", "patient_name", "status"], as_dict=True)
	return {
		"name": None if d.is_new() else d.name,
		"enrolment": d.enrolment,
		"patient": e.patient,
		"patient_name": e.patient_name,
		"enrolment_status": e.status,
		"status": d.status,
		"values": {k: _s(d.get(k)) if k.endswith(("_date", "_check")) else d.get(k) for k in COURSE_EDIT},
		"medicines": [{f: m.get(f) for f in MED_FIELDS} for m in d.medicines],
		"end_date": _s(d.end_date),
		"next_check": _s(d.next_check),
		"last_check": _s(d.last_check),
		"outcome_date": _s(d.outcome_date),
		"sales_invoice": d.sales_invoice,
		"referral": d.referral,
		"closed_by": d.closed_by,
		"conditions": _short_term(),
		"editable": d.status == "Active",
		"desk": _desk(COURSE, d.name) if not d.is_new() else f"/app/rx-wecare-course/new",
	}


@frappe.whitelist()
def course(name: str | None = None, enrolment: str | None = None, invoice: str | None = None) -> dict:
	_need()
	if name:
		d = frappe.get_doc(COURSE, name)
		d.check_permission("read")
		return _course(d)
	if not enrolment:
		frappe.throw(_("Which patient's WeCare?"))
	from rx_care.ui_api import wecare_new_course

	return _course(frappe.get_doc(wecare_new_course(enrolment, invoice or None)))


@frappe.whitelist(methods=["POST"])
def save_course(data, name: str | None = None, enrolment: str | None = None) -> dict:
	"""Save the course (the enrolment opens again for it if WeCare had ended)."""
	_need()
	v = frappe._dict(json.loads(data) if isinstance(data, str) else data)
	if name:
		d = frappe.get_doc(COURSE, name)
		d.check_permission("write")
	else:
		e = frappe.get_doc(ENROLMENT, enrolment)
		e.check_permission("read")
		d = frappe.new_doc(COURSE)
		d.enrolment = e.name
		if v.get("sales_invoice") and frappe.db.exists("Sales Invoice", v.sales_invoice):
			d.sales_invoice = v.sales_invoice
	for k in COURSE_EDIT:
		if k in (v.get("values") or {}):
			d.set(k, v["values"][k] or None)
	if "medicines" in v:
		d.set("medicines", [{f: m.get(f) or None for f in MED_FIELDS} for m in v.medicines or [] if (m.get("medicine") or "").strip()])
	if not d.medicines:
		frappe.throw(_("Add the course's medicines."))
	d.save() if not d.is_new() else d.insert()
	return _course(d)


@frappe.whitelist(methods=["POST"])
def lost_course(name: str, note: str | None = None) -> dict:
	"""Nobody could reach the patient: the course closes as lost to follow-up."""
	_need()
	d = frappe.get_doc(COURSE, name)
	d.check_permission("write")
	d.status = "Lost to follow-up"
	d.outcome_note = (note or "").strip() or d.outcome_note
	d.save()
	return _course(d)


@frappe.whitelist()
def start(patient: str, invoice: str | None = None) -> dict:
	"""Where a course for the patient goes: {enrolment, invoice} (their latest sale of a course
	medicine with no course yet when none is given), or no enrolment yet: enrol first."""
	_need()
	from rx_care.ui_api import wecare_start_course

	r = wecare_start_course(patient, invoice or None)
	return {"enrolment": r.get("enrolment"), "invoice": (r.get("course") or {}).get("sales_invoice") or r.get("sales_invoice") or invoice}


def card(patient: str) -> dict | None:
	"""The customer card's WeCare: their enrolment (active, paused or the latest ended), the next
	follow-up and the open courses. None when the person can't use WeCare."""
	try:
		if not can_use():
			return None
	except Exception:  # noqa: BLE001
		return None
	e = frappe.get_all(ENROLMENT, {"patient": patient, "status": ("in", ("Active", "Paused"))}, ["name", "status", "next_follow_up"], limit=1) or frappe.get_all(
		ENROLMENT, {"patient": patient}, ["name", "status", "next_follow_up"], order_by="creation desc", limit=1
	)
	if not e:
		return {"name": None}
	e = e[0]
	courses = frappe.get_all(COURSE, {"enrolment": e.name, "status": "Active"}, ["name", "condition", "end_date", "next_check"], order_by="start_date")
	return {
		"name": e.name,
		"status": e.status,
		"next_follow_up": _s(e.next_follow_up),
		"days": date_diff(e.next_follow_up, today()) if e.next_follow_up and e.status == "Active" else None,
		"courses": [{"name": c.name, "condition": c.condition, "end_date": _s(c.end_date), "next_check": _s(c.next_check)} for c in courses],
	}
