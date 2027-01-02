"""WeCare (/rx/wecare), with Rx Care: medication therapy management — patients followed up on
their long-term medicines on a schedule, and short-term courses (malaria, typhoid, an
infection) checked until they've recovered.

queue       the follow-ups due (overdue first) or upcoming, each with what it's for (a
            course check or the regular review), and the patients suggested: those who
            bought a course medicine (Add course / Enrol) and those on several chronic
            medicines or with low days covered (Enrol). Rx Care's own (rx_care.ui_api.
            wecare_queue), for the branch the person is working at or all of theirs.
badge       follow-ups due today or overdue (the sidebar and Home)

Pharmacists only, as in Rx Care.
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import cint

from rx_ui import scope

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
