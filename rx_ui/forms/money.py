"""Taxes and discounts on a simple form (purchase and sales orders, quotations, supplier
invoices), as the desk does them, within what this screen can show faithfully.

Taxes      a tax template of the company (Ghana VAT, none…). Until the person picks one, the
           field follows ERPNext's own choice (the supplier's or customer's, else the company's
           default), so changing the party can change it, as in the desk; "No taxes" is a choice
           of its own. The template's rows are put on the document as they are.
Line       a discount % on a line: the line's price stays the price before discount (ERPNext's
           price list rate) and the rate charged is less the discount. Not on a line whose price
           is fixed (rate_locked: Maintain Same Rate).
Order      a % or an amount off the order, on the net total (before tax), ERPNext's additional
           discount.
Limit      sales (capped): rx_setup's discount limit for this person, shown while typing; the
           server refuses more (rx_setup.discounts, on save).

A document this screen would change by saving (taxes set by hand or different from their
template, a discount on the grand total) stays read only: complex(). A line discounted by an
amount (the desk, ERPNext's Update Items) shows the rate it's charged at, and saves the same.
"""

from __future__ import annotations

from dataclasses import dataclass

import frappe
from frappe import _
from frappe.utils import flt

NONE = "none"  # "No taxes", chosen
TAXES, PCT, AMOUNT = "taxes_and_charges", "additional_discount_percentage", "discount_amount"
ROWS = {"Sales Taxes and Charges Template": "Sales Taxes and Charges", "Purchase Taxes and Charges Template": "Purchase Taxes and Charges"}


@dataclass
class Money:
	taxes: str  # the tax template doctype
	line_discount: bool = True
	order_discount: bool = True
	capped: bool = False  # rx_setup's sales discount limit holds (Sales Order, Quotation)

	def as_dict(self) -> dict:
		return {
			"taxes": True,
			"line_discount": self.line_discount,
			"order_discount": self.order_discount,
			"discount_limit": discount_limit() if self.capped else None,
		}


def discount_limit() -> float | None:
	"""This person's sales discount limit (%), None when not limited (or no rx_setup)."""
	from rx_ui import scope

	if not scope.has_rx():
		return None
	from rx_setup.ui_api.selling import discount_limit as limit

	return limit()


def discount_given(doc) -> float:
	"""The document's discount (%), as rx_setup counts it against the limit."""
	from rx_ui import scope

	if scope.has_rx():
		from rx_setup.ui_api.selling import discount_given as given

		return given(doc)
	return 0.0


# ---- the Taxes field ----------------------------------------------------------------------------
def company_of(values: dict, doc=None) -> str | None:
	wh = values.get("set_warehouse")
	if wh:
		return frappe.db.get_value("Warehouse", wh, "company")
	if doc is not None and doc.get("company"):
		return doc.company
	from rx_ui import scope

	return scope.default_company()


def search(template: str):
	def run(txt, values):
		f = {"disabled": 0}
		company = company_of(values or {})
		if company:
			f["company"] = company
		if txt:
			f["name"] = ("like", f"%{txt}%")
		rows = frappe.get_all(template, f, ["name", "title", "is_default"], order_by="is_default desc, name")
		out = [{"value": NONE, "label": _("No taxes")}] if not txt or txt.lower() in _("No taxes").lower() else []
		return out + [{"value": r.name, "label": r.title or r.name, "description": _("Default") if r.is_default else ""} for r in rows]

	return run


def label(doc, template: str) -> str:
	name = doc.get(TAXES)
	if not name:
		return _("No taxes")
	return frappe.db.get_value(template, name, "title") or name


# ---- reading ------------------------------------------------------------------------------------
def values_of(doc) -> dict:
	return {TAXES: doc.get(TAXES) or NONE, PCT: flt(doc.get(PCT)), AMOUNT: 0 if flt(doc.get(PCT)) else flt(doc.get(AMOUNT))}


def line_of(row, line: dict) -> dict:
	"""The line as the screen edits it: the price before discount, and the discount %."""
	pct = flt(row.get("discount_percentage"))
	if pct and flt(row.get("price_list_rate")):
		line["rate"] = flt(row.price_list_rate)
	line["discount"] = pct
	return line


def totals(doc) -> dict:
	rows = [
		{
			"description": t.description or t.account_head,
			"rate": flt(t.rate),
			"amount": flt(t.get("tax_amount_after_discount_amount") or t.tax_amount),
			"included": bool(t.get("included_in_print_rate")),
			"deducted": t.get("add_deduct_tax") == "Deduct",
		}
		for t in doc.get("taxes") or []
	]
	line_off = sum(flt(r.qty) * flt(r.get("discount_amount")) for r in doc.get("items") or [] if flt(r.get("discount_percentage")))
	return {
		"total": flt(doc.get("total")),
		"line_discount": line_off,
		"discount_amount": flt(doc.get(AMOUNT)),
		"tax_rows": rows,
		"included": any(r["included"] for r in rows),
	}


