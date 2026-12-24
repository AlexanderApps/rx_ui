"""Credit customers (/rx/credit), on rx_setup's Rx Credit Customer and its credit groups.

List        who buys on account: allowed / stopped / turned off, with what they owe now and
            how much of it is overdue (submitted Sales Invoices), their limit and days to pay
            (their own, or 0: their group's)
Add, change an organization or a person, or an existing customer; on save, rx_setup's apply
            for that one credit customer makes or updates the ERPNext Customer (in the
            background). Approval counts at the till at once (rx_setup.credit.is_approved)
Groups      Rx Setup Settings' credit groups: everyone in the group may buy on account, the
            group's limit and days (Rx Setup's levels decide who may change them)

The setup options (credit only for approved customers, the group for new customers) are
Settings' Selling section.
"""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import cint, flt, nowdate

CREDIT = "Rx Credit Customer"
SETTINGS = "Rx Setup Settings"
FIELDS = ("customer_name", "customer_type", "customer_group", "allow_credit", "enabled", "customer", "credit_limit", "payment_days", "tax_id")
GROUPS_SECTION = "sb_credit_customers"
PAGE = 50


def _on() -> bool:
	return "rx_setup" in frappe.get_installed_apps() and bool(frappe.db.exists("DocType", CREDIT))


def can_use(user: str | None = None) -> bool:
	return _on() and bool(frappe.has_permission(CREDIT, "write", user=user))


def _need() -> None:
	if not can_use():
		frappe.throw(_("You can't change who buys on account."), frappe.PermissionError)


def _can_groups() -> bool:
	from rx_ui.api.settings import _level_of, _levels

	return _level_of(GROUPS_SECTION) in _levels()


def _owing(customers: list[str]) -> dict[str, tuple[float, float]]:
	"""customer -> (outstanding, overdue) from submitted Sales Invoices."""
	if not customers:
		return {}
	rows = frappe.db.sql(
		"""select customer, sum(outstanding_amount), sum(if(due_date < %(today)s, outstanding_amount, 0))
		from `tabSales Invoice` where docstatus = 1 and outstanding_amount > 0 and customer in %(c)s
		group by customer""",
		{"c": tuple(customers), "today": nowdate()},
	)
	return {c: (flt(o), flt(d)) for c, o, d in rows}


def _filters(show: str | None) -> dict:
	return {
		"allowed": {"allow_credit": 1, "enabled": 1},
		"stopped": {"allow_credit": 0, "enabled": 1},
		"off": {"enabled": 0},
	}.get(show or "", {})


@frappe.whitelist()
def overview(txt: str | None = None, show: str | None = None, start: int = 0) -> dict:
	_need()
	from rx_setup.ui_api.credit import approved_only

	filters = _filters(show)
	or_filters = None
	if txt and txt.strip():
		t = f"%{txt.strip()}%"
		or_filters = [["customer_name", "like", t], ["customer", "like", t], ["tax_id", "like", t]]
	rows = frappe.get_all(
		CREDIT,
		filters=filters,
		or_filters=or_filters,
		fields=["name", *FIELDS],
		order_by="enabled desc, allow_credit desc, customer_name asc",
		start=cint(start),
		limit=PAGE + 1,
	)
	more = len(rows) > PAGE
	rows = rows[:PAGE]
	owing = _owing([r.customer for r in rows if r.customer])
	for r in rows:
		r.allow_credit, r.enabled = cint(r.allow_credit), cint(r.enabled)
		r.credit_limit, r.payment_days = flt(r.credit_limit), cint(r.payment_days)
		r.outstanding, r.overdue = owing.get(r.customer, (0, 0))
	counts = dict(
		frappe.db.sql(
			f"""select case when enabled = 0 then 'off' when allow_credit = 1 then 'allowed' else 'stopped' end k, count(*)
			from `tab{CREDIT}` group by k"""
		)
	)
	s = frappe.get_cached_doc(SETTINGS)
	return {
		"rows": rows,
		"more": more,
		"counts": {k: cint(counts.get(k)) for k in ("allowed", "stopped", "off")},
		"approved_only": approved_only(),
		"default_group": s.get("credit_default_group"),
		"groups": _groups(s),
		"can_groups": _can_groups(),
		"currency": frappe.db.get_default("currency"),
	}


