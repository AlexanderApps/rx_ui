"""Quotations (the simple form rx_ui.forms.quotation): their Next step's Make sales order."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import add_days, nowdate

from rx_ui import scope


@frappe.whitelist(methods=["POST"])
def make_sales_order(quotation: str) -> dict:
	"""A draft Sales Order from the quotation (ERPNext's make_sales_order: the lines keep their
	quotation, which shows Ordered once the order is confirmed), from the quotation's warehouse
	when the person sells from it, delivering tomorrow; opened in the sales order form to check
	and confirm."""
	from erpnext.selling.doctype.quotation.quotation import make_sales_order as mapper

	from rx_ui.forms.sales_order import DEF as SO, _sell_from

	if not frappe.has_permission("Sales Order", "create"):
		frappe.throw(_("You can't make sales orders."), frappe.PermissionError)
	q = frappe.get_doc("Quotation", quotation)
	q.check_permission("read")
	if q.docstatus != 1:
		frappe.throw(_("Confirm the quotation first."))
	so = mapper(quotation)
	mine = [w["name"] for w in _sell_from()]
	wh = next((r.warehouse for r in q.items if r.get("warehouse") in mine), None) or scope.default_warehouse(mine)
	if not wh:
		frappe.throw(_("You have no warehouse to sell from."), frappe.PermissionError)
	so.set_warehouse = wh
	so.delivery_date = add_days(nowdate(), 1)
	SO.complete(so, {"selling_price_list": so.selling_price_list}, [])
	so.insert()
	return {"name": so.name, "to": f"/f/sales_order/{frappe.utils.quote(so.name)}"}
