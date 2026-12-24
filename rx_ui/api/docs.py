"""Read-only views (/rx/doc/<doctype>/<name>): a sale, a credit note, a supplier invoice, a
delivery received, goods delivered to a customer, a payment, a stock movement, as the person needs to see it: who, when,
the lines (item, batch, quantity, price), the totals and what's paid or owed, and the
documents it's linked to (each opening here too). Print, PDF and "Open in the desk" for the
rest. Changing it is the desk's; cancel, delete and amend are rx_ui.api.doc_actions'.

The person's own read permission applies (frappe's, with their branch limits).
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import cint, flt

SLUGS = {
	"sales-invoice": "Sales Invoice",
	"purchase-invoice": "Purchase Invoice",
	"purchase-receipt": "Purchase Receipt",
	"payment-entry": "Payment Entry",
	"stock-entry": "Stock Entry",
	"delivery-note": "Delivery Note",
}
DOCTYPES = {v: k for k, v in SLUGS.items()}


def link(doctype: str, name: str | None) -> dict | None:
	"""Where a document opens: here when it has a view, else the desk."""
	if not name:
		return None
	slug = DOCTYPES.get(doctype)
	if slug:
		return {"label": name, "doctype": doctype, "to": f"/doc/{slug}/{frappe.utils.quote(name)}"}
	if doctype == "Pick List":
		return {"label": name, "doctype": doctype, "to": f"/pick-lists/{frappe.utils.quote(name)}"}
	form = {"Quotation": "quotation", "Sales Order": "sales_order", "Purchase Order": "purchase_order", "Material Request": "material_request"}.get(doctype)
	if form:
		return {"label": name, "doctype": doctype, "to": f"/f/{form}/{frappe.utils.quote(name)}"}
	return {"label": name, "doctype": doctype, "href": f"/app/{frappe.scrub(doctype).replace('_', '-')}/{frappe.utils.quote(name)}"}


def _batches(row) -> str | None:
	if row.get("batch_no"):
		return row.batch_no
	b = row.get("serial_and_batch_bundle")
	if not b:
		return None
	got = frappe.get_all("Serial and Batch Entry", {"parent": b}, ["batch_no", "qty"])
	return ", ".join(sorted({g.batch_no for g in got if g.batch_no})) or None


def _status(doc) -> str:
	if doc.docstatus == 0:
		return "Draft"
	if doc.docstatus == 2:
		return "Cancelled"
	return doc.get("status") or "Submitted"


def _items(doc, rate_field: str = "rate", amount_field: str = "amount") -> list[dict]:
	out = []
	for r in doc.get("items") or []:
		out.append(
			{
				"item_code": r.item_code,
				"item_name": r.item_name or r.item_code,
				"qty": flt(r.qty),
				"uom": r.uom or r.get("stock_uom"),
				"rate": flt(r.get(rate_field)),
				"amount": flt(r.get(amount_field)),
				"batch": _batches(r),
				"expiry": str(frappe.db.get_value("Batch", r.batch_no, "expiry_date") or "") if r.get("batch_no") else None,
				"from": r.get("s_warehouse"),
				"to": r.get("t_warehouse") or (r.get("warehouse") if doc.doctype == "Purchase Receipt" or (doc.doctype == "Purchase Invoice" and doc.get("update_stock")) else None),
				"rejected": flt(r.get("rejected_qty")),
			}
		)
	return out


def _taxes(doc) -> list[dict]:
	return [{"label": t.description or t.account_head, "amount": flt(t.tax_amount)} for t in doc.get("taxes") or [] if flt(t.tax_amount)]


def _sales_invoice(doc) -> dict:
	links = []
	if doc.is_return and doc.return_against:
		links.append({"role": _("Return of"), **link("Sales Invoice", doc.return_against)})
	for r in frappe.get_all("Sales Invoice", {"return_against": doc.name, "docstatus": 1}, pluck="name"):
		links.append({"role": _("Returned in"), **link("Sales Invoice", r)})
	orders = sorted({r.sales_order for r in doc.items if r.get("sales_order")})
	links += [{"role": _("Order"), **link("Sales Order", o)} for o in orders]
	notes = sorted({r.delivery_note for r in doc.items if r.get("delivery_note")})
	links += [{"role": _("Delivered in"), **link("Delivery Note", n)} for n in notes]
	return {
		"party": {"label": doc.customer_name, "to": f"/customers/{frappe.utils.quote(doc.customer)}"} if doc.customer else None,
		"party_role": _("Customer"),
		"date": str(doc.posting_date),
		"time": str(doc.posting_time or "")[:5],
		"title": _("Credit note") if doc.is_return else _("Sale"),
		"lines": _items(doc),
		"totals": [
			{"label": _("Net"), "amount": flt(doc.net_total)},
			*[{"label": t["label"], "amount": t["amount"]} for t in _taxes(doc)],
			*([{"label": _("Discount"), "amount": -flt(doc.discount_amount)}] if flt(doc.discount_amount) else []),
			{"label": _("Total"), "amount": flt(doc.rounded_total or doc.grand_total), "strong": True},
		],
		"payments": [{"label": p.mode_of_payment, "amount": flt(p.amount)} for p in doc.get("payments") or [] if flt(p.amount)],
		"outstanding": flt(doc.outstanding_amount),
		"extra": [
			x
			for x in (
				{"label": _("Till"), "value": doc.get("pos_profile")} if doc.get("pos_profile") else None,
				{"label": _("Sold by"), "value": frappe.utils.get_fullname(doc.owner)},
				{"label": _("Due"), "value": str(doc.due_date)} if flt(doc.outstanding_amount) > 0 and doc.due_date else None,
				{"label": _("Remarks"), "value": doc.remarks} if doc.get("remarks") and doc.remarks != "No Remarks" else None,
			)
			if x
		],
		"links": links,
	}


def _purchase(doc) -> dict:
	links = []
	pos = sorted({r.purchase_order for r in doc.items if r.get("purchase_order")})
	links += [{"role": _("Order"), **link("Purchase Order", p)} for p in pos]
	if doc.doctype == "Purchase Invoice":
		prs = sorted({r.purchase_receipt for r in doc.items if r.get("purchase_receipt")})
		links += [{"role": _("Received in"), **link("Purchase Receipt", p)} for p in prs]
	else:
		pis = frappe.get_all("Purchase Invoice Item", {"purchase_receipt": doc.name, "docstatus": 1}, pluck="parent", distinct=True)
		links += [{"role": _("Invoice"), **link("Purchase Invoice", p)} for p in sorted(set(pis))]
	if doc.get("is_return") and doc.get("return_against"):
		links.append({"role": _("Return of"), **link(doc.doctype, doc.return_against)})
	out = {
		"party": {"label": doc.supplier_name, "to": f"/suppliers/{frappe.utils.quote(doc.supplier)}"} if doc.supplier else None,
		"party_role": _("Supplier"),
		"date": str(doc.posting_date),
		"title": _("Supplier invoice") if doc.doctype == "Purchase Invoice" else _("Delivery received"),
		"lines": _items(doc),
		"totals": [
			{"label": _("Net"), "amount": flt(doc.net_total)},
			*[{"label": t["label"], "amount": t["amount"]} for t in _taxes(doc)],
			{"label": _("Total"), "amount": flt(doc.rounded_total or doc.grand_total), "strong": True},
		],
		"payments": [],
		"outstanding": flt(doc.get("outstanding_amount")) if doc.doctype == "Purchase Invoice" else None,
		"extra": [
			x
			for x in (
				{"label": _("Their invoice no."), "value": doc.get("bill_no")} if doc.get("bill_no") else None,
				{"label": _("Their delivery note"), "value": doc.get("supplier_delivery_note")} if doc.get("supplier_delivery_note") else None,
				{"label": _("Due"), "value": str(doc.due_date)} if doc.get("due_date") and flt(doc.get("outstanding_amount")) > 0 else None,
				{"label": _("Into"), "value": doc.get("set_warehouse")} if doc.get("set_warehouse") else None,
				{"label": _("Received by") if doc.doctype == "Purchase Receipt" else _("Entered by"), "value": frappe.utils.get_fullname(doc.owner)},
			)
			if x
		],
		"links": links,
	}
	return out


def _delivery_note(doc) -> dict:
	"""Goods delivered to a customer (stock out); invoiced from it, or on its order."""
	links = [{"role": _("Order"), **link("Sales Order", o)} for o in sorted({r.against_sales_order for r in doc.items if r.get("against_sales_order")})]
	sis = frappe.get_all("Sales Invoice Item", {"delivery_note": doc.name, "docstatus": 1}, pluck="parent", distinct=True)
	links += [{"role": _("Invoice"), **link("Sales Invoice", x)} for x in sorted(set(sis))]
	if doc.get("is_return") and doc.get("return_against"):
		links.append({"role": _("Return of"), **link("Delivery Note", doc.return_against)})
	return {
		"party": {"label": doc.customer_name, "to": f"/customers/{frappe.utils.quote(doc.customer)}"} if doc.customer else None,
		"party_role": _("Customer"),
		"date": str(doc.posting_date),
		"time": str(doc.posting_time or "")[:5],
		"title": _("Goods returned") if doc.is_return else _("Goods delivered"),
		"lines": _items(doc),
		"totals": [
			{"label": _("Net"), "amount": flt(doc.net_total)},
			*[{"label": t["label"], "amount": t["amount"]} for t in _taxes(doc)],
			{"label": _("Total"), "amount": flt(doc.rounded_total or doc.grand_total), "strong": True},
		],
		"payments": [],
		"outstanding": None,
		"extra": [
			x
			for x in (
				{"label": _("From"), "value": doc.get("set_warehouse")} if doc.get("set_warehouse") else None,
				{"label": _("Invoiced"), "value": f"{flt(doc.per_billed):g}%"},
				{"label": _("Delivered by"), "value": frappe.utils.get_fullname(doc.owner)},
			)
			if x
		],
		"links": links,
	}


def _payment(doc) -> dict:
	party_to = None
	if doc.party_type == "Customer":
		party_to = f"/customers/{frappe.utils.quote(doc.party)}"
	elif doc.party_type == "Supplier":
		party_to = f"/suppliers/{frappe.utils.quote(doc.party)}"
	refs = [
		{"role": f"{r.reference_doctype} · {frappe.format(flt(r.allocated_amount), 'Currency')}", **link(r.reference_doctype, r.reference_name)}
		for r in doc.get("references") or []
	]
	return {
		"party": {"label": doc.party_name or doc.party, "to": party_to} if doc.party else None,
		"party_role": _(doc.party_type) if doc.party_type else None,
		"date": str(doc.posting_date),
		"title": _("Payment received") if doc.payment_type == "Receive" else _("Payment made") if doc.payment_type == "Pay" else _("Money moved"),
		"lines": [],
		"totals": [{"label": _("Amount"), "amount": flt(doc.paid_amount), "strong": True}],
		"payments": [{"label": doc.mode_of_payment or doc.paid_to, "amount": flt(doc.paid_amount)}],
		"outstanding": None,
		"extra": [
			x
			for x in (
				{"label": _("Reference"), "value": doc.reference_no} if doc.reference_no else None,
				{"label": _("Unallocated"), "value": frappe.format(flt(doc.unallocated_amount), "Currency")} if flt(doc.unallocated_amount) else None,
				{"label": _("Entered by"), "value": frappe.utils.get_fullname(doc.owner)},
				{"label": _("Remarks"), "value": doc.remarks} if doc.get("remarks") and not doc.remarks.startswith("Amount ") else None,
			)
			if x
		],
		"links": refs,
	}


def _stock_entry(doc) -> dict:
	links = []
	if doc.get("outgoing_stock_entry"):
		links.append({"role": _("Sent in"), **link("Stock Entry", doc.outgoing_stock_entry)})
	for r in frappe.get_all("Stock Entry", {"outgoing_stock_entry": doc.name, "docstatus": 1}, pluck="name"):
		links.append({"role": _("Received in"), **link("Stock Entry", r)})
	mrs = sorted({r.material_request for r in doc.items if r.get("material_request")})
	links += [{"role": _("Request"), **link("Material Request", m)} for m in mrs]
	return {
		"party": None,
		"party_role": None,
		"date": str(doc.posting_date),
		"time": str(doc.posting_time or "")[:5],
		"title": _(doc.stock_entry_type or doc.purpose),
		"lines": _items(doc, "basic_rate", "basic_amount"),
		"totals": [{"label": _("Value"), "amount": flt(doc.total_outgoing_value or doc.total_incoming_value), "strong": True}],
		"payments": [],
		"outstanding": None,
		"extra": [
			x
			for x in (
				{"label": _("From"), "value": doc.from_warehouse} if doc.get("from_warehouse") else None,
				{"label": _("To"), "value": doc.to_warehouse} if doc.get("to_warehouse") else None,
				{"label": _("By"), "value": frappe.utils.get_fullname(doc.owner)},
				{"label": _("Remarks"), "value": doc.remarks} if doc.get("remarks") else None,
			)
			if x
		],
		"links": links,
	}


SHAPES = {
	"Sales Invoice": _sales_invoice,
	"Purchase Invoice": _purchase,
	"Purchase Receipt": _purchase,
	"Payment Entry": _payment,
	"Stock Entry": _stock_entry,
	"Delivery Note": _delivery_note,
}


@frappe.whitelist()
def get(doctype: str, name: str) -> dict:
	doctype = SLUGS.get(doctype, doctype)
	if doctype not in SHAPES:
		frappe.throw(_("{0} can't be shown here.").format(doctype))
	if not frappe.db.exists(doctype, name):
		frappe.throw(_("{0} {1} not found").format(_(doctype), name), frappe.DoesNotExistError)
	doc = frappe.get_doc(doctype, name)
	if not frappe.has_permission(doctype, "read", doc=doc):
		frappe.clear_messages()
		frappe.throw(_("You can't see {0}: it's outside the branches or accounts you work with.").format(name), frappe.PermissionError)
	from rx_ui.api.doc_actions import actions_of

	q = f"doctype={frappe.utils.quote(doctype)}&name={frappe.utils.quote(name)}"
	slug = DOCTYPES[doctype]
	return {
		"doctype": doctype,
		"name": doc.name,
		"status": _status(doc),
		"docstatus": doc.docstatus,
		"is_return": cint(doc.get("is_return")),
		"currency": doc.get("currency") or frappe.get_cached_value("Company", doc.company, "default_currency"),
		"company": doc.company,
		**SHAPES[doctype](doc),
		"desk_url": f"/app/{slug}/{frappe.utils.quote(name)}",
		"print_url": f"/printview?{q}&trigger_print=1",
		"pdf_url": f"/api/method/frappe.utils.print_format.download_pdf?{q}",
		"modified": str(doc.modified),
		# cancel, delete, amend… as this person may (rx_ui.api.doc_actions)
		"actions": actions_of(doc),
	}
