"""Payments by method: one way to pay at a branch over a period, every payment taken or paid
out, for the daily or weekly reconciliation (print it, tick it against the statement).

The figures and who sees what are rx_setup's (rx_setup.payments_by_method, also the desk's
Payments by Method report); this module checks the person may open the report and adds the
choices to filter by.
"""

from __future__ import annotations

import frappe

REPORT = "Payments by Method"


def can_use(user: str | None = None) -> bool:
	"""Boot check: rx_setup with the report, and the person may open it."""
	try:
		from rx_setup.ui_api import payments_by_method  # noqa: F401
	except ImportError:
		return False
	if not frappe.db.exists("Report", REPORT):
		return False
	roles = set(frappe.get_roles(user or frappe.session.user))
	return bool(roles & set(frappe.get_all("Has Role", {"parent": REPORT, "parenttype": "Report"}, pluck="role")))


@frappe.whitelist()
def get(filters=None, first: int = 0) -> dict:
	"""rx_setup.ui_api.payments_by_method.data(filters); first: also the branches, the ways to
	pay and (for managers) the cashiers to choose from."""
	if not can_use():
		frappe.throw(frappe._("Not permitted"), frappe.PermissionError)
	from rx_setup.ui_api import scope
	from rx_setup.ui_api.payments_by_method import data, is_manager, methods

	filters = frappe.parse_json(filters) if isinstance(filters, str) else (filters or {})
	out = data(filters)
	if int(first):
		mine = scope.branches()
		rows = frappe.get_all("Rx Branch", ["name", "branch_name"], order_by="branch_name")
		out["branches"] = [{"value": b.name, "label": b.branch_name or b.name} for b in rows if mine is None or b.name in mine]
		out["all_branches"] = mine is None
		out["methods"] = [{"value": m["name"], "label": m["name"]} for m in methods()]
		if is_manager():
			out["cashiers"] = _cashiers(mine)
	return out


def _cashiers(mine) -> list[dict]:
	"""POS Next cashiers at the person's branches (Rx Staff), by name; every cashier for those
	who see every branch."""
	users = set(frappe.get_all("Has Role", {"role": "POSNext Cashier", "parenttype": "User"}, pluck="parent"))
	if mine is not None:
		staff = frappe.get_all("Rx Staff", {"enabled": 1, "user": ("in", list(users) or [""])}, ["name", "user", "all_branches"])
		at = {s.user for s in staff if s.all_branches}
		at |= {
			s.user
			for s in staff
			if set(frappe.get_all("Rx Staff Branch", {"parent": s.name, "parenttype": "Rx Staff"}, pluck="branch")) & set(mine)
		}
		users &= at | {frappe.session.user}
	rows = frappe.get_all("User", {"name": ("in", list(users) or [""]), "enabled": 1}, ["name", "full_name"], order_by="full_name")
	return [{"value": u.name, "label": u.full_name or u.name} for u in rows]
