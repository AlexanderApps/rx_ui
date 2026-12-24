"""Staff (/rx/staff), on rx_setup's Rx Staff: who works here, their role, their branches.

List        the staff this person may manage (rx_setup's rules: managers all; an Rx Setup User
            the staff of their own branches, never themselves or a privileged role), with role,
            other roles, branches, signed in or not yet, on or off; search, by branch
Add, change name, mobile, role and other roles, branches (or all), credit sales, vitals, sales
            team (home branch, commission); on save, rx_setup's apply for that one person makes
            or updates their login, roles, branch access and tills (in the background)
Turn off / on  rx_setup's set_staff_enabled, then apply: they can't sign in, nothing is deleted
First sign-in  a link to set their own password, sent by email when the site can send it, or
            shown to copy and pass on; only for someone who has never signed in, so nobody can
            take over a colleague's account. rx_ui never sees or shows a password (the
            passwords rx_setup makes for new logins stay with rx_setup).
"""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import cint, flt

STAFF = "Rx Staff"
TEMPLATE = "Rx Role Template"
FIELDS = ("full_name", "mobile", "role", "all_branches", "credit_sales", "vitals", "sales_team", "home_branch", "commission_rate")
CHECKS = ("all_branches", "credit_sales", "vitals", "sales_team", "create_employee")
# an ERPNext Employee for the person (Rx Setup makes it when it applies them, linked to their user)
EMPLOYEE = ("create_employee", "gender", "date_of_birth", "date_of_joining")
PAGE = 100


def _on() -> bool:
	return "rx_setup" in frappe.get_installed_apps() and bool(frappe.db.exists("DocType", STAFF))


def can_use(user: str | None = None) -> bool:
	if not _on():
		return False
	from rx_setup.ui_api.setup_user import is_setup_user

	return is_setup_user(user)


def _need() -> None:
	if not can_use():
		frappe.throw(_("Staff are managed by the owner and branch managers."), frappe.PermissionError)


def _options() -> dict:
	from rx_setup.ui_api.setup_user import form_options

	o = form_options()
	blocked = set(o["blocked_templates"])
	tpl = frappe.get_all(TEMPLATE, fields=["name", "needs_branch", "sells", "manager_pos"], order_by="name")
	branches = frappe.get_all("Rx Branch", {"status": ("!=", "Closed")}, pluck="name", order_by="name")
	if o["branches"] is not None:
		branches = [b for b in branches if b in set(o["branches"])]
	return {
		"templates": [{"value": t.name, "label": t.name, "needs_branch": cint(t.needs_branch), "sells": cint(t.sells)} for t in tpl if t.name not in blocked],
		"branches": branches,
		"all_branches_ok": o["branches"] is None,
		"genders": frappe.get_all("Gender", pluck="name", order_by="name"),
	}


@frappe.whitelist()
def overview(txt: str | None = None, branch: str | None = None, show: str | None = None) -> dict:
	_need()
	filters = {}
	if show == "on":
		filters["enabled"] = 1
	elif show == "off":
		filters["enabled"] = 0
	or_filters = None
	if txt and txt.strip():
		t = f"%{txt.strip()}%"
		or_filters = [["full_name", "like", t], ["email", "like", t], ["mobile", "like", t]]
	rows = frappe.get_list(STAFF, filters=filters, or_filters=or_filters, fields=["name", "email", "user", "enabled", "employee", *FIELDS, *EMPLOYEE], order_by="enabled desc, full_name asc", limit_page_length=PAGE + 1)
	names = [r.name for r in rows]
	branches, extra = {}, {}
	if names:
		for p, b in frappe.db.sql("select parent, branch from `tabRx Staff Branch` where parenttype = %s and parent in %s order by idx", (STAFF, tuple(names))):
			branches.setdefault(p, []).append(b)
		for p, t in frappe.db.sql("select parent, role_template from `tabRx Staff Role` where parenttype = %s and parent in %s order by idx", (STAFF, tuple(names))):
			extra.setdefault(p, []).append(t)
	users = [r.user for r in rows if r.user]
	logins = {u.name: u for u in frappe.get_all("User", {"name": ("in", users)}, ["name", "enabled", "last_login", "last_active"])} if users else {}
	out = []
	for r in rows:
		b = branches.get(r.name, [])
		if branch and not r.all_branches and branch not in b:
			continue
		u = logins.get(r.user)
		out.append(
			{
				**{f: r.get(f) for f in ("name", "email", "full_name", "mobile", "role", "user", "home_branch")},
				"enabled": cint(r.enabled),
				"all_branches": cint(r.all_branches),
				"branches": b,
				"additional_roles": extra.get(r.name, []),
				"credit_sales": cint(r.credit_sales),
				"vitals": cint(r.vitals),
				"sales_team": cint(r.sales_team),
				"commission_rate": flt(r.commission_rate),
				"create_employee": cint(r.create_employee),
				"gender": r.gender,
				"date_of_birth": str(r.date_of_birth) if r.date_of_birth else None,
				"date_of_joining": str(r.date_of_joining) if r.date_of_joining else None,
				"employee": r.employee,
				"ready": bool(u),
				"signed_in": bool(u and (u.last_login or u.last_active)),
				"last_active": (u.last_active or u.last_login) if u else None,
			}
		)
	return {"rows": out[:PAGE], "more": len(rows) > PAGE, **_options(), "me": frappe.session.user, "can_email": _can_email()}


