"""My account (/rx: Me, and the account menu): the signed-in person's own name and phone.

Regular staff can't read or write User records through the desk's general calls, so these
two do it for the person themself only, and only these fields. The password: the
current one checked here first, a mistake answered as a plain error (Frappe's own
update_password answers it as a failed login, which ends the session: a typo would sign the
person out), then Frappe's update_password (the site's strength rules, the change itself).
"""

from __future__ import annotations

import frappe
from frappe import _

FIELDS = ("first_name", "last_name", "mobile_no")


@frappe.whitelist()
def get() -> dict:
	if frappe.session.user == "Guest":
		frappe.throw(_("Log in first."), frappe.PermissionError)
	u = frappe.db.get_value("User", frappe.session.user, [*FIELDS, "email", "full_name"], as_dict=True)
	return {**u, "staff": _staff(frappe.session.user)}


def _staff(user: str) -> dict | None:
	"""The person's own staff record (rx_setup's Rx Staff), to show: role, other roles, branches.
	None: not on the staff list (their roles are set in the desk)."""
	if not frappe.db.exists("DocType", "Rx Staff"):
		return None
	s = frappe.db.get_value("Rx Staff", {"user": user, "enabled": 1}, ["name", "role", "all_branches", "home_branch"], as_dict=True)
	if not s:
		return None
	return {
		"role": s.role,
		"other_roles": frappe.get_all("Rx Staff Role", {"parent": s.name, "parenttype": "Rx Staff"}, pluck="role_template", order_by="idx"),
		"all_branches": bool(s.all_branches),
		"branches": [] if s.all_branches else frappe.get_all("Rx Staff Branch", {"parent": s.name, "parenttype": "Rx Staff"}, pluck="branch", order_by="idx"),
		"home_branch": s.home_branch,
	}


@frappe.whitelist(methods=["POST"])
def save(first_name: str, last_name: str | None = None, mobile_no: str | None = None) -> dict:
	if frappe.session.user in ("Guest", "Administrator"):
		frappe.throw(_("This account's details are kept in the desk."), frappe.PermissionError)
	first_name = (first_name or "").strip()
	if not first_name:
		frappe.throw(_("A first name, please."))
	u = frappe.get_doc("User", frappe.session.user)
	u.first_name = first_name
	u.last_name = (last_name or "").strip() or None
	u.mobile_no = (mobile_no or "").strip() or None
	u.flags.ignore_permissions = True  # the person's own record, these three fields only
	u.save()
	return {"full_name": u.full_name}


@frappe.whitelist(methods=["POST"])
def change_password(old_password: str, new_password: str) -> None:
	from frappe.core.doctype.user.user import update_password
	from frappe.utils.password import check_password

	user = frappe.session.user
	if user == "Guest":
		frappe.throw(_("Log in first."), frappe.PermissionError)
	try:
		check_password(user, old_password, delete_tracker_cache=False)
	except frappe.AuthenticationError:
		frappe.clear_messages()
		frappe.throw(_("That isn't your current password."), title=_("Change password"))
	update_password(new_password=new_password, old_password=old_password, logout_all_sessions=0)
