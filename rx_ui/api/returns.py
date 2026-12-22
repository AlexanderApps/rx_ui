"""Returns to the customer's account (/rx/return/<invoice>): a credit note against one sale,
made with ERPNext's make_sales_return. No money leaves a till here: cash refunds are made at
the till (POS Next), which records them in its shift. So the walk-in customer's sales (no
account to credit) are refused, and insurer sales (claims to reverse) are left to the desk.

Each returned line goes back on the shelf it was sold from, or, when it isn't fit to sell,
to the branch's not-for-sale (Expired-Damaged) warehouse. POS Settings' return period for the
sale's till applies. The credit note is submitted when the person may submit sales invoices,
otherwise saved as a draft for someone who can.
"""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import cint, date_diff, flt, getdate, nowdate

SI = "Sales Invoice"


def can_return(user: str | None = None) -> bool:
	return bool(frappe.has_permission(SI, "create", user=user or frappe.session.user))


def _mine(warehouse: str | None) -> bool:
	if not warehouse:
		return False
	try:
		from rx_setup.ui_api import scope as rx_scope
	except ImportError:
		return True
	allowed = rx_scope.warehouses()
	return allowed is None or warehouse in allowed


def _unfit_of(warehouse: str) -> str | None:
	try:
		from rx_setup.ui_api.transfers import branch_of, damaged_of
	except ImportError:
		return None
	b = branch_of(warehouse)
	return damaged_of(b) if b else None


def returned_qty(invoice: str, drafts: bool = True) -> dict[str, float]:
	"""{original row: stock qty already returned} (drafts too: a draft waiting to be submitted
	would otherwise let the same goods be returned twice)."""
	out: dict[str, float] = {}
	for r in frappe.db.sql(
		"""select i.sales_invoice_item row, sum(-i.stock_qty) qty
		from `tabSales Invoice Item` i join `tabSales Invoice` s on s.name = i.parent
		where s.return_against = %(inv)s and s.is_return = 1 and s.docstatus in %(ds)s
		group by i.sales_invoice_item""",
		{"inv": invoice, "ds": (0, 1) if drafts else (1,)},
		as_dict=True,
	):
		if r.row:
			out[r.row] = flt(r.qty)
	return out


def qty_left(invoices: list[str]) -> dict[str, float]:
	"""{invoice: stock qty sold that hasn't come back (drafts of returns count as back)}."""
	if not invoices:
		return {}
	sold = dict(
		frappe.db.sql("select parent, sum(stock_qty) from `tabSales Invoice Item` where parent in %(i)s group by parent", {"i": invoices})
	)
	back = dict(
		frappe.db.sql(
			"""select s.return_against, sum(-i.stock_qty) from `tabSales Invoice Item` i join `tabSales Invoice` s on s.name = i.parent
			where s.is_return = 1 and s.docstatus < 2 and s.return_against in %(i)s group by s.return_against""",
			{"i": invoices},
		)
	)
	return {n: flt(sold.get(n)) - flt(back.get(n)) for n in invoices}


def returned_totals(invoices: list[str]) -> dict[str, float]:
	"""{invoice: amount credited by submitted returns}."""
	if not invoices:
		return {}
	return dict(
		frappe.db.sql(
			"""select return_against, sum(-if(rounded_total, rounded_total, grand_total)) from `tabSales Invoice`
			where docstatus = 1 and is_return = 1 and return_against in %(i)s group by return_against""",
			{"i": invoices},
		)
	)


def why_not(inv) -> str | None:
	"""Why this sale can't be returned to the account here (None: it can)."""
	if inv.docstatus != 1 or inv.is_return:
		return _("Only a submitted sale can be returned.")
	from rx_ui.api.customers import walk_in

	if inv.customer == walk_in():
		return _("{0} has no account to credit: refund cash at the till.").format(inv.customer)
	if inv.get("rx_insurer"):
		return _("Insurer sales are returned in the desk (the claim has to be reversed too).")
	if not inv.update_stock:
		return _("This invoice didn't move stock (it was delivered separately): return it in the desk.")
	if inv.pos_profile:
		days = cint(frappe.db.get_value("POS Settings", {"pos_profile": inv.pos_profile}, "return_validity_days"))
		if days and date_diff(nowdate(), getdate(inv.posting_date)) > days:
			return _("Returns are taken within {0} days of the sale; this one was {1} days ago.").format(
				days, date_diff(nowdate(), getdate(inv.posting_date))
			)
	if not any(_mine(r.warehouse) for r in inv.get("items") or []):
		return _("This sale was made at another branch.")
	return None


