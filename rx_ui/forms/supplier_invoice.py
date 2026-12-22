"""Supplier invoice (Purchase Invoice): the supplier's bill, usually for a delivery
already received (its receipt fills the lines). Taxes come from ERPNext's defaults
(the supplier's or the company's template); anything else is done in the desk."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import flt, nowdate

from rx_ui import scope
from rx_ui.forms.base import Definition, Field, Lines

PR = "Purchase Receipt"


def _suppliers(txt, values):
	or_f = [["name", "like", f"%{txt}%"], ["supplier_name", "like", f"%{txt}%"]] if txt else None
	rows = frappe.get_list("Supplier", filters={"disabled": 0}, or_filters=or_f, fields=["name", "supplier_name"], order_by="supplier_name asc", limit_page_length=20)
	return [{"value": r.name, "label": r.supplier_name or r.name} for r in rows]


def _receipts(txt, values):
	if not values.get("supplier"):
		return []
	f = {"supplier": values["supplier"], "docstatus": 1, "per_billed": ("<", 100), "is_return": 0, "status": ("not in", ["Closed"])}
	if txt:
		f["name"] = ("like", f"%{txt}%")
	rows = frappe.get_list(PR, filters=f, fields=["name", "posting_date", "grand_total", "currency", "supplier_delivery_note"], order_by="posting_date desc", limit_page_length=20)
	return [
		{
			"value": r.name,
			"label": r.name,
			"description": " · ".join(x for x in (frappe.format(r.posting_date, "Date"), frappe.format(r.grand_total, {"fieldtype": "Currency", "options": "currency"}, doc=r), r.supplier_delivery_note) if x),
		}
		for r in rows
	]


def _warehouses(txt, values):
	t = (txt or "").lower()
	return [{"value": w["name"], "label": w["label"]} for w in scope.my_warehouses() if t in w["name"].lower() or t in w["label"].lower()]


def fixed_rates() -> bool:
	"""Buying Settings → Maintain Same Rate: a line billed from a receipt or order keeps its price."""
	return bool(frappe.db.get_single_value("Buying Settings", "maintain_same_rate"))


def _linked(line) -> bool:
	return bool(line.get("pr_detail") or line.get("po_detail"))


def receipt_required() -> bool:
	"""rx_setup's purchasing flow bills deliveries received only (receipt required)."""
	if not scope.has_rx():
		return frappe.db.get_single_value("Buying Settings", "pr_required") == "Yes"
	from rx_setup.ui_api.purchasing import settings

	eff = settings()
	return bool(eff and eff.get("receipt_required"))


def _updates_stock() -> bool:
	if not scope.has_rx():
		return False
	from rx_setup.ui_api.purchasing import settings

	eff = settings()
	return bool(eff and eff.get("invoice_updates_stock") and not eff.get("receipt_required"))


