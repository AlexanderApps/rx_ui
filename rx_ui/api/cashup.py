"""Courier cash-up (/rx/deliveries/cash-up/<courier>), on rx_delivery's Rx Courier Cash-up:
what a courier delivered since their last cash-up, what they collected (cash, MoMo), what
they earned, and what they hand in. rx_delivery fills it and, on submit, books it (their
pay as a Purchase Invoice, a Journal Entry for what's handed in, a shortfall or overage,
Pay on Delivery sales and anything not collected now owed by the customer).

context   the cash-up as rx_delivery would fill it now, with what to hand in suggested
submit    filled again on the server (nothing stale), the amounts handed in, submitted
history   the courier's latest cash-ups

Only couriers with deliveries from the person's branches; rx_delivery's permissions apply
(Rx Dispatcher, Accounts User / Manager).
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import flt, nowdate


CASHUP = "Rx Courier Cash-up"
RXD = "Rx Delivery"


def can_use(user: str | None = None) -> bool:
	return "rx_delivery" in frappe.get_installed_apps() and bool(frappe.has_permission(CASHUP, "create", user=user or frappe.session.user))


def _check(courier: str) -> None:
	if not can_use():
		frappe.throw(_("You can't cash up couriers."), frappe.PermissionError)
	if not frappe.db.exists("Rx Courier", courier):
		frappe.throw(_("No courier {0}").format(courier))
	from rx_ui.api.deliveries import _scope_sql

	where, args = _scope_sql()
	if where and not frappe.db.sql(f"select 1 from `tabRx Delivery` where courier = %(c)s {where} limit 1", {**args, "c": courier}):
		frappe.throw(_("{0} hasn't delivered for your branches.").format(courier), frappe.PermissionError)


def _filled(courier: str):
	doc = frappe.new_doc(CASHUP)
	doc.courier = courier
	doc.posting_date = nowdate()
	doc.fill()
	return doc


def _view(doc) -> dict:
	currency = frappe.get_cached_value("Company", doc.company, "default_currency") if doc.company else None
	return {
		"courier": doc.courier,
		"courier_name": frappe.db.get_value("Rx Courier", doc.courier, "courier_name") or doc.courier,
		"kind": doc.kind,
		"company": doc.company,
		"lines": [
			{
				"delivery": r.delivery,
				"customer_name": r.customer_name,
				"trip": r.trip,
				"delivered_at": str(r.delivered_at) if r.delivered_at else None,
				"method": r.method,
				"collected": flt(r.collected),
				"pay_on_delivery": flt(r.pay_on_delivery),
				"fee": flt(r.fee),
			}
			for r in doc.lines
		],
		"cash_collected": flt(doc.cash_collected),
		"momo_collected": flt(doc.momo_collected),
		"total_collected": flt(doc.total_collected),
		"earned": flt(doc.earned),
		"pay_note": doc.pay_note,
		"net_at_cashup": bool(doc.net_at_cashup),
		"expected": flt(doc.expected),
		"handed_cash": flt(doc.handed_cash),
		"handed_momo": flt(doc.handed_momo),
		"cash_account": doc.cash_account,
		"momo_account": doc.momo_account,
		"currency": currency,
	}


def _history(courier: str) -> list[dict]:
	rows = frappe.get_list(
		CASHUP,
		{"courier": courier, "docstatus": 1},
		["name", "posting_date", "total_collected", "earned", "handed_cash", "handed_momo", "shortfall"],
		order_by="posting_date desc, creation desc",
		limit_page_length=5,
	)
	for r in rows:
		r.posting_date = str(r.posting_date)
		r.lines = frappe.db.count("Rx Cash-up Line", {"parent": r.name})
	return rows


@frappe.whitelist()
def context(courier: str) -> dict:
	_check(courier)
	doc = _filled(courier)
	return {**_view(doc), "history": _history(courier)}


@frappe.whitelist(methods=["POST"])
def submit(courier: str, handed_cash: float = 0, handed_momo: float = 0, expected_lines: int | None = None) -> dict:
	"""Fill it again here (what was delivered since the page opened counts too; a changed
	count is refused so nobody hands in against a list they didn't see) and submit."""
	_check(courier)
	doc = _filled(courier)
	if not doc.lines:
		frappe.throw(_("{0} has nothing to cash up.").format(courier))
	if expected_lines is not None and int(expected_lines) != len(doc.lines):
		frappe.throw(_("{0}'s deliveries changed since you opened this: open it again.").format(courier))
	if flt(handed_cash) < 0 or flt(handed_momo) < 0:
		frappe.throw(_("What's handed in can't be below zero."))
	doc.handed_cash = flt(handed_cash)
	doc.handed_momo = flt(handed_momo)
	doc.insert()
	doc.submit()
	return {
		"name": doc.name,
		"shortfall": flt(doc.shortfall),
		"earned": flt(doc.earned),
		"journal_entry": doc.journal_entry,
		"purchase_invoice": doc.purchase_invoice,
		"currency": frappe.get_cached_value("Company", doc.company, "default_currency"),
		"desk_url": f"/app/rx-courier-cash-up/{frappe.utils.quote(doc.name)}",
	}
