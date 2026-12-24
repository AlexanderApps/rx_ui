"""rx_ui as the default view: where people land.

Regular staff land in /rx after logging in, and opening the desk's front door (/desk, /app,
the site's root) takes them there too. Power users keep the desk: System Managers and anyone
with the Rx Power User role (given in the desk, User → Roles). Everything in the desk stays
reachable for everyone: links straight to a desk page work as before (a sales invoice, a
report), the Desk link in /rx's menu opens Rx Home in the desk, and /desk?desk=1 opens the
desk's front door without the redirect.

A site can keep the desk as the landing for everyone: bench --site <site> set-config
rx_ui_default 0.
"""

from __future__ import annotations

import frappe

POWER_ROLE = "Rx Power User"
POWER_ROLES = {"System Manager", POWER_ROLE}
FRONT_DOORS = {"/", "/desk", "/desk/", "/app", "/app/"}


def is_power_user(user: str | None = None) -> bool:
	user = user or frappe.session.user
	if user == "Administrator":
		return True
	return bool(POWER_ROLES & set(frappe.get_roles(user)))


def lands_in_rx(user: str | None = None) -> bool:
	"""Staff (desk users) who aren't power users, on a site that hasn't turned it off."""
	user = user or frappe.session.user
	if user == "Guest" or not frappe.utils.cint(frappe.conf.get("rx_ui_default", 1)):
		return False
	if frappe.get_cached_value("User", user, "user_type") != "System User":
		return False
	return not is_power_user(user)


def can_open(user: str | None = None) -> bool:
	"""Rx Home's RxPharm Plus card: for anyone with a role of their own (not only All / Desk User),
	as RxPharm Plus then has screens for them."""
	return bool(set(frappe.get_roles(user or frappe.session.user)) - {"All", "Guest", "Desk User"})


def desk_link(user: str | None = None) -> str:
	"""The Desk link in /rx's menu: the desk's front door for power users; Rx Home in the
	desk (or the front door, unredirected) for everyone else."""
	if not lands_in_rx(user):
		return "/desk"
	return "/desk/rx-home" if "rx_setup" in frappe.get_installed_apps() else "/desk?desk=1"


def on_session_creation(login_manager=None):
	"""After logging in: /rx (a redirect-to in the login link still wins, as Frappe does)."""
	try:
		if lands_in_rx(frappe.session.user):
			frappe.local.flags.home_page = "/rx"
	except Exception:  # noqa: BLE001 -- never in the way of a login
		frappe.log_error(title="RxPharm Plus: landing page after login")


def update_website_context(context):
	"""The desk's front door (and the site's root, which leads there) → /rx for regular staff.
	Called for every website page, so it does nothing unless the path is one of those."""
	request = getattr(frappe.local, "request", None)
	if not request or request.method != "GET" or request.path not in FRONT_DOORS:
		return
	if frappe.form_dict.get("desk") or not lands_in_rx():
		return
	# 302, not frappe.redirect's 301: browsers keep a 301 for good, so someone made a power
	# user later (or a site that turns this off) would still be sent to /rx
	frappe.flags.redirect_location = "/rx"
	raise frappe.Redirect(302)


def after_migrate():
	"""The Rx Power User role: the desk stays their landing page."""
	if not frappe.db.exists("Role", POWER_ROLE):
		frappe.get_doc({"doctype": "Role", "role_name": POWER_ROLE, "desk_access": 1}).insert(ignore_permissions=True)
