"""Purchase Order: what to buy from a supplier, delivered to one of the person's warehouses.

Rates: what the person types, else ERPNext's own (the supplier's price list, the last
purchase rate). Placing it goes through rx_setup's approval when it's on (Rx Purchase
Order Approval): "Approve" when the workflow allows it for this person and amount (under
the approval limit, or an approver), else "Send for Approval". Without the workflow it's
submitted. An order waiting for approval, approved or rejected is shown read-only.
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import add_days, flt, nowdate

from rx_ui import scope
from rx_ui.forms.base import Definition, Field, Lines

WORKFLOW = "Rx Purchase Order Approval"


def _suppliers(txt, values):
	or_f = [["name", "like", f"%{txt}%"], ["supplier_name", "like", f"%{txt}%"]] if txt else None
	rows = frappe.get_list(
		"Supplier", filters={"disabled": 0}, or_filters=or_f, fields=["name", "supplier_name"], order_by="supplier_name asc", limit_page_length=20
	)
	return [{"value": r.name, "label": r.supplier_name or r.name} for r in rows]


def _warehouses(txt, values):
	t = (txt or "").lower()
	return [{"value": w["name"], "label": w["label"]} for w in scope.my_warehouses() if t in w["name"].lower() or t in (w["label"] or "").lower()]


def workflow_on() -> bool:
	return bool(frappe.db.get_value("Workflow", {"document_type": "Purchase Order", "is_active": 1}, "name"))


def place_action(doc) -> str | None:
	"""The workflow action that places this draft for this person: Approve if they may,
	else Send for Approval; None if neither (or no workflow)."""
	if not workflow_on() or doc.get("workflow_state") not in (None, "", "Draft"):
		return None
	from frappe.model.workflow import get_transitions

	acts = [t.get("action") for t in get_transitions(doc)]
	for a in ("Approve", "Send for Approval"):
		if a in acts:
			return a
	return None


class PurchaseOrder(Definition):
	key = "purchase_order"
	doctype = "Purchase Order"
	label = "Purchase order"
	description = "Order items from a supplier"
	icon = "file-plus"
	section = "Buy"
	title_field = "supplier_name"
	list_fields = (("schedule_date", "Needed by", "date"), ("grand_total", "Total", "currency"), ("status", "Status", "data"))
	lines = Lines(rate=True, item_filters={"is_purchase_item": 1}, empty_text="Scan or search the items to order.")
	new_label = "New order"
	submit_label = "Place order"
	listed = False  # reached from Purchase orders (rx_ui.api.purchasing), not on its own
	parent = {"label": "Purchase orders", "to": "/purchase-orders?tab=orders"}

	def fields(self):
		return [
			Field("supplier", "Supplier", "link", required=True, options="Supplier", search=_suppliers),
			Field(
				"set_warehouse",
				"Deliver to",
				"link",
				required=True,
				options="Warehouse",
				search=_warehouses,
				default=lambda d: scope.default_warehouse([w["name"] for w in scope.my_warehouses()]),
			),
			Field("schedule_date", "Needed by", "date", required=True, default=lambda d: add_days(nowdate(), 3)),
		]

	def can_use(self, user=None):
		if not super().can_use(user):
			return False
		if not scope.has_rx():
			return True
		from rx_setup.ui_api.purchasing import uses_orders

		return uses_orders()

	def context(self):
		return {"workflow": workflow_on()}

	def complete(self, doc, values, lines):
		mine = {w["name"] for w in scope.my_warehouses()}
		if doc.set_warehouse not in mine:
			frappe.throw(_("You can't order for {0}.").format(doc.set_warehouse), frappe.PermissionError)
		doc.company = frappe.db.get_value("Warehouse", doc.set_warehouse, "company")
		doc.transaction_date = doc.transaction_date or nowdate()
		if doc.schedule_date and str(doc.schedule_date) < str(doc.transaction_date):
			frappe.throw(_("Needed by can't be before today."))
		typed = {i: flt(r.rate) for i, r in enumerate(doc.items)}
		for row in doc.items:
			row.schedule_date = doc.schedule_date
			row.warehouse = doc.set_warehouse
		doc.set_missing_values()
		for i, row in enumerate(doc.items):  # a typed rate wins over the price list's
			if typed.get(i):
				row.rate = typed[i]
			if doc.get("cost_center"):  # the branch's (the desk does the same): its staff may use only theirs
				row.cost_center = doc.cost_center
		doc.calculate_taxes_and_totals()

	def complex(self, doc):
		if why := super().complex(doc):
			return why
		state = doc.get("workflow_state")
		if doc.docstatus == 0 and state and state != "Draft":
			return _("It's {0}.").format(_(state).lower())
		if any(r.warehouse != doc.set_warehouse for r in doc.items):
			return _("Its lines go to different warehouses.")
		return None

	def can_submit(self, doc) -> bool:
		if workflow_on():
			return bool(place_action(doc))
		return bool(frappe.has_permission(self.doctype, "submit", doc=doc))

	def can_submit_new(self) -> bool:
		if workflow_on():
			return bool(frappe.has_permission(self.doctype, "create"))
		return super().can_submit_new()

	def submit(self, doc) -> None:
		if workflow_on():
			act = place_action(doc)
			if not act:
				frappe.throw(_("You can't place this order: ask a purchase manager."), frappe.PermissionError)
			from frappe.model.workflow import apply_workflow

			apply_workflow(doc, act)
			doc.reload()
			return
		doc.submit()


DEF = PurchaseOrder()
