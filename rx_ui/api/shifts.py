"""Tills and shifts (/rx/shifts), with POS Next: the tills open now and the shifts closed
lately, each closing's count against what was expected, by way of payment.

open        shifts not yet closed (POS Opening Shift), with what they've sold so far; one
            from an earlier day is flagged (a till left open)
closings    submitted POS Closing Shifts of the last days, with the difference (counted
            minus expected) over all ways of payment: short, over or balanced
closing     one closing: by way of payment (opening float, expected, counted, difference),
            sales, returns, credit sales, expenses
close       a manager closes a till left open, as the cashier would at the till (POS Next's
            own closing: expected from the shift's sales, payments and expenses; the
            counted amounts typed here). Sales held as drafts on that till are deleted,
            as when the cashier closes.

Managers only (Rx Home's Manage roles), and only what POS Next's permissions show them.
"""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, get_datetime, getdate, nowdate

OPENING = "POS Opening Shift"
CLOSING = "POS Closing Shift"
MANAGER_ROLES = {"System Manager", "Rx Setup Manager", "Nexus POS Manager", "Stock Manager", "Sales Manager", "Purchase Manager", "Accounts Manager"}
DAYS = 14


def can_use(user: str | None = None) -> bool:
	user = user or frappe.session.user
	if "pos_next" not in frappe.get_installed_apps() or not frappe.db.exists("DocType", CLOSING):
		return False
	return bool(MANAGER_ROLES & set(frappe.get_roles(user))) and bool(frappe.has_permission(CLOSING, "read", user=user))


def can_close(user: str | None = None) -> bool:
	return can_use(user) and bool(frappe.has_permission(CLOSING, "create", user=user or frappe.session.user))


def _need() -> None:
	if not can_use():
		frappe.throw(_("Tills and shifts are for managers."), frappe.PermissionError)


def _names(users) -> dict:
	return dict(frappe.get_all("User", {"name": ("in", list(users) or [""])}, ["name", "full_name"], as_list=True))


def _currency() -> str | None:
	from rx_ui import scope

	co = scope.default_company()
	return frappe.get_cached_value("Company", co, "default_currency") if co else None


@frappe.whitelist()
def overview(days: int = DAYS, only_differences: int = 0) -> dict:
	_need()
	today = getdate(nowdate())
	opens = frappe.get_list(OPENING, {"status": "Open", "docstatus": 1}, ["name", "pos_profile", "user", "period_start_date"], order_by="period_start_date asc", limit_page_length=50)
	sold = {}
	if opens:
		for r in frappe.db.sql(
			"""select posa_pos_opening_shift s, count(*) n, sum(base_grand_total) amt from `tabSales Invoice`
			where docstatus = 1 and posa_pos_opening_shift in %(s)s group by posa_pos_opening_shift""",
			{"s": [o.name for o in opens]},
			as_dict=True,
		):
			sold[r.s] = r
	closings = frappe.get_list(
		CLOSING,
		{"docstatus": 1, "period_end_date": (">=", add_days(today, -cint(days or DAYS)))},
		["name", "pos_profile", "user", "period_start_date", "period_end_date", "grand_total"],
		order_by="period_end_date desc",
		limit_page_length=100,
	)
	diff = {}
	if closings:
		for r in frappe.db.sql(
			"""select parent, sum(difference) d, sum(abs(difference)) a from `tabPOS Closing Shift Detail`
			where parenttype = 'POS Closing Shift' and parent in %(p)s group by parent""",
			{"p": [c.name for c in closings]},
			as_dict=True,
		):
			diff[r.parent] = r
	names = _names({o.user for o in opens} | {c.user for c in closings})
	out_open = [
		{
			"name": o.name,
			"till": o.pos_profile,
			"cashier": names.get(o.user) or o.user,
			"since": str(get_datetime(o.period_start_date)),
			"stale": getdate(o.period_start_date) < today,
			"sales": cint((sold.get(o.name) or {}).get("n")),
			"amount": flt((sold.get(o.name) or {}).get("amt")),
		}
		for o in opens
	]
	out_closed = []
	for c in closings:
		d = diff.get(c.name) or frappe._dict(d=0, a=0)
		if cint(only_differences) and abs(flt(d.a)) < 0.005:
			continue
		out_closed.append(
			{
				"name": c.name,
				"till": c.pos_profile,
				"cashier": names.get(c.user) or c.user,
				"start": str(get_datetime(c.period_start_date)),
				"end": str(get_datetime(c.period_end_date)),
				"total": flt(c.grand_total),
				"difference": flt(d.d, 2),
				"off": flt(d.a, 2) >= 0.005,
			}
		)
	return {
		"open": out_open,
		"closings": out_closed,
		"days": cint(days or DAYS),
		"can_close": can_close(),
		"currency": _currency(),
		"desk_list_url": "/app/pos-closing-shift",
	}


