"""The simple forms. Add one: a module with a Definition (forms/base.py) as DEF, listed here."""

from __future__ import annotations

import frappe

from rx_ui.forms import expense, material_request, purchase_order, quotation, sales_order, supplier_invoice

REGISTRY = {d.key: d for d in (material_request.DEF, purchase_order.DEF, quotation.DEF, sales_order.DEF, supplier_invoice.DEF, expense.DEF)}


def get(key: str):
	d = REGISTRY.get(key)
	if not d:
		frappe.throw(frappe._("No such form: {0}").format(key), frappe.DoesNotExistError)
	return d
