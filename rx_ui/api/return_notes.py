"""Returns made (/rx/returns): what has come back from customers and gone back to suppliers, so
the returns behind the sales and purchase figures can be seen — newest first, a page at a time,
over a period, by party, number or the sale / delivery it was against.

From customers: credit notes (Sales Invoices that are returns) from the person's warehouses,
refunded at the till (POS Next) or credited to the account (Return to account). To suppliers:
goods returns (Purchase Receipts that are returns) from the person's warehouses (and their
Expired-Damaged ones), and debit notes
(Purchase Invoices that are returns). Drafts waiting for a manager show as drafts. What a person
may read is ERPNext's own (frappe.get_list), branch cost centres included.
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, nowdate

from rx_ui import scope
from rx_ui.api import docs

SI, PR, PI = "Sales Invoice", "Purchase Receipt", "Purchase Invoice"
PAGE = 30
PERIODS = {"30": 30, "90": 90, "365": 365, "all": None}


def can_customers(user: str | None = None) -> bool:
	return bool(frappe.has_permission(SI, "read", user=user or frappe.session.user))


def can_suppliers(user: str | None = None) -> bool:
	user = user or frappe.session.user
	return bool(frappe.has_permission(PR, "read", user=user) or frappe.has_permission(PI, "read", user=user))


def can_use(user: str | None = None) -> bool:
	return can_customers(user) or can_suppliers(user)


def _reason(remarks: str | None) -> str:
	"""The reason as Return to account / Return to supplier wrote it, else the remarks."""
	r = (remarks or "").strip()
	for lead in ("Returned to supplier: ", "Returned: "):
		if r.startswith(lead):
			return r[len(lead) :]
	return "" if r in ("No Remarks", _("No Remarks")) else r


def _filters(dt: str, days: int | None, txt: str, warehouses: list[str] | None) -> tuple[list, list | None]:
	f = [[dt, "is_return", "=", 1], [dt, "docstatus", "<", 2]]
	if days:
		f.append([dt, "posting_date", ">=", add_days(nowdate(), -days)])
	if warehouses is not None:
		f.append([f"{dt} Item", "warehouse", "in", warehouses or [""]])
	party = "customer" if dt == SI else "supplier"
	or_f = None
	if txt:
		like = f"%{txt}%"
		or_f = [[dt, "name", "like", like], [dt, f"{party}_name" if dt == SI else "supplier_name", "like", like], [dt, "return_against", "like", like], [dt, party, "like", like]]
	return f, or_f


def _rows(dt: str, days, txt, warehouses, start: int, limit: int) -> list[dict]:
	f, or_f = _filters(dt, days, txt, warehouses)
	party = "customer" if dt == SI else "supplier"
	fields = ["name", "posting_date", party, f"{party}_name", "grand_total", "currency", "return_against", "remarks", "docstatus", "status", "creation"]
	if dt == SI:
		fields.append("is_pos")
	rows = frappe.get_list(dt, filters=f, or_filters=or_f, fields=fields, order_by="posting_date desc, creation desc", limit_start=start, limit_page_length=limit, distinct=True)
	out = []
	for r in rows:
		lk = docs.link(dt, r.name) or {}
		out.append(
			{
				"doctype": dt,
				"name": r.name,
				"date": str(r.posting_date),
				"party": r.get(party),
				"party_name": r.get(f"{party}_name") or r.get(party),
				"amount": abs(flt(r.grand_total)),
				"currency": r.currency,
				"against": r.return_against,
				"against_to": (docs.link(dt, r.return_against) or {}).get("to") if r.return_against else None,
				"reason": _reason(r.remarks),
				"draft": r.docstatus == 0,
				"status": r.status,
				"kind": (_("At the till") if r.get("is_pos") else _("To the account")) if dt == SI else (_("Goods back") if dt == PR else _("Debit note")),
				"to": lk.get("to"),
				"href": lk.get("href"),
				"_sort": (str(r.posting_date), str(r.creation)),
			}
		)
	return out


def _total(dt: str, days, txt, warehouses) -> tuple[int, float]:
	f, or_f = _filters(dt, days, txt, warehouses)
	names = frappe.get_list(dt, filters=f + [[dt, "docstatus", "=", 1]], or_filters=or_f, pluck="name", limit_page_length=0, distinct=True)
	if not names:
		return 0, 0.0
	total = frappe.db.sql(f"select sum(abs(grand_total)) from `tab{dt}` where name in %(n)s", {"n": names})[0][0]  # noqa: S608 -- doctype from a fixed set
	return len(names), flt(total)


@frappe.whitelist()
def overview(kind: str = "customers", period: str = "30", txt: str = "", start: int = 0) -> dict:
	"""kind: customers | suppliers; period: 30 | 90 | 365 | all (days)."""
	if not can_use():
		frappe.throw(_("You can't see returns."), frappe.PermissionError)
	if period not in PERIODS:
		frappe.throw(_("No such period: {0}").format(period))
	days = PERIODS[period]
	txt = (txt or "").strip()
	start = max(cint(start), 0)
	# a return may go to or leave from a branch's Expired-Damaged warehouse (not fit to sell)
	from rx_ui.api.supplier_returns import _places

	mine = list(_places()[0])
	kinds = {"customers": can_customers(), "suppliers": can_suppliers()}
	if kind not in kinds:
		frappe.throw(_("No such list: {0}").format(kind))
	if not kinds[kind]:
		kind = next(k for k, ok in kinds.items() if ok)
	totals = []
	if kind == "customers":
		rows = _rows(SI, days, txt, mine, start, PAGE + 1)
		n, v = _total(SI, days, txt, mine)
		totals.append({"label": _("Credit notes"), "count": n, "value": v})
	else:
		# both lists newest first, merged: each fetched up to this page's end, then cut
		dts = [d for d in (PR, PI) if frappe.has_permission(d, "read")]
		rows = []
		for dt in dts:
			# debit notes needn't move stock, so they aren't held to warehouses
			rows += _rows(dt, days, txt, mine if dt == PR else None, 0, start + PAGE + 1)
			n, v = _total(dt, days, txt, mine if dt == PR else None)
			totals.append({"label": _("Goods returns") if dt == PR else _("Debit notes"), "count": n, "value": v})
		rows.sort(key=lambda r: r["_sort"], reverse=True)
		rows = rows[start:]
	more = len(rows) > PAGE
	rows = rows[:PAGE]
	for r in rows:
		r.pop("_sort", None)
	cur = frappe.get_cached_value("Company", scope.default_company(), "default_currency") if scope.default_company() else None
	return {"kind": kind, "kinds": kinds, "rows": rows, "more": more, "totals": totals, "currency": cur}