# ---- building -----------------------------------------------------------------------------------
def check(lines: list[dict], values: dict) -> None:
	for l in lines:
		d = flt(l.get("discount"))
		if d < 0 or d > 100:
			frappe.throw(_("{0}: a discount is between 0 and 100%.").format(l.get("item_name") or l.get("item_code")))
	if not 0 <= flt(values.get(PCT)) <= 100:
		frappe.throw(_("The order discount is between 0 and 100%."))
	if flt(values.get(AMOUNT)) < 0:
		frappe.throw(_("The order discount can't be below 0."))


def apply(money: Money, d, doc, values: dict, lines: list[dict]) -> None:
	"""After the definition's own work: line discounts, the order discount, the taxes; then
	ERPNext's totals."""
	if money.line_discount:
		for row, line in zip(doc.get("items") or [], lines, strict=False):
			if d.rate_locked(row):
				continue
			pct = min(max(flt(line.get("discount")), 0), 100)
			if pct:
				base = flt(row.rate)
				row.price_list_rate = base
				# a typed price above the list's was taken as a margin earlier: it's the price now
				row.margin_type, row.margin_rate_or_amount, row.rate_with_margin = None, 0, base
				row.discount_percentage = pct
				row.rate = flt(base * (1 - pct / 100), row.precision("rate"))
				row.discount_amount = base - row.rate
			elif flt(row.get("discount_percentage")) and not row.get("pricing_rules"):
				row.discount_percentage = 0
				row.discount_amount = 0
	if money.order_discount and (PCT in values or AMOUNT in values):
		doc.apply_discount_on = "Net Total"
		pct, amount = flt(values.get(PCT)), flt(values.get(AMOUNT))
		doc.set(PCT, pct)
		doc.set(AMOUNT, 0 if pct else amount)
	if TAXES in values:
		_taxes(money.taxes, doc, values.get(TAXES))
	if doc.get("cost_center"):
		# the branch's, as on the lines: a template's rows name the company's Main, which staff
		# limited to their branch's cost center may not use (nor would its accounts be the branch's)
		for t in doc.get("taxes") or []:
			t.cost_center = doc.cost_center
	doc.calculate_taxes_and_totals()


def _taxes(template: str, doc, choice) -> None:
	"""None: ERPNext's choice stays (the field follows it until the person picks); NONE: no
	taxes; else that template's rows."""
	if choice in (None, ""):
		return
	if choice == NONE:
		doc.set(TAXES, None)
		doc.set("taxes", [])
		return
	t = frappe.db.get_value(template, choice, ["company", "disabled"], as_dict=True)
	if not t or t.disabled or (doc.get("company") and t.company != doc.company):
		frappe.throw(_("{0} isn't one of {1}'s tax templates.").format(choice, doc.get("company")))
	doc.set(TAXES, choice)
	doc.set("taxes", [])
	for r in _rows(template, choice):
		doc.append("taxes", r)


def _rows(template: str, name: str) -> list[dict]:
	"""The template's rows, as ERPNext's get_taxes_and_charges copies them. Not through it: that
	asks for permission to pick templates, which staff who make orders often lack (ERPNext puts the
	default on without asking either); the template is checked to be one of the company's."""
	from frappe.model import child_table_fields, default_fields

	out = []
	for row in frappe.get_doc(template, name).get("taxes") or []:
		r = row.as_dict()
		for k in (*default_fields, *child_table_fields):
			r.pop(k, None)
		out.append(r)
	return out


# ---- what this screen can't keep ------------------------------------------------------------------
def complex(money: Money, doc) -> str | None:
	if flt(doc.get(AMOUNT)) and doc.get("apply_discount_on") == "Grand Total":
		return _("Its discount is on the grand total.")
	taxes = doc.get("taxes") or []
	if taxes and not doc.get(TAXES):
		return _("Its taxes were set by hand.")
	if doc.get(TAXES):
		tpl = frappe.get_all(ROWS[money.taxes], {"parent": doc.get(TAXES), "parenttype": money.taxes}, ["account_head", "rate", "charge_type"], order_by="idx")
		mine = [(t.account_head, flt(t.rate), t.charge_type) for t in taxes]
		if mine != [(t.account_head, flt(t.rate), t.charge_type) for t in tpl]:
			return _("Its taxes differ from {0}.").format(doc.get(TAXES))
	return None
