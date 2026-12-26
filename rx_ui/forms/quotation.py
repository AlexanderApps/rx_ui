"""Quotation: prices offered to a customer (a clinic, a school, a company, a tender), typed in
here, at the price list chosen; quotations made by Quote from a request open here too.

The header is the sales order's: the customer, the price list (switching it prices every line
again; a rate typed on a line wins), where the stock would come from, and how long the prices
hold (CRM Settings' validity, else a month). Confirming submits it (ERPNext's Open). Its
Next step: Make sales order (ERPNext's own mapping, so the quotation shows Ordered, saved as a
draft sales order to check and confirm) and the orders made from it; Print and PDF are the
form's own. A quotation past
its date is shown as expired and makes no order (ERPNext refuses it too).
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import add_days, add_months, cint, date_diff, flt, getdate, nowdate

from rx_ui import scope
from rx_ui.forms.base import Definition, Field, Lines
from rx_ui.forms.money import Money
from rx_ui.forms.sales_order import _customers, _price_lists, _sell_from, _warehouses, default_price_list

OPEN = ("Open", "Partially Ordered", "Replied")


def _valid_till():
	"""CRM Settings' days a quotation holds, else a month (as the desk does)."""
	days = cint(frappe.db.get_single_value("CRM Settings", "default_valid_till")) if frappe.db.exists("DocType", "CRM Settings") else 0
	return add_days(nowdate(), days) if days else add_months(nowdate(), 1)


