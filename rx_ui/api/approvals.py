"""Approvals (/rx/approvals): purchase and sales orders waiting for the person's approval,
each with what a manager needs to decide, and Approve / Reject.

The orders follow rx_setup's approval workflows ("Rx Purchase Order Approval", "Rx Sales
Order Approval": Draft → Pending Approval → Approved / Rejected). Who may approve is
rx_setup's rule (approval on, the workflow active, the approver role in Rx Setup Settings).
Approving or rejecting is Frappe's own workflow action (frappe.model.workflow), so the
workflow's roles and conditions apply as they do in the desk; approving submits the order.
A rejection needs a reason, left as a comment on the order for whoever raised it.
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, nowdate

PENDING = "Pending Approval"
KINDS = {
	"po": {
		"doctype": "Purchase Order",
		"label": "Purchase order",
		"party": "supplier",
		"party_name": "supplier_name",
		"date": "schedule_date",
		"check": "rx_setup.ui_api.purchasing.approves_orders",
		"amount": "po_approval_amount",
	},
	"so": {
		"doctype": "Sales Order",
		"label": "Sales order",
		"party": "customer",
		"party_name": "customer_name",
		"date": "delivery_date",
		"check": "rx_setup.ui_api.selling.approves_orders",
		"amount": "so_approval_amount",
	},
}
PRICE_JUMP = 0.10  # a line 10% above its last purchase price is pointed out


def _kind(kind: str) -> dict:
	if kind not in KINDS:
		frappe.throw(_("Unknown order: {0}").format(kind))
	return KINDS[kind]


def may(kind: str) -> bool:
	"""rx_setup's rule for who approves this kind; without rx_setup, anyone the workflow lets."""
	k = _kind(kind)
	if not frappe.get_meta(k["doctype"]).has_field("workflow_state"):
		return False
	if "rx_setup" in frappe.get_installed_apps():
		try:
			return bool(frappe.get_attr(k["check"])())
		except Exception:  # noqa: BLE001
			frappe.log_error(title=f"RxPharm Plus: approval check {kind}")
			return False
	return bool(frappe.has_permission(k["doctype"], "submit"))


def kinds() -> list[str]:
	return [k for k in KINDS if may(k)]


def can_use(user: str | None = None) -> bool:
	return bool(kinds())


def po_can_use(user: str | None = None) -> bool:
	return may("po")


def so_can_use(user: str | None = None) -> bool:
	return may("so")


def count(user: str | None = None) -> int:
	"""Orders waiting for this person: the sidebar's badge."""
	return sum(frappe.db.count(KINDS[k]["doctype"], {"docstatus": 0, "workflow_state": PENDING}) for k in kinds())


def _branch(doc) -> str | None:
	try:
		from rx_ui.scope import branch_of_cost_center

		cc = doc.get("cost_center") or next((i.cost_center for i in doc.get("items") or [] if i.get("cost_center")), None)
		return branch_of_cost_center(cc)
	except Exception:  # noqa: BLE001
		return None


@frappe.whitelist()
def pending() -> dict:
	"""The orders waiting for the person, oldest first, by kind."""
	ks = kinds()
	if not ks:
		frappe.throw(_("You don't approve orders."), frappe.PermissionError)
	rows = []
	for kind in ks:
		k = KINDS[kind]
		found = frappe.get_list(
			k["doctype"],
			{"docstatus": 0, "workflow_state": PENDING},
			["name", k["party"], k["party_name"], "grand_total", "currency", "transaction_date", k["date"], "owner", "modified"],
			order_by="modified asc",
			limit_page_length=200,
		)
		lines = dict(
			frappe.db.sql(
				f"select parent, count(*) from `tab{k['doctype']} Item` where parent in %(p)s group by parent",
				{"p": [r.name for r in found] or [""]},
			)
		)
		for r in found:
			rows.append(
				{
					"kind": kind,
					"kind_label": k["label"],
					"name": r.name,
					"party": r[k["party"]],
					"party_name": r[k["party_name"]] or r[k["party"]],
					"total": flt(r.grand_total),
					"currency": r.currency,
					"date": str(r.transaction_date),
					"needed_by": str(r[k["date"]]) if r.get(k["date"]) else None,
					"by": frappe.utils.get_fullname(r.owner),
					"lines": cint(lines.get(r.name)),
					"waiting_since": str(r.modified),
				}
			)
	rows.sort(key=lambda r: r["waiting_since"])
	return {"kinds": ks, "rows": rows}


