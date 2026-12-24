"""Insurers (/rx/insurers), on rx_setup's Rx Insurer: NHIS and private insurers that pay for
patients' medicines on the Manager POS.

List        each insurer: on or off, its price list (what it pays per item; items not in it
            aren't covered) and how many items that covers, the co-pay, its members, what it
            owes now (submitted Sales Invoices to its customer)
Add, change the name (new only), price list, co-pay, what the POS asks (member number label,
            claim code label, claim code and prescriber required), on / off; on save,
            rx_setup's apply for that insurer makes its customer, receivable account and the
            POS's other price list (in the background)
Members     Rx Insured Patient: member number, patient, expiry, visits (read only: the POS
            records them)
"""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, nowdate

INSURER = "Rx Insurer"
PATIENT = "Rx Insured Patient"
FIELDS = ("price_list", "copay", "member_label", "claim_code_label", "require_claim_code", "require_prescriber", "enabled")
CHECKS = ("require_claim_code", "require_prescriber", "enabled")
PAGE = 50


def _on() -> bool:
	return "rx_setup" in frappe.get_installed_apps() and bool(frappe.db.exists("DocType", INSURER))


def can_use(user: str | None = None) -> bool:
	return _on() and bool(frappe.has_permission(INSURER, "write", user=user))


def _need() -> None:
	if not can_use():
		frappe.throw(_("Insurers are for the owner and managers."), frappe.PermissionError)


def _row(r, owing, members) -> dict:
	return {
		"name": r.name,
		"insurer_name": r.insurer_name,
		"enabled": cint(r.enabled),
		"price_list": r.price_list,
		"copay": flt(r.copay),
		"member_label": r.member_label,
		"claim_code_label": r.claim_code_label,
		"require_claim_code": cint(r.require_claim_code),
		"require_prescriber": cint(r.require_prescriber),
		"customer": r.customer,
		"ready": bool(r.customer),
		"covered_items": cint(r.covered_items),
		"members": cint(members.get(r.name)),
		"outstanding": flt(owing.get(r.customer)),
	}


@frappe.whitelist()
def overview() -> dict:
	_need()
	rows = frappe.get_all(INSURER, fields=["name", "insurer_name", "customer", "covered_items", *FIELDS], order_by="enabled desc, insurer_name asc")
	customers = tuple(r.customer for r in rows if r.customer)
	owing = (
		dict(frappe.db.sql("select customer, sum(outstanding_amount) from `tabSales Invoice` where docstatus = 1 and outstanding_amount > 0 and customer in %s group by customer", (customers,)))
		if customers
		else {}
	)
	members = dict(frappe.db.sql(f"select insurer, count(*) from `tab{PATIENT}` group by insurer")) if frappe.db.exists("DocType", PATIENT) else {}
	return {
		"rows": [_row(r, owing, members) for r in rows],
		"price_lists": frappe.get_all("Price List", {"selling": 1, "enabled": 1}, pluck="name", order_by="name"),
		"currency": frappe.db.get_default("currency"),
	}


@frappe.whitelist(methods=["POST"])
def save(values, name: str | None = None) -> dict:
	"""Add or change an insurer, then apply it in the background."""
	_need()
	v = json.loads(values) if isinstance(values, str) else (values or {})
	if name:
		doc = frappe.get_doc(INSURER, name)
	else:
		label = (v.get("insurer_name") or "").strip()
		if not label:
			frappe.throw(_("Give the insurer's name."))
		if frappe.db.exists(INSURER, label):
			frappe.throw(_("{0} is already an insurer.").format(label))
		doc = frappe.new_doc(INSURER)
		doc.insurer_name = label
		doc.enabled = 1
	for f in FIELDS:
		if f not in v:
			continue
		if f in CHECKS:
			doc.set(f, cint(v[f]))
		elif f == "copay":
			doc.copay = flt(v[f])
		else:
			doc.set(f, (v[f] or "").strip() or None)
	if flt(doc.copay) < 0:
		frappe.throw(_("The co-pay can't be below zero."))
	for f, label in (("price_list", _("Price list")), ("member_label", _("Member number label")), ("claim_code_label", _("Claim code label"))):
		if not doc.get(f):
			frappe.throw(_("{0} is needed.").format(label))
	doc.flags.ignore_mandatory = True  # customer, account, covered items: filled in by apply
	doc.save()
	return {"name": doc.name, "applying": _apply(doc.name)}


def _apply(name: str) -> bool:
	try:
		from rx_setup.ui_api import api as setup_api

		setup_api.apply(insurer=name)
		return True
	except Exception:  # noqa: BLE001 -- saved; set up at the next apply
		frappe.clear_messages()
		frappe.log_error(title="RxPharm Plus: apply insurer")
		return False


@frappe.whitelist()
def members(insurer: str, txt: str | None = None, start: int = 0) -> dict:
	"""An insurer's members, latest visit first."""
	_need()
	or_filters = None
	if txt and txt.strip():
		t = f"%{txt.strip()}%"
		or_filters = [["member_no", "like", t], ["patient_name", "like", t], ["phone", "like", t]]
	rows = frappe.get_all(
		PATIENT,
		filters={"insurer": insurer},
		or_filters=or_filters,
		fields=["name", "member_no", "patient", "patient_name", "phone", "membership_expiry", "last_visit", "visits"],
		order_by="last_visit desc, modified desc",
		start=cint(start),
		limit=PAGE + 1,
	)
	today = getdate(nowdate())
	for r in rows:
		r.expired = bool(r.membership_expiry and getdate(r.membership_expiry) < today)
	return {"rows": rows[:PAGE], "more": len(rows) > PAGE}