@frappe.whitelist()
def closing(name: str) -> dict:
	_need()
	doc = frappe.get_doc(CLOSING, name)
	doc.check_permission("read")
	returns = frappe.db.sql(
		"""select count(*) n, sum(base_grand_total) amt from `tabSales Invoice`
		where docstatus = 1 and is_return = 1 and posa_pos_opening_shift = %s""",
		doc.pos_opening_shift,
		as_dict=True,
	)[0]
	q = f"doctype={frappe.utils.quote(CLOSING)}&name={frappe.utils.quote(name)}"
	return {
		"name": doc.name,
		"docstatus": doc.docstatus,
		"till": doc.pos_profile,
		"cashier": frappe.utils.get_fullname(doc.user),
		"start": str(get_datetime(doc.period_start_date)),
		"end": str(get_datetime(doc.period_end_date)),
		"closed_by": frappe.utils.get_fullname(doc.owner) if doc.owner != doc.user else None,
		"payments": [
			{
				"mode": p.mode_of_payment,
				"opening": flt(p.opening_amount),
				"expected": flt(p.expected_amount),
				"counted": flt(p.closing_amount),
				"difference": flt(p.difference),
			}
			for p in doc.payment_reconciliation
		],
		"grand_total": flt(doc.grand_total),
		"net_total": flt(doc.net_total),
		"collected": flt(doc.collected_amount),
		"on_account": flt(doc.outstanding_total),
		"expenses": flt(doc.total_pos_expenses),
		"expense_rows": [{"account": e.expense_account, "amount": flt(e.amount), "remarks": e.remarks} for e in doc.get("pos_expenses") or []],
		"invoices": len(doc.pos_transactions or []),
		"returns": cint(returns.n),
		"returns_total": flt(returns.amt),
		"payments_in": len(doc.get("pos_payments") or []),
		"currency": _currency(),
		"desk_url": f"/app/pos-closing-shift/{frappe.utils.quote(name)}",
		"print_url": f"/printview?{q}&trigger_print=1",
		"pdf_url": f"/api/method/frappe.utils.print_format.download_pdf?{q}",
	}


def _opening(name: str):
	doc = frappe.get_doc(OPENING, name)
	doc.check_permission("read")
	if doc.docstatus != 1 or doc.status != "Open":
		frappe.throw(_("{0} is already closed.").format(name))
	return doc


def _draft(opening) -> dict:
	from pos_next.pos_next.doctype.pos_closing_shift.pos_closing_shift import make_closing_shift_from_opening

	return make_closing_shift_from_opening(json.dumps(opening.as_dict(), default=str))


@frappe.whitelist()
def close_context(opening_shift: str) -> dict:
	"""What a closing of this shift would expect, by way of payment."""
	if not can_close():
		frappe.throw(_("You can't close tills."), frappe.PermissionError)
	o = _opening(opening_shift)
	d = _draft(o)
	held = frappe.db.count("Sales Invoice", {"posa_pos_opening_shift": o.name, "docstatus": 0})
	return {
		"name": o.name,
		"till": o.pos_profile,
		"cashier": frappe.utils.get_fullname(o.user),
		"since": str(get_datetime(o.period_start_date)),
		"payments": [{"mode": p.mode_of_payment, "opening": flt(p.opening_amount), "expected": flt(p.expected_amount)} for p in d.get("payment_reconciliation") or []],
		"sales": cint(d.get("sales_count")),
		"grand_total": flt(d.get("grand_total")),
		"held": held,
		"currency": _currency(),
	}


@frappe.whitelist(methods=["POST"])
def close(opening_shift: str, counted) -> dict:
	"""Close a till for its cashier with the amounts counted, by way of payment."""
	if not can_close():
		frappe.throw(_("You can't close tills."), frappe.PermissionError)
	counted = json.loads(counted) if isinstance(counted, str) else (counted or {})
	o = _opening(opening_shift)
	d = _draft(o)
	rows = d.get("payment_reconciliation") or []
	missing = [p.mode_of_payment for p in rows if counted.get(p.mode_of_payment) in (None, "")]
	if missing:
		frappe.throw(_("Type what was counted for {0}.").format(", ".join(missing)))
	for p in rows:
		v = flt(counted.get(p.mode_of_payment))
		if v < 0:
			frappe.throw(_("{0} can't be below zero.").format(p.mode_of_payment))
		p.closing_amount = v
	keep = {"payment_reconciliation", "pos_transactions", "taxes", "pos_payments", "pos_expenses"}
	doc = frappe.new_doc(CLOSING)
	for k in ("pos_opening_shift", "period_start_date", "period_end_date", "pos_profile", "user", "company", "grand_total", "net_total", "total_quantity", "collected_amount", "outstanding_total", "total_pos_expenses"):
		doc.set(k, d.get(k))
	for t in keep:
		meta_fields = {df.fieldname for df in frappe.get_meta(doc.meta.get_field(t).options).fields}
		doc.set(t, [{k: v for k, v in dict(r).items() if k in meta_fields} for r in d.get(t) or []])
	doc.insert()
	doc.submit()
	doc.add_comment("Comment", _("Closed in Rx for the cashier by {0}.").format(frappe.utils.get_fullname()))
	return closing(doc.name)


def badge(user: str | None = None) -> int:
	"""Tills left open from an earlier day."""
	return len(frappe.get_list(OPENING, {"status": "Open", "docstatus": 1, "period_start_date": ("<", nowdate())}, pluck="name", user=user))
