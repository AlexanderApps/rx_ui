"""Sales Order: what a customer orders (a clinic, a shop, a regular), from one of the person's
warehouses, at the prices of the price list chosen. Switching the price list (retail,
wholesale, an insurer's) prices every line again; a rate typed on a line wins.

Confirming submits it, or goes through rx_setup's sales order approval when it's on (Rx Sales
Order Approval): Approve when the workflow allows it for this person, else Send for
Approval. Once confirmed, its Next step (rx_setup.sell_steps, by the selling flow) delivers
and invoices it here: an invoice that delivers, or a Delivery Note then an invoice, with a
pick list and a rider where they apply. It's finished when both the stock and the accounts
have it. The To issue / To bill tabs list the orders waiting.
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import add_days, flt, nowdate

from rx_ui import scope
from rx_ui.forms.base import Definition, Field, Lines
from rx_ui.forms.money import Money


def _customers(txt, values):
	or_f = [["name", "like", f"%{txt}%"], ["customer_name", "like", f"%{txt}%"], ["mobile_no", "like", f"%{txt}%"]] if txt else None
	rows = frappe.get_list(
		"Customer", filters={"disabled": 0}, or_filters=or_f, fields=["name", "customer_name", "customer_group"], order_by="customer_name asc", limit_page_length=20
	)
	return [{"value": r.name, "label": r.customer_name or r.name, "description": r.customer_group} for r in rows]


def _price_lists(txt, values):
	f = {"selling": 1, "enabled": 1}
	if txt:
		f["name"] = ("like", f"%{txt}%")
	rows = frappe.get_all("Price List", f, ["name", "currency"], order_by="name")
	return [{"value": r.name, "label": r.name, "description": r.currency} for r in rows]


def _sell_from() -> list[dict]:
	"""The person's warehouses an order may come from: a central store's only when its branch
	sells by order (rx_setup.selling)."""
	try:
		from rx_setup.ui_api.selling import closed_stores
	except ImportError:
		return scope.my_warehouses()
	shut = closed_stores()
	return [w for w in scope.my_warehouses() if w["name"] not in shut]


def _warehouses(txt, values):
	t = (txt or "").lower()
	return [{"value": w["name"], "label": w["label"]} for w in _sell_from() if t in w["name"].lower() or t in (w["label"] or "").lower()]


def unit_prices(pairs, pl: str | None) -> list[float | None]:
	"""(item, unit, factor) each -> the list's price for that unit, else its stock unit's × factor."""
	codes = [*dict.fromkeys(p[0] for p in pairs)]
	if not pl or not codes:
		return [None] * len(pairs)
	stock = dict(frappe.get_all("Item", {"name": ("in", codes)}, ["name", "stock_uom"], as_list=True))
	prices = {}
	for r in frappe.get_all(
		"Item Price",
		{"price_list": pl, "item_code": ("in", codes), "customer": ("is", "not set"), "batch_no": ("is", "not set")},
		["item_code", "uom", "price_list_rate"],
	):
		prices[(r.item_code, r.uom or stock.get(r.item_code))] = flt(r.price_list_rate)
	out = []
	for item, unit, factor in pairs:
		if (item, unit) in prices:
			out.append(prices[(item, unit)])
		elif (item, stock.get(item)) in prices:
			out.append(prices[(item, stock[item])] * flt(factor))
		else:
			out.append(None)
	return out


def default_price_list() -> str | None:
	from rx_ui.api.stock import _price_lists as till_lists

	lists = till_lists()
	return lists[0] if lists else frappe.db.get_single_value("Selling Settings", "selling_price_list")


def workflow_on() -> bool:
	return bool(frappe.db.get_value("Workflow", {"document_type": "Sales Order", "is_active": 1}, "name"))


def place_action(doc) -> str | None:
	if not workflow_on() or doc.get("workflow_state") not in (None, "", "Draft"):
		return None
	from frappe.model.workflow import get_transitions

	acts = [t.get("action") for t in get_transitions(doc)]
	return next((a for a in ("Approve", "Send for Approval") if a in acts), None)


class SalesOrder(Definition):
	key = "sales_order"
	doctype = "Sales Order"
	label = "Sales order"
	description = "A customer's order, at the price list you choose"
	icon = "clipboard-list"
	section = "Sell"
	title_field = "customer_name"
	list_fields = (("delivery_date", "Deliver by", "date"), ("grand_total", "Total", "currency"), ("status", "Status", "data"))
	lines = Lines(rate=True, priced=True, item_filters={"is_sales_item": 1}, empty_text="Scan or search the items ordered.", units=True, default_unit="sales_uom")
	new_label = "New order"
	submit_label = "Confirm order"
	money = Money("Sales Taxes and Charges Template", capped=True)  # within rx_setup's discount limit

	def fields(self):
		return [
			Field("customer", "Customer", "link", required=True, options="Customer", search=_customers),
			Field(
				"selling_price_list",
				"Price list",
				"link",
				required=True,
				options="Price List",
				search=_price_lists,
				default=lambda d: default_price_list(),
				reprices=True,
				description="Switch it to price every line from another list (a rate you typed is replaced).",
			),
			Field(
				"set_warehouse",
				"From",
				"link",
				required=True,
				options="Warehouse",
				search=_warehouses,
				default=lambda d: scope.default_warehouse([w["name"] for w in _sell_from()]),
			),
			Field("delivery_date", "Deliver by", "date", required=True, default=lambda d: add_days(nowdate(), 1)),
		]

	def context(self):
		return {"workflow": workflow_on()}

	def item_rates(self, item_codes, values):
		"""Each item's price on the chosen list, in its stock unit."""
		pl = values.get("selling_price_list") or default_price_list()
		if not pl or not item_codes:
			return {}
		uoms = dict(frappe.get_all("Item", {"name": ("in", item_codes)}, ["name", "stock_uom"], as_list=True))
		out = {}
		for r in frappe.get_all(
			"Item Price",
			{"price_list": pl, "item_code": ("in", item_codes), "customer": ("is", "not set"), "batch_no": ("is", "not set")},
			["item_code", "uom", "price_list_rate"],
		):
			if (r.uom or uoms.get(r.item_code)) == uoms.get(r.item_code):
				out[r.item_code] = flt(r.price_list_rate)
		return out

	def unit_rates(self, pairs, values):
		"""A unit's price on the chosen list: its own (a Box price), else the stock unit's × the factor."""
		return unit_prices(pairs, values.get("selling_price_list") or default_price_list())

	def complete(self, doc, values, lines):
		mine = {w["name"] for w in _sell_from()}
		if doc.set_warehouse not in mine:
			frappe.throw(_("You can't sell from {0}.").format(doc.set_warehouse), frappe.PermissionError)
		if not frappe.db.get_value("Price List", doc.selling_price_list, "selling"):
			frappe.throw(_("{0} isn't a selling price list.").format(doc.selling_price_list))
		doc.company = frappe.db.get_value("Warehouse", doc.set_warehouse, "company")
		# the branch's cost center, as the desk sets it: else ERPNext puts the company's Main on
		# every line, and staff limited to their branch's cost center can't open the order
		doc.cost_center = scope.warehouse_cost_center(doc.set_warehouse) or doc.get("cost_center")
		doc.order_type = doc.order_type or "Sales"
		doc.transaction_date = doc.transaction_date or nowdate()
		if doc.delivery_date and str(doc.delivery_date) < str(doc.transaction_date):
			frappe.throw(_("Deliver by can't be before today."))
		typed = {i: flt(r.rate) for i, r in enumerate(doc.items)}
		for row in doc.items:
			row.delivery_date = doc.delivery_date
			row.warehouse = doc.set_warehouse
		doc.set_missing_values()
		doc.selling_price_list = values.get("selling_price_list") or doc.selling_price_list  # the customer's list mustn't replace the one chosen
		for i, row in enumerate(doc.items):  # a rate on the line (typed, or the list's) wins
			if typed.get(i):
				row.rate = typed[i]
			if doc.get("cost_center"):
				row.cost_center = doc.cost_center
		doc.calculate_taxes_and_totals()

	def steps(self, doc):
		if doc.docstatus != 1:
			return None
		from rx_setup.ui_api.sell_steps import next_steps
		from rx_ui.api.docs import link

		out = next_steps(so=doc)
		self._payment_step(doc, out)
		for x in out["docs"]:
			lk = link(x["doctype"], x["name"]) or {}
			if x["doctype"] == "Pick List":  # its page: what was picked, print, confirm
				lk = {"to": f"/pick-lists/{frappe.utils.quote(x['name'])}"}
			x.update({k: v for k, v in lk.items() if k in ("to", "href")})
			x["label"] = {"Delivery Note": _("Delivery note"), "Sales Invoice": _("Invoice"), "Pick List": _("Pick list")}[x["doctype"]]
		return out

	def _payment_step(self, doc, out) -> None:
		"""Receive payment (its own screen) while the order's invoices are still owed."""
		from rx_ui.api import payments

		names = [x["name"] for x in out["docs"] if x["doctype"] == "Sales Invoice" and x.get("docstatus") == 1]
		owed = sum(flt(v) for v in frappe.get_all("Sales Invoice", {"name": ("in", names or [""])}, pluck="outstanding_amount"))
		if owed <= 0 or not payments.can_use():
			return
		amount = frappe.format(owed, {"fieldtype": "Currency", "options": "currency"}, doc=doc)
		out["actions"].append(
			{
				"key": "pay",
				"label": _("Receive payment"),
				"icon": "hand-coins",
				"to": f"/pay-in/{frappe.utils.quote(doc.customer)}",
				"hint": _("{0} owed on this order's invoices").format(amount),
				"primary": bool(out.get("finished")),  # delivered and billed: being paid is what's left
			}
		)
		owing = _("{0} still owed.").format(amount)
		out["note"] = f"{out['note']} {owing}" if out.get("note") else owing

	def list_filters(self):  # the person's branches only: others' orders they couldn't open
		return scope.my_warehouse_filter()

	def list_tabs(self):
		from rx_setup.ui_api.sell_steps import flow, waiting_filters

		if flow()["path"] == "si":
			return {_("To invoice"): waiting_filters("bill")}
		return {_("To issue"): waiting_filters("deliver"), _("To bill"): waiting_filters("bill")}

	def complex(self, doc):
		if why := super().complex(doc):
			return why
		state = doc.get("workflow_state")
		if doc.docstatus == 0 and state and state != "Draft":
			return _("It's {0}.").format(_(state).lower())
		if any(r.warehouse != doc.set_warehouse for r in doc.items):
			return _("Its lines come from different warehouses.")
		if any(r.get("is_free_item") for r in doc.items):
			return _("It has free items from a pricing rule.")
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
				frappe.throw(_("You can't confirm this order: ask a sales manager."), frappe.PermissionError)
			from frappe.model.workflow import apply_workflow

			apply_workflow(doc, act)
			doc.reload()
			return
		doc.submit()


DEF = SalesOrder()