def _last_rates(items: list) -> dict:
	"""{item: last purchase rate per stock unit}."""
	codes = list({i.item_code for i in items})
	return {r.name: flt(r.last_purchase_rate) for r in frappe.get_all("Item", {"name": ("in", codes or [""])}, ["name", "last_purchase_rate"])}


@frappe.whitelist()
def order(kind: str, name: str) -> dict:
	"""One order with what the decision needs: its lines (purchase: each against the item's
	last purchase price), totals, who raised it, the approval amount; sales: the customer's
	balance and credit limit."""
	k = _kind(kind)
	if not may(kind):
		frappe.throw(_("You don't approve these orders."), frappe.PermissionError)
	doc = frappe.get_doc(k["doctype"], name)
	doc.check_permission("read")
	last = _last_rates(doc.items) if kind == "po" else {}
	lines = []
	for i in doc.items:
		row = {
			"item_code": i.item_code,
			"item_name": i.item_name,
			"qty": flt(i.qty),
			"uom": i.uom,
			"rate": flt(i.rate),
			"amount": flt(i.amount),
		}
		if kind == "po":
			per_stock = flt(i.rate) / (flt(i.conversion_factor) or 1)
			before = last.get(i.item_code)
			row["last_rate"] = before * (flt(i.conversion_factor) or 1) if before else None
			row["jump"] = round((per_stock - before) / before, 3) if before else None
		lines.append(row)
	out = {
		"kind": kind,
		"kind_label": k["label"],
		"name": doc.name,
		"state": doc.get("workflow_state"),
		"pending": doc.docstatus == 0 and doc.get("workflow_state") == PENDING,
		"party": doc.get(k["party"]),
		"party_name": doc.get(k["party_name"]) or doc.get(k["party"]),
		"date": str(doc.transaction_date),
		"needed_by": str(doc.get(k["date"])) if doc.get(k["date"]) else None,
		"overdue": bool(doc.get(k["date"]) and getdate(doc.get(k["date"])) < getdate(nowdate())),
		"by": frappe.utils.get_fullname(doc.owner),
		"branch": _branch(doc),
		"warehouse": doc.get("set_warehouse"),
		"currency": doc.currency,
		"net_total": flt(doc.net_total),
		"taxes": flt(doc.total_taxes_and_charges),
		"total": flt(doc.grand_total),
		"approval_amount": flt(frappe.db.get_single_value("Rx Setup Settings", k["amount"])) if frappe.db.exists("DocType", "Rx Setup Settings") else 0,
		"lines": lines,
		"jumps": sum(1 for l in lines if (l.get("jump") or 0) > PRICE_JUMP),
		"actions": _actions(doc),
	}
	if kind == "so":
		from rx_ui.api.customers import _balances, _credit_limit

		out["customer"] = {**_balances([doc.customer])[doc.customer], "credit_limit": _credit_limit(doc.customer)}
	return out


def _actions(doc) -> list[str]:
	"""Approve / Reject, as the workflow lets this person now."""
	from frappe.model.workflow import get_transitions

	try:
		return [a for a in dict.fromkeys(t.action for t in get_transitions(doc)) if a in ("Approve", "Reject")]
	except Exception:  # noqa: BLE001 -- no workflow, or not in a state with transitions
		return []


@frappe.whitelist(methods=["POST"])
def act(kind: str, name: str, action: str, reason: str | None = None) -> dict:
	"""Approve or reject, through the workflow. A rejection needs a reason."""
	from frappe.model.workflow import apply_workflow

	k = _kind(kind)
	if not may(kind):
		frappe.throw(_("You don't approve these orders."), frappe.PermissionError)
	if action not in ("Approve", "Reject"):
		frappe.throw(_("Unknown action: {0}").format(action))
	doc = frappe.get_doc(k["doctype"], name)
	if doc.docstatus != 0 or doc.get("workflow_state") != PENDING:
		frappe.throw(_("{0} isn't waiting for approval any more ({1}).").format(name, doc.get("workflow_state") or _("submitted")))
	if action not in _actions(doc):
		frappe.throw(_("You can't {0} {1}.").format(_(action).lower(), name), frappe.PermissionError)
	reason = (reason or "").strip()
	if action == "Reject" and not reason:
		frappe.throw(_("Say why it's rejected: whoever raised it will see it."))
	doc = apply_workflow(doc, action)
	if reason:
		doc.add_comment("Comment", _("{0}: {1}").format(_("Rejected") if action == "Reject" else _("Approved"), reason))
	return {"name": doc.name, "state": doc.get("workflow_state"), "docstatus": doc.docstatus}
