"""The Calendar (/rx/calendar): what's due on which day, and events people schedule.

Three kinds, in one list for the visible dates:
  request   customer requests still open (Open, Ready, Partly Fulfilled) on their needed-by
            date, at the person's branches (rx_stock). Opens the request.
  refill    active chronic medication on its next refill date, as Rx Care lets the person
            see it (rx_care.ui_api.refills_due). Opens the medication.
  event     Frappe Events: the person's own and everyone's Public ones, repeats laid out
            (frappe's own get_events), less other branches' (rx_setup.ui_api.events.visible).
            Made, moved and deleted here, for Everyone (Public), My branch (Public with a
            branch: rx_setup's Event Branch, held by rx_setup) or Just me (Private). Whoever made
            an event changes it; a System Manager any.

A request's or a refill's date belongs to its record: the calendar shows it, it doesn't move it.
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import cint, date_diff, get_datetime, getdate, nowdate

# the calendar's colours (frappe-ui) and the hex an Event keeps for each
COLOURS = {
	"blue": "#3B82F6",
	"green": "#22C55E",
	"amber": "#F59E0B",
	"orange": "#F97316",
	"violet": "#8B5CF6",
	"pink": "#EC4899",
	"cyan": "#06B6D4",
}
HEX = {v.lower(): k for k, v in COLOURS.items()}
MAX_DAYS = 100  # the Agenda: three months; a month view is six weeks


def _colour(hex_: str | None) -> str:
	return HEX.get((hex_ or "").lower(), "blue")


def _range(start: str, end: str):
	a, b = getdate(start), getdate(end)
	if b < a or date_diff(b, a) > MAX_DAYS:
		frappe.throw(_("Pick at most {0} days.").format(MAX_DAYS))
	return a, b


def _requests_on() -> bool:
	from rx_ui.api import customer_requests

	return customer_requests.can_use()


def _refills_on() -> bool:
	from rx_ui.api import care

	return care.can_refills()


@frappe.whitelist()
def get(start: str, end: str) -> dict:
	"""Everything on the calendar from `start` to `end` (dates, inclusive)."""
	a, b = _range(start, end)
	out: list[dict] = []
	kinds = []
	if _requests_on():
		kinds.append("request")
		out += _requests(a, b)
	if _refills_on():
		kinds.append("refill")
		out += _refills(a, b)
	kinds.append("event")
	out += _events(a, b)
	return {"items": out, "kinds": kinds, "today": nowdate(), "can_add": bool(frappe.has_permission("Event", "create")), **_branches()}


def _branches() -> dict:
	"""The branches an event can be for (the person's own) and the one they're working at."""
	from rx_ui import scope

	if not _branch_field():
		return {"branches": [], "my_branch": None}
	mine = scope.my_branches()
	if mine is None:
		mine = frappe.get_all("Rx Branch", pluck="name", order_by="name")
	here = scope.my_branch()
	return {"branches": mine, "my_branch": here if here in mine else (mine[0] if mine else None)}


def _branch_field() -> str | None:
	"""Event's Branch (rx_setup.ui_api.events), when rx_setup has it."""
	try:
		from rx_setup.ui_api.events import BRANCH_FIELD
	except ImportError:
		return None
	return BRANCH_FIELD if frappe.get_meta("Event").has_field(BRANCH_FIELD) else None


def _requests(a, b) -> list[dict]:
	from rx_ui import scope
	from rx_ui.api.customer_requests import OPEN, REQ

	f = {"status": ("in", OPEN), "needed_by": ("between", (a, b))}
	mine = scope.my_branches()  # None: every branch
	if mine is not None:
		f["branch"] = ("in", mine)
	rows = frappe.get_all(REQ, filters=f, fields=["name", "customer_name", "branch", "needed_by", "status"], order_by="needed_by", limit=500)
	late = getdate(nowdate())
	return [
		{
			"kind": "request",
			"id": f"request:{r.name}",
			"name": r.name,
			"title": _("Request: {0}").format(r.customer_name or r.name),
			"date": str(r.needed_by),
			"all_day": 1,
			"colour": "orange" if getdate(r.needed_by) < late else "amber",
			"late": getdate(r.needed_by) < late,
			"status": r.status,
			"branch": r.branch,
			"to": f"/requests/{r.name}",
		}
		for r in rows
	]


def _refills(a, b) -> list[dict]:
	from rx_care.ui_api import refills_due

	t = getdate(nowdate())
	rows = refills_due(within=max(0, date_diff(b, t)), branch=None)
	out = []
	for r in rows:
		d = getdate(r.next_due)
		if d < a or d > b:
			continue
		out.append(
			{
				"kind": "refill",
				"id": f"refill:{r.name}",
				"name": r.name,
				"title": _("Refill: {0} – {1}").format(r.patient_name or r.patient, r.medicine or r.item_name or r.item),
				"date": str(d),
				"all_day": 1,
				"colour": "orange" if d < t else "violet",
				"late": d < t,
				"patient": r.patient,
				"branch": r.branch,
				"to": f"/medication/{r.name}",
			}
		)
	return out


def _events(a, b) -> list[dict]:
	from frappe.desk.doctype.event.event import get_events

	me = frappe.session.user
	boss = "System Manager" in frappe.get_roles()
	rows = get_events(a, b)
	field = _branch_field()
	where = {}
	if field and rows:
		from rx_setup.ui_api.events import visible

		rows = visible(rows)
		where = dict(frappe.get_all("Event", {"name": ("in", list({e.name for e in rows}))}, ["name", field], as_list=True))
	out = []
	for e in rows:
		s = get_datetime(e.starts_on)
		f = get_datetime(e.ends_on) if e.ends_on else s
		out.append(
			{
				"kind": "event",
				"id": f"event:{e.name}:{s.isoformat()}",  # a repeat shows more than once
				"name": e.name,
				"title": e.subject,
				"date": str(s.date()),
				"to_date": str(f.date()),
				"from_time": s.strftime("%H:%M"),
				"to_time": f.strftime("%H:%M"),
				"all_day": cint(e.all_day),
				"colour": _colour(e.color),
				"everyone": e.event_type == "Public",
				"branch": where.get(e.name) if e.event_type == "Public" else None,
				"repeats": cint(e.repeat_this_event),
				"description": e.description,
				"mine": e.owner == me,
				"can_edit": e.owner == me or boss,
			}
		)
	return out


# ---- events people schedule -----------------------------------------------------------------
def _editable(name: str):
	doc = frappe.get_doc("Event", name)
	if doc.owner != frappe.session.user and "System Manager" not in frappe.get_roles():
		frappe.throw(_("Only whoever made this event can change it."), frappe.PermissionError)
	return doc


@frappe.whitelist()
def event(name: str) -> dict:
	doc = frappe.get_doc("Event", name)
	doc.check_permission("read")
	s, f = get_datetime(doc.starts_on), get_datetime(doc.ends_on) if doc.ends_on else None
	return {
		"name": doc.name,
		"subject": doc.subject,
		"date": str(s.date()),
		"to_date": str(f.date()) if f else str(s.date()),
		"from_time": s.strftime("%H:%M"),
		"to_time": f.strftime("%H:%M") if f else "",
		"all_day": cint(doc.all_day),
		"everyone": doc.event_type == "Public",
		"branch": doc.get(_branch_field()) if _branch_field() and doc.event_type == "Public" else None,
		"colour": _colour(doc.color),
		"description": frappe.utils.strip_html(doc.description or "").strip(),
		"repeats": cint(doc.repeat_this_event),
		"can_edit": doc.owner == frappe.session.user or "System Manager" in frappe.get_roles(),
		"desk_url": f"/app/event/{doc.name}",
	}


def _when(v: dict) -> tuple[str, str | None]:
	d = v.get("date")
	if not d:
		frappe.throw(_("Pick a day."))
	to = v.get("to_date") or d
	if getdate(to) < getdate(d):
		frappe.throw(_("The event can't end before it starts."))
	if cint(v.get("all_day")):
		return f"{d} 00:00:00", f"{to} 23:59:59"
	a, b = (v.get("from_time") or "09:00"), (v.get("to_time") or "")
	start = get_datetime(f"{d} {a}")
	end = get_datetime(f"{to} {b}") if b else None
	if end and end <= start:
		frappe.throw(_("The event can't end before it starts."))
	return str(start), str(end) if end else None


@frappe.whitelist(methods=["POST"])
def save_event(values) -> dict:
	"""Make an event (no name) or change one: subject, day(s), times or all day, who sees it
	(who: everyone, branch (+ branch) or me), colour, a note."""
	v = frappe.parse_json(values)
	subject = (v.get("subject") or "").strip()
	if not subject:
		frappe.throw(_("What is it? Give the event a title."))
	starts, ends = _when(v)
	who = v.get("who") or ("everyone" if cint(v.get("everyone", 1)) else "me")
	field = _branch_field()
	branch = None
	if who == "branch":
		if not field:
			frappe.throw(_("Events for one branch need RxPharm Setup's Event Branch: run bench migrate."))
		branch = v.get("branch") or _branches()["my_branch"]
		if not branch:
			frappe.throw(_("Pick the branch."))
	doc = _editable(v["name"]) if v.get("name") else frappe.new_doc("Event")
	doc.update(
		{
			"subject": subject,
			"starts_on": starts,
			"ends_on": ends,
			"all_day": cint(v.get("all_day")),
			"event_type": "Private" if who == "me" else "Public",
			"color": COLOURS.get(v.get("colour") or "blue", COLOURS["blue"]),
			"description": v.get("description") or None,
		}
	)
	if field:
		doc.set(field, branch)  # rx_setup checks it's one of the maker's
	doc.save()
	return {"name": doc.name}


@frappe.whitelist(methods=["POST"])
def move_event(name: str, date: str, to_date: str | None = None, from_time: str | None = None, to_time: str | None = None) -> dict:
	"""A drag on the calendar: the event's new day(s) and, for a timed one, its new times."""
	doc = _editable(name)
	if cint(doc.repeat_this_event):
		frappe.throw(_("This event repeats: change it from its details instead."))
	v = {"date": date, "to_date": to_date or date, "all_day": doc.all_day, "from_time": from_time, "to_time": to_time}
	if not cint(doc.all_day) and not from_time:  # moved between days in the month view: keep its times
		s = get_datetime(doc.starts_on)
		f = get_datetime(doc.ends_on) if doc.ends_on else None
		v["from_time"], v["to_time"] = s.strftime("%H:%M"), f.strftime("%H:%M") if f else None
	doc.starts_on, doc.ends_on = _when(v)
	doc.save()
	return {"name": doc.name}


@frappe.whitelist(methods=["POST"])
def delete_event(name: str) -> None:
	_editable(name)
	frappe.delete_doc("Event", name, ignore_permissions=True)