def _can_email() -> bool:
	return bool(frappe.db.exists("Email Account", {"enable_outgoing": 1, "default_outgoing": 1}))


@frappe.whitelist(methods=["POST"])
def save(values, name: str | None = None) -> dict:
	"""Add or change a staff member (rx_setup checks who may give what), then apply that one person."""
	_need()
	v = json.loads(values) if isinstance(values, str) else (values or {})
	if name:
		from rx_setup.ui_api.setup_user import staff_allowed

		staff_allowed(name)  # a clear reason: their own record, a privileged role, not their branch
		doc = frappe.get_doc(STAFF, name)
		doc.check_permission("write")
	else:
		email = (v.get("email") or "").strip().lower()
		if not email or "@" not in email:
			frappe.throw(_("Give their email: it's how they sign in."))
		if frappe.db.exists(STAFF, email):
			frappe.throw(_("{0} is already on the staff.").format(email))
		doc = frappe.new_doc(STAFF)
		doc.email = email
		doc.enabled = 1
	for f in (*FIELDS, *EMPLOYEE):
		if f not in v:
			continue
		if f in CHECKS:
			doc.set(f, cint(v[f]))
		elif f == "commission_rate":
			doc.commission_rate = flt(v[f])
		else:
			doc.set(f, (v[f] or "").strip() or None)
	if "additional_roles" in v:
		doc.set("additional_roles", [{"role_template": t} for t in dict.fromkeys(v["additional_roles"] or []) if t and t != doc.role])
	if "branches" in v:
		doc.set("branches", [] if doc.all_branches else [{"branch": b} for b in dict.fromkeys(v["branches"] or []) if b])
	if not doc.full_name:
		frappe.throw(_("Give their name."))
	if not doc.role:
		frappe.throw(_("Choose their role."))
	if doc.create_employee and not doc.employee and not (doc.gender and doc.date_of_birth and doc.date_of_joining):
		frappe.throw(_("For an employee record give their gender, date of birth and joining date."))
	doc.save()
	return {"name": doc.name, "applying": _apply(doc.name)}


def _apply(name: str) -> bool:
	try:
		from rx_setup.ui_api import api as setup_api

		setup_api.apply(staff=name)
		return True
	except Exception:  # noqa: BLE001 -- saved; their login follows at the next apply
		frappe.clear_messages()
		frappe.log_error(title="RxPharm Plus: apply staff")
		return False


@frappe.whitelist(methods=["POST"])
def set_enabled(name: str, enabled: int) -> dict:
	"""Turn someone off (they can't sign in; nothing is deleted) or back on."""
	_need()
	from rx_setup.ui_api import api as setup_api

	setup_api.set_staff_enabled(name, cint(enabled))  # checks this person may manage them
	return {"name": name, "enabled": cint(enabled), "applying": _apply(name)}


@frappe.whitelist(methods=["POST"])
def sign_in_link(name: str, send: int = 0) -> dict:
	"""A link to set their own password, for someone who has never signed in: emailed, or
	returned to pass on. Their login must exist (made by apply)."""
	_need()
	from rx_setup.ui_api.setup_user import staff_allowed

	staff_allowed(name)
	user = frappe.db.get_value(STAFF, name, "user")
	if not user or not frappe.db.exists("User", user):
		frappe.throw(_("Their login is still being set up. Try again in a minute."))
	u = frappe.get_doc("User", user)
	if not u.enabled:
		frappe.throw(_("They're turned off."))
	if u.last_login or u.last_active:
		frappe.throw(_("They've signed in before. If they forgot their password, they use Forgot password on the sign-in page."))
	if cint(send):
		if not _can_email():
			frappe.throw(_("This site can't send email yet. Copy the link instead."))
		u.send_welcome_mail_to_user()
		return {"sent": True, "email": u.email}
	return {"link": u._reset_password()}
