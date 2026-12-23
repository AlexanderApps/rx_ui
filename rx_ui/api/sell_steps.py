"""A Sales Order's Next step (rx_setup.sell_steps): what it would make, and making it.

The rules (which step, who may, the guards) are rx_setup's; this only previews the step for
the confirmation and runs it, then sends the order back as the form shows it.
"""

from __future__ import annotations

import frappe

from rx_setup.ui_api import sell_steps as S


def _order_view(order: str) -> dict:
	from rx_ui.api.forms import _view
	from rx_ui.forms.sales_order import DEF

	return _view(DEF, frappe.get_doc("Sales Order", order))


@frappe.whitelist()
def preview(order: str, step: str) -> dict:
	"""The lines and total the step would make, with what's short on the shelf."""
	return S.preview(order, step)


@frappe.whitelist(methods=["POST"])
def run(order: str, step: str, picked: int = 0) -> dict:
	"""Make the step's document (an invoice or a Delivery Note is submitted), then the order.
	picked: the order's draft pick list was picked (it's confirmed with the step)."""
	made = S.run(order, step, picked=picked)
	from rx_ui.api.docs import link

	if made["doctype"] in ("Delivery Note", "Sales Invoice"):
		made.update({k: v for k, v in (link(made["doctype"], made["name"]) or {}).items() if k in ("to", "href")})
	elif made["doctype"] == "Rx Delivery":
		made["to"] = "/deliveries"
	return {"made": made, "view": _order_view(order)}


def counts() -> dict:
	"""Orders waiting to be delivered / invoiced (To do)."""
	return S.counts()
