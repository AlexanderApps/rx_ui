"""A document's actions beyond saving it, for those allowed (the documents RxPharm Plus opens:
its simple forms and its read-only views): duplicate (a new, unsaved one in the same form, as
the desk's Duplicate), cancel, delete, amend (a cancelled one copied to a new draft), and the
status changes ERPNext has for orders and requests — hold / resume and
close / re-open an order, stop / re-open a stock request.

Who may: frappe's own permissions on that document (cancel, delete, create; submit for an
order's status, write for a request's, as ERPNext checks them). The work is ERPNext's (the
document's cancel and delete, its update_status), so its checks and messages apply: e.g.
a cancel refused while later documents still point at it.

available  the actions this person may take on a document now
run        take one (a reason, when given, is kept as a comment on the document)
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import flt

from rx_ui.api import docs
from rx_ui.forms import REGISTRY

# the documents with a screen here: the simple forms and the read-only views
DOCTYPES = {d.doctype for d in REGISTRY.values()} | set(docs.SHAPES)

# key -> label, icon (the page draws its own), tone (red: undoes or removes), reason asked
ACTIONS = {
	"hold": ("Hold", "lucide-pause", "gray", True),
	"resume": ("Resume", "lucide-play", "gray", False),
	"close": ("Close", "lucide-circle-check-big", "gray", True),
	"reopen": ("Re-open", "lucide-rotate-ccw", "gray", False),
	"stop": ("Stop", "lucide-circle-stop", "gray", True),
	"duplicate": ("Duplicate", "lucide-copy", "gray", False),
	"amend": ("Amend", "lucide-copy-plus", "gray", False),
	"cancel": ("Cancel", "lucide-ban", "red", True),
	"delete": ("Delete", "lucide-trash-2", "red", False),
}
# what each says before it's done
ASK = {
	"hold": "Nothing more is received or billed against it until it's resumed.",
	"close": "It's finished as it is: what's not received or billed yet won't be.",
	"stop": "Nothing more is ordered or sent against it until it's re-opened.",
	"amend": "A new draft is made from it, to correct and submit again.",
	"cancel": "It's undone in the books and the stock. This can't be reversed: amend it to make a corrected one.",
	"delete": "It's removed for good.",
}
# an order's or a request's status change: ERPNext's method and the status it sets
STATUS = {
	"Purchase Order": ("erpnext.buying.doctype.purchase_order.purchase_order.update_status", {"hold": "On Hold", "resume": "Draft", "close": "Closed", "reopen": "Submitted"}),
	"Sales Order": ("erpnext.selling.doctype.sales_order.sales_order.update_status", {"hold": "On Hold", "resume": "Draft", "close": "Closed", "reopen": "Draft"}),
	"Material Request": ("erpnext.stock.doctype.material_request.material_request.update_status", {"stop": "Stopped", "reopen": "Submitted"}),
}


def _doc(doctype: str, name: str):
	if doctype not in DOCTYPES:
		frappe.throw(_("{0} has no actions here.").format(_(doctype)), frappe.PermissionError)
	doc = frappe.get_doc(doctype, name)
	doc.check_permission("read")
	return doc


def _status_moves(doc) -> list[str]:
	"""The status changes the desk offers this order or request now."""
	st, dt = doc.status, doc.doctype
	if doc.docstatus != 1:
		return []
	if dt == "Purchase Order":
		if st in ("Closed", "Delivered"):
			return ["reopen"]
		if st == "Completed":
			return []
		if st == "On Hold":
			return ["resume"]
		return ["hold"] + (["close"] if flt(doc.per_received) < 100 or flt(doc.per_billed) < 100 else [])
	if dt == "Sales Order":
		if st == "Closed":
			return ["reopen"]
		if st == "Completed":
			return []
		return ["resume"] if st == "On Hold" else ["hold", "close"]
	if dt == "Material Request":
		if st == "Stopped":
			return ["reopen"]
		return ["stop"] if flt(doc.get("per_ordered")) < 100 and st not in ("Cancelled", "Transferred", "Issued", "Received", "Ordered") else []
	return []


def _may_status(doc) -> bool:
	# as ERPNext checks it: submit for an order, write for a request
	return bool(frappe.has_permission(doc.doctype, "write" if doc.doctype == "Material Request" else "submit", doc=doc))


def actions_of(doc) -> list[dict]:
	keys: list[str] = []
	if doc.doctype in STATUS and _may_status(doc):
		keys += _status_moves(doc)
	form = next((d.key for d in REGISTRY.values() if d.doctype == doc.doctype), None)
	if form and frappe.has_permission(doc.doctype, "create"):
		keys.insert(0, "duplicate")  # a new, unsaved one in the same form (nothing made until it's saved)
	if doc.docstatus == 2 and frappe.has_permission(doc.doctype, "create") and frappe.has_permission(doc.doctype, "submit"):
		keys.append("amend")
	if doc.docstatus == 1 and frappe.has_permission(doc.doctype, "cancel", doc=doc):
		keys.append("cancel")
	if doc.docstatus in (0, 2) and frappe.has_permission(doc.doctype, "delete", doc=doc):
		keys.append("delete")
	out = [{"key": k, "label": _(ACTIONS[k][0]), "icon": ACTIONS[k][1], "tone": ACTIONS[k][2], "reason": ACTIONS[k][3], "ask": _(ASK.get(k, ""))} for k in keys]
	for a in out:
		if a["key"] == "duplicate":  # the page opens the copy itself: nothing to run
			a["to"] = f"/f/{form}/new?copy={frappe.utils.quote(doc.name)}"
	return out


@frappe.whitelist()
def available(doctype: str, name: str) -> list[dict]:
	return actions_of(_doc(doctype, name))


def _open(doctype: str, name: str) -> dict:
	"""Where a document opens: its simple form here ({to}), else its view here, else the desk ({href})."""
	key = next((d.key for d in REGISTRY.values() if d.doctype == doctype), None)
	if key:
		return {"to": f"/f/{key}/{frappe.utils.quote(name)}"}
	where = docs.link(doctype, name) or {}
	return {k: where[k] for k in ("to", "href") if k in where}


@frappe.whitelist(methods=["POST"])
def run(doctype: str, name: str, action: str, reason: str = "", modified: str | None = None) -> dict:
	doc = _doc(doctype, name)
	if action == "duplicate" or action not in {a["key"] for a in actions_of(doc)}:
		frappe.throw(_("{0} can't be done on {1} now.").format(_(ACTIONS.get(action, (action,))[0]), name), frappe.PermissionError)
	if modified and str(doc.modified) != str(modified):
		frappe.throw(_("{0} was changed by someone else since you opened it. Open it again.").format(name))
	reason = (reason or "").strip()[:500]
	out = {"name": name, "action": action}
	if action in ("hold", "resume", "close", "reopen", "stop"):
		method, to = STATUS[doctype]
		args = {"name": name, "status": to[action]}
		frappe.get_attr(method)(**args)
	elif action == "cancel":
		doc.cancel()
	elif action == "delete":
		frappe.delete_doc(doctype, name)
		return {**out, "deleted": True}
	elif action == "amend":
		new = frappe.copy_doc(doc)
		new.amended_from = doc.name
		new.docstatus = 0
		if new.meta.has_field("workflow_state"):  # starts again at the workflow's first state
			new.workflow_state = None
		new.insert()
		out.update(new_name=new.name, open=_open(doctype, new.name))
	if reason:
		frappe.get_doc(doctype, name).add_comment("Comment", _("{0}: {1}").format(_(ACTIONS[action][0]), reason))
	fresh = frappe.get_doc(doctype, name)
	return {**out, "docstatus": fresh.docstatus, "status": fresh.get("status")}