class SupplierInvoice(Definition):
	key = "supplier_invoice"
	doctype = "Purchase Invoice"
	label = "Supplier invoice"
	description = "Record a supplier's bill, from a delivery received"
	icon = "receipt"
	section = "Buy"
	title_field = "supplier_name"
	list_fields = (("bill_no", "Their invoice no.", "data"), ("posting_date", "Date", "date"), ("grand_total", "Total", "currency"), ("status", "Status", "data"))
	lines = Lines(
		rate=True,
		item_filters={"is_purchase_item": 1},
		link_keys=("purchase_receipt", "pr_detail", "purchase_order", "po_detail"),
		empty_text="Choose the delivery received, or add the items billed.",
	)
	new_label = "New supplier invoice"
	skip_extras = ("set_warehouse", "rejected_warehouse")  # where goods go: this form decides

	def fields(self):
		out = [
			Field("supplier", "Supplier", "link", required=True, options="Supplier", search=_suppliers),
			Field(
				"rx_receipt",
				"Delivery received",
				"link",
				options=PR,
				required=receipt_required(),
				search=_receipts,
				fills_lines=True,
				description="Its lines and prices fill the invoice.",
				show_if={"field": "supplier", "set": True},
			),
			Field("bill_no", "Their invoice no.", "data", required=True),
			Field("bill_date", "Their invoice date", "date"),
			Field("posting_date", "Date", "date", required=True, default=lambda d: nowdate()),
		]
		if _updates_stock():
			out.append(
				Field(
					"set_warehouse",
					"Goods into",
					"link",
					options="Warehouse",
					search=_warehouses,
					default=lambda d: scope.default_warehouse([w["name"] for w in scope.my_warehouses()]),
					description="Not used for a delivery already received.",
					show_if={"field": "rx_receipt", "set": False},
				)
			)
		return out

	def rate_locked(self, row) -> bool:
		return fixed_rates() and _linked(row)

	def lines_of(self, doc):
		out = super().lines_of(doc)
		if fixed_rates():
			for line in out:
				line["rate_locked"] = _linked(line)
		return out

	def values_of(self, doc):
		v = super().values_of(doc)
		v["rx_receipt"] = next((r.purchase_receipt for r in doc.items if r.get("purchase_receipt")), None)
		return v

	def fill(self, fieldname, value, values):
		if fieldname != "rx_receipt" or not value:
			return []
		from erpnext.stock.doctype.purchase_receipt.purchase_receipt import make_purchase_invoice

		pr = frappe.get_doc(PR, value)
		pr.check_permission("read")
		inv = make_purchase_invoice(value)
		return [
			{
				"item_code": r.item_code,
				"item_name": r.item_name,
				"qty": flt(r.qty),
				"uom": r.uom,
				"rate": flt(r.rate),
				"rate_locked": fixed_rates(),
				**{k: r.get(k) for k in self.lines.link_keys},
			}
			for r in inv.items
		]

	def new_doc(self, values, lines):
		pr = values.get("rx_receipt")
		if pr:
			from erpnext.stock.doctype.purchase_receipt.purchase_receipt import make_purchase_invoice

			frappe.get_doc(PR, pr).check_permission("read")
			return make_purchase_invoice(pr)
		doc = frappe.new_doc(self.doctype)
		doc.company = scope.default_company()
		return doc

	def apply_lines(self, doc, values, lines):
		"""From a receipt: the mapper's rows (accounts, batches, taxes kept), held to the
		lines sent; otherwise rows by name as usual."""
		mapped = {r.get("pr_detail"): r for r in doc.items if r.get("pr_detail")}
		if not doc.is_new() or not values.get("rx_receipt"):
			return super().apply_lines(doc, values, lines)
		rows = []
		for line in lines:
			src = mapped.get(line.get("pr_detail"))
			if not src:
				frappe.throw(_("{0} isn't on {1}.").format(line.get("item_name") or line.get("item_code"), values["rx_receipt"]))
			row = src.as_dict()
			row.update({"name": None, "idx": None, "qty": flt(line.get("qty"))})
			if not fixed_rates() and line.get("rate") is not None:
				row["rate"] = flt(line.get("rate"))
			rows.append(row)
		doc.set("items", rows)

	def complete(self, doc, values, lines):
		if values.get("rx_receipt"):
			doc.update_stock = 0
		else:
			doc.update_stock = 1 if _updates_stock() and doc.get("set_warehouse") else 0
			if doc.update_stock and doc.set_warehouse not in {w["name"] for w in scope.my_warehouses()}:
				frappe.throw(_("You can't receive into {0}.").format(doc.set_warehouse), frappe.PermissionError)
			for r in doc.items:
				if doc.update_stock:
					r.warehouse = doc.set_warehouse
		doc.set_missing_values()
		for r, line in zip(doc.items, lines, strict=False):
			if fixed_rates() and _linked(r):
				continue  # the receipt's price (Maintain Same Rate)
			if line.get("rate") is not None:
				r.rate = flt(line.get("rate"))
				r.price_list_rate = r.price_list_rate or r.rate
		doc.calculate_taxes_and_totals()

	def complex(self, doc):
		if why := super().complex(doc):
			return why
		if doc.is_return:
			return _("It's a debit note (a return).")
		if flt(doc.get("discount_amount")) or flt(doc.get("additional_discount_percentage")):
			return _("It has an extra discount.")
		if doc.get("advances") and any(flt(a.allocated_amount) for a in doc.advances):
			return _("It uses advance payments.")
		if doc.taxes and not doc.taxes_and_charges:
			return _("Its taxes were set by hand.")
		if doc.taxes_and_charges:
			tpl = frappe.get_all("Purchase Taxes and Charges", {"parent": doc.taxes_and_charges, "parenttype": "Purchase Taxes and Charges Template"}, ["account_head", "rate"], order_by="idx")
			mine = [(t.account_head, flt(t.rate)) for t in doc.taxes]
			if mine != [(t.account_head, flt(t.rate)) for t in tpl]:
				return _("Its taxes differ from {0}.").format(doc.taxes_and_charges)
		if doc.update_stock and len({r.warehouse for r in doc.items}) > 1:
			return _("Its goods go to more than one warehouse.")
		return None


DEF = SupplierInvoice()
