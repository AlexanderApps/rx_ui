"""Purchase Order: what to buy from a supplier, delivered to one of the person's warehouses.

Rates: what the person types, else ERPNext's own (the supplier's price list, the last
purchase rate). Placing it goes through rx_setup's approval when it's on (Rx Purchase
Order Approval): "Approve" when the workflow allows it for this person and amount (under
the approval limit, or an approver), else "Send for Approval". Without the workflow it's
submitted. An order waiting for approval, approved or rejected is shown read-only.

A placed order's items can still change, as with the desk's Update Items (ERPNext's
update_child_qty_rate, its rules kept): quantities and rates, lines added or removed, not
below what's received, not a billed line's rate below its bill, not once it's closed, on
hold, or fully received or billed. With the approval workflow on, an approved order is
changed only by its approver (the workflow's "allow edit" role for the state).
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


	# ---- a placed order's items (the desk's Update Items) ---------------------------------
	def lines_of(self, doc):
		out = super().lines_of(doc)
		if doc.docstatus != 1:
			return out
		rows = {r.name: r for r in doc.items}
		for line in out:
			r = rows.get(line["name"])
			got, billed = flt(r.received_qty), flt(r.billed_amt)
			line["min_qty"] = got  # not below what's received
			line["rate_locked"] = billed > 0  # a billed line keeps its price here
			done = []
			if got:
				done.append(_("{0} received").format(frappe.format(got, {"fieldtype": "Float"})))
			if billed:
				done.append(_("billed"))
			line["done"] = ", ".join(done)
		return out

	def can_update_items(self, doc) -> bool:
		if doc.status in ("Closed", "On Hold", "Delivered", "Completed", "Cancelled"):
			return False
		if flt(doc.per_received) >= 100 or flt(doc.per_billed) >= 100:
			return False
		if hasattr(doc, "can_update_items") and not doc.can_update_items():
			return False
		if not frappe.has_permission(self.doctype, "write", doc=doc):
			return False
		return _workflow_allows_edit(doc)

	def update_items(self, doc, lines) -> None:
		from erpnext.controllers.accounts_controller import update_child_qty_rate

		rows = {r.name: r for r in doc.items}
		new_codes = [l.item_code for l in lines if not rows.get(l.get("name"))]
		info = {
			i.name: i
			for i in frappe.get_all("Item", {"name": ("in", new_codes or [""])}, ["name", "item_name", "description", "stock_uom", "purchase_uom"])
		}
		trans = []
		for idx, l in enumerate(lines, 1):
			r = rows.get(l.get("name"))
			if r:  # a line kept: what it was, with the new quantity and rate
				trans.append(
					{
						"docname": r.name,
						"idx": idx,
						"item_code": r.item_code,
						"qty": flt(l.qty),
						"rate": flt(r.rate) if flt(r.billed_amt) else flt(l.get("rate") if l.get("rate") is not None else r.rate),
						"uom": r.uom,
						"conversion_factor": r.conversion_factor,
						"schedule_date": str(r.schedule_date),
						"description": r.description,
					}
				)
			else:
				it = info.get(l.item_code)
				if not it:
					frappe.throw(_("Unknown item {0}.").format(l.item_code))
				rate = l.get("rate")
				trans.append(
					{
						"idx": idx,
						"item_code": l.item_code,
						"qty": flt(l.qty),
						"rate": flt(rate) if rate not in (None, "", 0) else _rate_of(doc, l.item_code, flt(l.qty)),
						"uom": it.purchase_uom or it.stock_uom,
						"schedule_date": str(doc.schedule_date),
						"description": it.description or it.item_name,
					}
				)
		update_child_qty_rate("Purchase Order", frappe.as_json(trans), doc.name, "items")


def _rate_of(doc, item_code: str, qty: float) -> float:
	"""A new line's rate as ERPNext would set it on this order (the supplier's price list,
	else the last purchase rate)."""
	from erpnext.stock.get_item_details import get_item_details

	d = get_item_details(
		{
			"item_code": item_code,
			"doctype": "Purchase Order",
			"company": doc.company,
			"supplier": doc.supplier,
			"buying_price_list": doc.buying_price_list,
			"price_list_currency": doc.price_list_currency or doc.currency,
			"plc_conversion_rate": doc.plc_conversion_rate or 1,
			"currency": doc.currency,
			"conversion_rate": doc.conversion_rate or 1,
			"transaction_date": doc.transaction_date,
			"warehouse": doc.set_warehouse,
			"qty": qty or 1,
			"is_subcontracted": doc.is_subcontracted,
		}
	)
	return flt(d.get("price_list_rate") or d.get("rate") or d.get("last_purchase_rate"))


def _workflow_allows_edit(doc) -> bool:
	"""With a workflow on, the state's "allow edit" roles may change it (ERPNext checks the same)."""
	from frappe.model.workflow import get_workflow_name

	wf = get_workflow_name(doc.doctype)
	if not wf:
		return True
	w = frappe.get_cached_doc("Workflow", wf)
	state, roles = doc.get(w.workflow_state_field), set(frappe.get_roles())
	return any(s.state == state and (not s.allow_edit or s.allow_edit in roles) for s in w.states)


DEF = PurchaseOrder()
