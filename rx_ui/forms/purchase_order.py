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
from rx_ui.forms.money import Money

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
	lines = Lines(rate=True, item_filters={"is_purchase_item": 1}, empty_text="Scan or search the items to order.", units=True, default_unit="purchase_uom")
	new_label = "New order"
	submit_label = "Place order"
	listed = False  # reached from Purchase orders (rx_ui.api.purchasing), not on its own
	parent = {"label": "Purchase orders", "to": "/purchase-orders?tab=orders"}
	money = Money("Purchase Taxes and Charges Template")  # the supplier's discount: no limit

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

	def list_filters(self):  # the person's branches only: others' orders they couldn't open
		return scope.my_warehouse_filter()

	def context(self):
		return {"workflow": workflow_on()}

	def complete(self, doc, values, lines):
		mine = {w["name"] for w in scope.my_warehouses()}
		if doc.set_warehouse not in mine:
			frappe.throw(_("You can't order for {0}.").format(doc.set_warehouse), frappe.PermissionError)
		doc.company = frappe.db.get_value("Warehouse", doc.set_warehouse, "company")
		# the branch's cost center, as the desk sets it: else ERPNext puts the company's Main on
		# every line, and staff limited to their branch's cost center can't open the order
		doc.cost_center = scope.warehouse_cost_center(doc.set_warehouse) or doc.get("cost_center")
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


	# ---- what comes after a placed order -----------------------------------------------------
	def steps(self, doc):
		"""Ordered → received → billed → paid, with the step to do next: Receive goods (not all
		received), Record supplier invoice (a delivery not yet billed), Pay supplier (an
		invoice still owed); and the deliveries and invoices made from it."""
		if doc.docstatus != 1:
			return None
		from urllib.parse import urlencode

		from rx_ui.api import payments, receive
		from rx_ui.api.docs import link
		from rx_ui.forms import REGISTRY

		received, billed = flt(doc.per_received), flt(doc.per_billed)
		stopped = doc.status in ("Closed", "On Hold")
		prs = frappe.get_all(
			"Purchase Receipt",
			{"name": ("in", _parents("Purchase Receipt Item", {"purchase_order": doc.name})), "docstatus": 1},
			["name", "status", "docstatus", "per_billed", "posting_date"],
			order_by="posting_date asc",
		)
		pi_names = set(_parents("Purchase Invoice Item", {"purchase_order": doc.name}))
		if prs:
			pi_names |= set(_parents("Purchase Invoice Item", {"purchase_receipt": ("in", [r.name for r in prs])}))
		pis = frappe.get_all(
			"Purchase Invoice",
			{"name": ("in", list(pi_names) or [""]), "docstatus": 1},
			["name", "status", "docstatus", "grand_total", "outstanding_amount", "posting_date"],
			order_by="posting_date asc",
		)
		owed = sum(flt(i.outstanding_amount) for i in pis)
		invoiced = sum(flt(i.grand_total) for i in pis)
		paid = round(100 * (invoiced - owed) / flt(doc.grand_total), 1) if flt(doc.grand_total) else 0

		acts = []
		if received < 100 and not stopped and receive.can_use():
			q = urlencode({"supplier": doc.supplier, "supplier_name": doc.supplier_name or doc.supplier, "order": doc.name})
			acts.append({"key": "receive", "label": _("Receive goods"), "icon": "package-open", "to": f"/receive?{q}", "hint": _("Goods from this order into stock")})
			# a delivery saved as a draft (Receive's Save draft, an invoice import's receipt)
			drafts = frappe.get_all(
				receive.doctype(),
				{"name": ("in", _parents(f"{receive.doctype()} Item", {"purchase_order": doc.name}) or [""]), "docstatus": 0, "is_return": 0},
				pluck="name",
				order_by="creation desc",
				limit=1,
			)
			if drafts:
				acts.append({"key": "draft", "label": _("Check and receive {0}").format(drafts[0]), "icon": "package-check", "to": f"/receive?draft={frappe.utils.quote(drafts[0])}", "hint": _("The delivery saved as a draft")})
			from rx_ui.api import invoice_imports

			if invoice_imports.can_use():
				acts.append({"key": "import", "label": _("Receive from their invoice"), "icon": "file-input", "to": f"/invoice-imports/new?order={frappe.utils.quote(doc.name)}", "hint": _("Read the supplier's invoice into the delivery")})
		to_bill = [r for r in prs if flt(r.per_billed) < 100 and r.status != "Closed"]
		si = REGISTRY.get("supplier_invoice")
		if to_bill and si and si.can_use():
			q = urlencode({"supplier": doc.supplier, "rx_receipt": to_bill[0].name})
			acts.append({"key": "bill", "label": _("Record supplier invoice"), "icon": "file-text", "to": f"/f/supplier_invoice/new?{q}", "hint": _("The supplier's bill for delivery {0}").format(to_bill[0].name)})
		if owed > 0 and payments.can_use():
			acts.append({"key": "pay", "label": _("Pay supplier"), "icon": "banknote", "to": f"/pay-out/{frappe.utils.quote(doc.supplier)}", "hint": _("What's owed on this order's invoices")})

		money = lambda v: frappe.format(v, {"fieldtype": "Currency", "options": "currency"}, doc=doc)  # noqa: E731
		finished = received >= 100 and billed >= 100 and owed <= 0 and bool(pis)
		if finished:
			note = _("Received, billed and paid.")
		elif stopped:
			note = _("The order is {0}.").format(_(doc.status).lower())
		elif received < 100:
			note = _("Waiting for the goods ({0}% received).").format(round(received)) if received else _("Waiting for the goods.")
		elif to_bill:
			note = _("Received: the supplier's invoice isn't recorded yet.")
		elif owed > 0:
			note = _("{0} still owed to the supplier.").format(money(owed))
		else:
			note = None

		docs = []
		for dt, rows, label in (("Purchase Receipt", prs, _("Delivery")), ("Purchase Invoice", pis, _("Invoice"))):
			for r in rows:
				lk = link(dt, r.name) or {}
				docs.append({"doctype": dt, "name": r.name, "label": label, "status": _(r.status), "docstatus": r.docstatus, **{k: v for k, v in lk.items() if k in ("to", "href")}})
		return {
			"flow_label": _("Purchase"),
			"progress": [
				{"key": "order", "label": _("Ordered"), "done": True, "pct": 100},
				{"key": "receive", "label": _("Received"), "done": received >= 100, "pct": received},
				{"key": "bill", "label": _("Billed"), "done": billed >= 100, "pct": billed},
				{"key": "pay", "label": _("Paid"), "done": bool(pis) and owed <= 0 and billed >= 100, "pct": max(0, min(paid, 100))},
			],
			"finished": finished,
			"note": note,
			"actions": acts,
			"docs": docs,
		}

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
						"rate": flt(r.rate) if flt(r.billed_amt) else _kept_rate(r, l),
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
				unit = _unit_of(l, it)
				trans.append(
					{
						"idx": idx,
						"item_code": l.item_code,
						"qty": flt(l.qty),
						"rate": flt(rate) if rate not in (None, "", 0) else _rate_of(doc, l.item_code, flt(l.qty), unit),
						"uom": unit,
						"schedule_date": str(doc.schedule_date),
						"description": it.description or it.item_name,
					}
				)
		update_child_qty_rate("Purchase Order", frappe.as_json(trans), doc.name, "items")


def _unit_of(line, item) -> str:
	"""A new line's unit on a placed order: the one chosen when it's the item's, else its purchase unit."""
	default = item.purchase_uom or item.stock_uom
	if not line.get("uom") or line.get("uom") == default:
		return default
	from rx_ui.forms.base import units_of

	mine = {u["uom"] for u in units_of([item.name]).get(item.name) or []}
	return line["uom"] if line["uom"] in mine else default


def _kept_rate(row, line) -> float:
	"""A kept line's rate: the screen shows the price before the line's discount (rx_ui.forms.money),
	so its discount is taken off again; no price sent, the rate as it was."""
	if line.get("rate") is None:
		return flt(row.rate)
	pct = flt(row.get("discount_percentage"))
	return flt(flt(line.get("rate")) * (1 - pct / 100), row.precision("rate")) if pct else flt(line.get("rate"))


def _parents(child: str, filters: dict) -> list[str]:
	return list({r.parent for r in frappe.get_all(child, filters, ["parent"])})


def _rate_of(doc, item_code: str, qty: float, uom: str | None = None) -> float:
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
			"uom": uom,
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