@frappe.whitelist()
def invoice(name: str) -> dict:
	"""The sale and what can still be returned from it, line by line."""
	if not can_return():
		frappe.throw(_("You can't make returns."), frappe.PermissionError)
	inv = frappe.get_doc(SI, name)
	inv.check_permission("read")
	done = returned_qty(name)
	lines = []
	for r in inv.items:
		left = flt(r.stock_qty) - done.get(r.name, 0)
		lines.append(
			{
				"row": r.name,
				"item_code": r.item_code,
				"item_name": r.item_name,
				"batch_no": r.get("batch_no"),
				"sold": flt(r.stock_qty),
				"returned": done.get(r.name, 0),
				"left": max(left, 0),
				"uom": r.stock_uom,
				"rate": flt(r.net_rate) / (flt(r.conversion_factor) or 1),  # per stock unit
				"warehouse": r.warehouse,
				"unfit_warehouse": _unfit_of(r.warehouse) if r.warehouse else None,
				"mine": _mine(r.warehouse),
			}
		)
	return {
		"name": inv.name,
		"customer": inv.customer,
		"customer_name": inv.customer_name,
		"posting_date": str(inv.posting_date),
		"grand_total": flt(inv.grand_total),
		"outstanding_amount": flt(inv.outstanding_amount),
		"is_pos": inv.is_pos,
		"currency": inv.currency,
		"why_not": why_not(inv),
		"lines": lines,
		"can_submit": bool(frappe.has_permission(SI, "submit")),
	}


def _off_the_till(ret) -> None:
	"""No till shift counts the credit note: POS Next closes a shift with the invoices that
	carry its opening shift, and make_sales_return copies that from a till sale. (The till's
	POS profile may stay: sales reports by till then net the return off that till's sale.)"""
	ret.is_pos = 0
	ret.set("payments", [])
	for f in ("posa_pos_opening_shift", "posa_is_printed"):
		if ret.meta.has_field(f):
			ret.set(f, None if f == "posa_pos_opening_shift" else 0)


@frappe.whitelist()
def make(invoice: str, lines, reason: str | None = None) -> dict:
	"""A credit note for the chosen lines: [{row, qty (stock units), unfit}]."""
	from erpnext.accounts.doctype.sales_invoice.sales_invoice import make_sales_return

	if not can_return():
		frappe.throw(_("You can't make returns."), frappe.PermissionError)
	lines = json.loads(lines) if isinstance(lines, str) else (lines or [])
	inv = frappe.get_doc(SI, invoice)
	inv.check_permission("read")
	msg = why_not(inv)
	if msg:
		frappe.throw(msg)
	want = {}
	for l in lines:
		q = flt(l.get("qty"))
		if q > 0:
			want[l.get("row")] = (q, bool(l.get("unfit")))
	if not want:
		frappe.throw(_("Choose what's coming back."))
	if not (reason or "").strip():
		frappe.throw(_("Say why it's being returned."))

	original = {r.name: r for r in inv.items}
	done = returned_qty(invoice)
	for row, (q, _unfit) in want.items():
		r = original.get(row)
		if not r:
			frappe.throw(_("That line isn't on {0}.").format(invoice))
		if not _mine(r.warehouse):
			frappe.throw(_("Row {0}: sold from {1}, not one of your branches.").format(r.idx, r.warehouse))
		left = flt(r.stock_qty) - done.get(row, 0)
		if q > left + 1e-9:
			frappe.throw(_("Row {0}: {1} can't take back more than {2} {3}.").format(r.idx, r.item_name, frappe.format(left), r.stock_uom))

	ret = make_sales_return(invoice)
	keep = []
	for d in ret.items:
		if d.sales_invoice_item not in want:
			continue
		q, unfit = want[d.sales_invoice_item]
		cf = flt(d.conversion_factor) or 1
		d.qty = -q / cf
		d.stock_qty = -q
		if unfit:
			to = _unfit_of(d.warehouse)
			if not to:
				frappe.throw(_("{0} has no not-for-sale warehouse to put unfit stock in.").format(d.warehouse))
			d.warehouse = to
		keep.append(d)
	ret.items = keep
	for i, d in enumerate(ret.items, 1):
		d.idx = i
	# to the account, not out of a till
	ret.is_pos = 0
	ret.pos_profile = None
	ret.set("payments", [])
	ret.update_outstanding_for_self = 0 if flt(inv.outstanding_amount) > 0 else 1
	ret.remarks = _("Returned: {0}").format(reason.strip())
	# the credit is what the lines are worth: no rounding to the cash unit, unless the sale was rounded
	if not flt(inv.get("rounding_adjustment")):
		ret.disable_rounded_total = 1
	ret.set_missing_values()
	_off_the_till(ret)
	ret.calculate_taxes_and_totals()
	ret.insert()
	submitted = False
	if frappe.has_permission(SI, "submit", doc=ret):
		ret.submit()
		submitted = True
	return {"name": ret.name, "submitted": submitted, "amount": -flt(ret.rounded_total or ret.grand_total), "customer": ret.customer}
