"""Transfer register: every transfer between branches, from the request to what arrived.

The figures are rx_setup's (rx_setup.transfer_register, also the desk's Transfer Register
report); this module only checks who may see it and adds the branches to filter by.
"""

from __future__ import annotations

import frappe

REPORT = "Transfer Register"


def can_use(user: str | None = None) -> bool:
	"""Boot check: rx_setup with the register, and the person may open the report."""
	try:
		from rx_setup.ui_api import transfer_register  # noqa: F401
	except ImportError:
		return False
	if not frappe.db.exists("Report", REPORT):
		return False
	roles = set(frappe.get_roles(user or frappe.session.user))
	return bool(roles & set(frappe.get_all("Has Role", {"parent": REPORT, "parenttype": "Report"}, pluck="role")))


@frappe.whitelist()
def get(filters=None, first: int = 0) -> dict:
	"""rx_setup.ui_api.transfer_register.data(filters); first: also the branches to choose from."""
	if not can_use():
		frappe.throw(frappe._("Not permitted"), frappe.PermissionError)
	from rx_setup.ui_api import scope
	from rx_setup.ui_api.transfer_register import data

	filters = frappe.parse_json(filters) if isinstance(filters, str) else (filters or {})
	out = data(filters)
	if int(first):
		mine = scope.branches()
		rows = frappe.get_all("Rx Branch", ["name", "branch_name"], order_by="branch_name")
		out["branches"] = [{"value": b.name, "label": b.branch_name or b.name} for b in rows if mine is None or b.name in mine]
		out["all_branches"] = [{"value": b.name, "label": b.branch_name or b.name} for b in rows]
	return out