def _groups(s) -> list[dict]:
	return [
		{"group_name": g.group_name, "allow_credit": cint(g.allow_credit), "credit_limit": flt(g.credit_limit), "payment_days": cint(g.payment_days)}
		for g in s.get("credit_groups") or []
		if g.group_name
	]


@frappe.whitelist()
def customer_groups() -> list[str]:
	_need()
	have = frappe.get_all("Customer Group", {"is_group": 0}, pluck="name", order_by="name")
	mine = [g["group_name"] for g in _groups(frappe.get_cached_doc(SETTINGS))]
	return list(dict.fromkeys(mine + have))


@frappe.whitelist(methods=["POST"])
def save(values, name: str | None = None) -> dict:
	"""Add or change a credit customer (Rx Setup checks it), then apply it in the background."""
	_need()
	v = json.loads(values) if isinstance(values, str) else (values or {})
	if name:
		doc = frappe.get_doc(CREDIT, name)
	else:
		customer = v.get("customer") or None
		if customer:
			c = frappe.db.get_value("Customer", customer, ["customer_name", "customer_type", "tax_id"], as_dict=True)
			if not c:
				frappe.throw(_("No customer {0}").format(customer))
			listed = frappe.db.get_value(CREDIT, {"customer": customer}, "name")
			if listed:
				frappe.throw(_("{0} is already a credit customer.").format(c.customer_name))
			v.setdefault("customer_name", c.customer_name)
			v.setdefault("customer_type", c.customer_type)
			if not v.get("tax_id") and c.tax_id:
				v["tax_id"] = c.tax_id
		label = (v.get("customer_name") or "").strip()
		if not label:
			frappe.throw(_("Give the customer's name."))
		if frappe.db.exists(CREDIT, label):
			frappe.throw(_("{0} is already a credit customer.").format(label))
		doc = frappe.new_doc(CREDIT)
		doc.customer_name = label
		doc.customer = customer
	if "customer_type" in v:
		doc.customer_type = v["customer_type"] if v["customer_type"] in ("Company", "Individual") else "Company"
	if "customer_group" in v:
		doc.customer_group = (v["customer_group"] or "").strip() or None
	if "tax_id" in v:
		doc.tax_id = (v["tax_id"] or "").strip().upper() or None
	for f in ("allow_credit", "enabled"):
		if f in v:
			doc.set(f, cint(v[f]))
	if "credit_limit" in v:
		doc.credit_limit = flt(v["credit_limit"])
	if "payment_days" in v:
		doc.payment_days = cint(v["payment_days"])
	if flt(doc.credit_limit) < 0 or cint(doc.payment_days) < 0:
		frappe.throw(_("The limit and the days can't be below zero."))
	doc.save()
	return {"name": doc.name, "applying": _apply(doc.name)}


def _apply(name: str) -> bool:
	try:
		from rx_setup.ui_api import api as setup_api

		setup_api.apply(credit_customer=name)
		return True
	except Exception:  # noqa: BLE001 -- the record stands; its customer follows at the next apply
		frappe.clear_messages()
		frappe.log_error(title="RxPharm Plus: apply credit customer")
		return False


@frappe.whitelist(methods=["POST"])
def save_groups(rows) -> dict:
	"""Replace the credit groups (Rx Setup Settings checks them)."""
	_need()
	if not _can_groups():
		frappe.throw(_("Only the owner can change the credit groups."), frappe.PermissionError)
	rows = json.loads(rows) if isinstance(rows, str) else (rows or [])
	names = [(r.get("group_name") or "").strip().casefold() for r in rows if (r.get("group_name") or "").strip()]
	if len(names) != len(set(names)):
		frappe.throw(_("A group is listed twice."))
	s = frappe.get_single(SETTINGS)
	s.set(
		"credit_groups",
		[
			{"group_name": r["group_name"].strip(), "allow_credit": cint(r.get("allow_credit")), "credit_limit": flt(r.get("credit_limit")), "payment_days": cint(r.get("payment_days"))}
			for r in rows
			if (r.get("group_name") or "").strip()
		],
	)
	if any(g.credit_limit < 0 or g.payment_days < 0 for g in s.credit_groups):
		frappe.throw(_("The limit and the days can't be below zero."))
	s.flags.ignore_mandatory = True
	s.save()
	frappe.clear_document_cache(SETTINGS, SETTINGS)
	return {"groups": _groups(frappe.get_cached_doc(SETTINGS))}