class QuotationForm(Definition):
	key = "quotation"
	doctype = "Quotation"
	label = "Quotation"
	description = "Prices for a customer, at the price list you choose; then their order"
	icon = "file-text"
	section = "Sell"
	title_field = "customer_name"
	list_fields = (("valid_till", "Valid till", "date"), ("grand_total", "Total", "currency"), ("status", "Status", "data"))
	lines = Lines(rate=True, priced=True, item_filters={"is_sales_item": 1}, empty_text="Scan or search the items to quote.", units=True, default_unit="sales_uom")
	new_label = "New quotation"
	screens = ("quotes",)  # Quote from a request: a customer's list read into a quotation
	submit_label = "Confirm quotation"
	money = Money("Sales Taxes and Charges Template", capped=True)  # within rx_setup's discount limit

	def fields(self):
		return [
			Field("party_name", "Customer", "link", required=True, options="Customer", search=_customers),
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
				description="Where the stock would come from: the order made from it starts with this.",
			),
			Field("valid_till", "Valid till", "date", required=True, default=lambda d: _valid_till()),
		]

	def item_rates(self, item_codes, values):
		from rx_ui.forms.sales_order import DEF as SO

		return SO.item_rates(item_codes, values)

	def unit_rates(self, pairs, values):
		from rx_ui.forms.sales_order import unit_prices

		return unit_prices(pairs, values.get("selling_price_list") or default_price_list())

	def values_of(self, doc) -> dict:
		out = super().values_of(doc)
		out["set_warehouse"] = next((r.warehouse for r in doc.items if r.get("warehouse")), None)
		return out

	def complete(self, doc, values, lines):
		wh = values.get("set_warehouse")
		if wh not in {w["name"] for w in _sell_from()}:
			frappe.throw(_("You can't sell from {0}.").format(wh), frappe.PermissionError)
		if not frappe.db.get_value("Price List", doc.selling_price_list, "selling"):
			frappe.throw(_("{0} isn't a selling price list.").format(doc.selling_price_list))
		doc.quotation_to = "Customer"
		doc.company = frappe.db.get_value("Warehouse", wh, "company")
		doc.order_type = doc.order_type or "Sales"
		doc.transaction_date = doc.transaction_date or nowdate()
		if doc.valid_till and getdate(doc.valid_till) < getdate(doc.transaction_date):
			frappe.throw(_("Valid till can't be before the quotation's date."))
		typed = {i: flt(r.rate) for i, r in enumerate(doc.items)}
		for row in doc.items:
			row.warehouse = wh
		doc.set_missing_values()
		doc.selling_price_list = values.get("selling_price_list") or doc.selling_price_list
		for i, row in enumerate(doc.items):
			if typed.get(i):
				row.rate = typed[i]
		doc.calculate_taxes_and_totals()

	def note(self, doc):
		if doc.docstatus == 1 and doc.status in OPEN and doc.valid_till and getdate(doc.valid_till) < getdate(nowdate()):
			return {"text": _("Expired on {0}: amend it with new dates to quote again.").format(frappe.format(doc.valid_till, "Date")), "tone": "amber"}
		return None

	def steps(self, doc):
		if doc.docstatus != 1:
			return None
		from rx_ui.api.docs import link

		sos = frappe.db.sql(
			"""select distinct p.name, p.docstatus, p.status from `tabSales Order Item` i join `tabSales Order` p on p.name = i.parent
			where i.prevdoc_docname = %s and p.docstatus < 2 order by p.creation""",
			doc.name,
			as_dict=True,
		)
		expired = bool(doc.valid_till and getdate(doc.valid_till) < getdate(nowdate()))
		ordered = doc.status == "Ordered"
		lost = doc.status == "Lost"
		acts = []
		if doc.status in OPEN and not expired and frappe.has_permission("Sales Order", "create"):
			acts.append({"key": "order", "label": _("Make sales order"), "icon": "clipboard-list", "run": "rx_ui.api.quotations.make_sales_order",
				"args": {"quotation": doc.name}, "hint": _("A draft order from this quotation, to check and confirm")})
		docs = []
		for s in sos:
			lk = link("Sales Order", s.name) or {}
			docs.append({"doctype": "Sales Order", "name": s.name, "docstatus": s.docstatus, "status": s.status, "label": _("Sales order"), **{k: v for k, v in lk.items() if k in ("to", "href")}})
		if ordered:
			words = _("Ordered in full.")
		elif lost:
			words = _("Lost{0}.").format(f": {doc.order_lost_reason}" if doc.get("order_lost_reason") else "")
		elif expired:
			words = _("Expired on {0}.").format(frappe.format(doc.valid_till, "Date"))
		else:
			words = _("Valid till {0}.").format(frappe.format(doc.valid_till, "Date"))
		tone = "red" if expired and not ordered and not lost else None
		if not (ordered or lost or expired) and doc.valid_till:
			left = date_diff(doc.valid_till, nowdate())
			words = _("Valid till {0} · {1}.").format(
				frappe.format(doc.valid_till, "Date"), _("last day") if left == 0 else _("1 day left") if left == 1 else _("{0} days left").format(left)
			)
			tone = "amber" if left <= 7 else None  # close: chase the customer
		return {
			"note_tone": tone,
			"flow_label": "",
			"finished": ordered,
			"progress": [
				{"key": "quoted", "label": _("Quoted"), "done": True, "pct": 100},
				{"key": "ordered", "label": _("Ordered"), "done": ordered, "pct": 50 if doc.status == "Partially Ordered" else 0, "bad": lost or (expired and not ordered), "status": _("lost") if lost else _("expired") if expired and not ordered else None},
			],
			"note": words,
			"actions": acts,
			"docs": docs,
		}

	def list_tabs(self):
		today = nowdate()
		return {
			_("Open"): [["docstatus", "=", 1], ["status", "in", list(OPEN)], ["valid_till", ">=", today]],
			_("Expired"): [["docstatus", "=", 1], ["status", "in", [*OPEN, "Expired"]], ["valid_till", "<", today]],
		}

	def complex(self, doc):
		if why := super().complex(doc):
			return why
		if doc.quotation_to != "Customer":
			return _("It's for a {0}, not a customer.").format(_(doc.quotation_to).lower())
		if len({r.get("warehouse") for r in doc.items}) > 1:
			return _("Its lines come from different warehouses.")
		if any(r.get("is_free_item") for r in doc.items):
			return _("It has free items from a pricing rule.")
		return None


DEF = QuotationForm()
