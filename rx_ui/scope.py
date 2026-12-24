"""Whose warehouses, branch and company: shared by every screen. Uses rx_setup's
staff and branch records when it's installed; plain ERPNext permissions otherwise."""

from __future__ import annotations

import frappe

RX = "rx_setup"


def has_rx() -> bool:
	return RX in frappe.get_installed_apps()


def my_warehouses(company: str | None = None) -> list[dict]:
	"""Stock warehouses this person works with: their branches' (rx_setup), no groups,
	transit or not-for-sale; of every company they use (Company user permissions), or of one."""
	f = {"is_group": 0, "disabled": 0}
	if company:
		f["company"] = company
	if has_rx():
		from rx_setup.ui_api.scope import warehouses

		scope = warehouses()
		if scope is not None:
			f["name"] = ("in", scope or ["-"])
	fields = ["name", "warehouse_name", "warehouse_type", "company"]
	if frappe.get_meta("Warehouse").has_field("rx_not_for_sale"):
		fields.append("rx_not_for_sale")
	rows = frappe.get_list("Warehouse", filters=f, fields=fields, order_by="lft", limit_page_length=0)
	return [
		{"name": r.name, "label": r.warehouse_name, "company": r.company}
		for r in rows
		if r.warehouse_type != "Transit" and not r.get("rx_not_for_sale")
	]


def all_stock_warehouses(company: str | None = None) -> list[dict]:
	"""Every stock warehouse (names only, any branch): to ask stock from."""
	f = {"is_group": 0, "disabled": 0}
	if company:
		f["company"] = company
	fields = ["name", "warehouse_name", "warehouse_type", "company"]
	if frappe.get_meta("Warehouse").has_field("rx_not_for_sale"):
		fields.append("rx_not_for_sale")
	return [
		{"name": r.name, "label": r.warehouse_name, "company": r.company}
		for r in frappe.get_all("Warehouse", f, fields, order_by="lft")
		if r.warehouse_type != "Transit" and not r.get("rx_not_for_sale")
	]


def my_branch() -> str | None:
	"""The branch the person is working at: the one they chose in /rx (rx_ui.api.nav), else
	the first branch on their staff record (rx_setup)."""
	if not has_rx() or not frappe.db.exists("DocType", "Rx Staff Branch"):
		return None
	from rx_ui.api.nav import chosen_branch

	chosen = chosen_branch()
	if chosen:
		return chosen
	return frappe.db.get_value(
		"Rx Staff Branch", {"parent": frappe.session.user, "parenttype": "Rx Staff"}, "branch", order_by="idx"
	)


def my_branches() -> list[str] | None:
	"""The person's branches; None = every branch."""
	if not has_rx():
		return None
	from rx_setup.ui_api.scope import branches

	return branches()


def branch_warehouse(branch: str | None) -> str | None:
	if not branch or not has_rx():
		return None
	from rx_setup.ui_api.purchasing import branch_store

	return branch_store(branch)


def branch_cost_center(branch: str | None) -> str | None:
	if not branch or not frappe.db.exists("DocType", "Rx Branch"):
		return None
	return frappe.db.get_value("Rx Branch", branch, "cost_center")


def warehouse_cost_center(warehouse: str | None) -> str | None:
	"""The cost center of the branch a warehouse belongs to (rx_setup); None: no branch."""
	if not warehouse or not has_rx():
		return None
	from rx_setup.ui_api.transfers import branch_of

	return branch_cost_center(branch_of(warehouse))


def my_warehouse_filter(field: str = "set_warehouse") -> list:
	"""A list filter to the person's branches' warehouses; [] when they aren't limited."""
	if not has_rx() or my_branches() is None:
		return []
	return [[field, "in", [w["name"] for w in my_warehouses()] or [""]]]


def branch_of_cost_center(cost_center: str | None) -> str | None:
	if not cost_center or not frappe.db.exists("DocType", "Rx Branch"):
		return None
	return frappe.db.get_value("Rx Branch", {"cost_center": cost_center}, "name")


def default_warehouse(choices: list[str]) -> str | None:
	wh = branch_warehouse(my_branch())
	if wh in choices:
		return wh
	return choices[0] if choices else None


def default_company() -> str | None:
	"""The company of the person's branch warehouse, else their default company."""
	whs = my_warehouses()
	wh = default_warehouse([w["name"] for w in whs])
	if wh:
		return next(w["company"] for w in whs if w["name"] == wh)
	return frappe.defaults.get_user_default("Company") or frappe.db.get_single_value("Global Defaults", "default_company")
