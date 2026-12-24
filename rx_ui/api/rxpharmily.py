"""RxPharmily (/rx/rxpharmily), on rx_pharmily: the pharmacy marketplace.

Shown only when rx_pharmily is installed, switched on in Rx Setup Settings → Features
(rx_setup.ui_api.features) and connected (RxPharmily Settings, on the desk), to those
rx_pharmily lets do something there (rx_pharmily.ui_api.state: answer MediScope requests,
ask, RxRFQs). The page calls rx_pharmily.ui_api's endpoints; they check again. RxRFQs become
a draft Quotation (rx_pharmily), submitted here with its delivery date and sent back; awards
become a draft Sales Order, opened in the Sales order form. RxRFQs become
a draft Quotation (rx_pharmily), submitted here with its delivery date and sent back; awards
become a draft Sales Order, opened in the Sales order form. Asking is
also offered from Asked for and a Customer Request (boot's can.mediscope_ask).
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import cint, flt

APP = "rx_pharmily"


def switched_on() -> bool:
	if APP not in frappe.get_installed_apps():
		return False
	from rx_setup.ui_api.features import enabled

	return bool(enabled(APP))


def _state() -> dict | None:
	if not switched_on():
		return None
	try:
		from rx_pharmily.ui_api import state

		return state()
	except Exception:  # noqa: BLE001 -- RxPharmily's settings unreadable: hide the screen, never break boot
		frappe.log_error(title="RxPharm Plus: RxPharmily state")
		return None


def can_use(user: str | None = None) -> bool:
	s = _state()
	return bool(s and s.get("show"))


def can_ask(user: str | None = None) -> bool:
	"""Ask on MediScope from Asked for and a Customer Request."""
	s = _state()
	return bool(s and s.get("ask"))


def badge(user: str | None = None) -> int:
	"""MediScope requests you have stock for and haven't answered (as of rx_pharmily's last
	hourly look), and your own open requests with answers to look at."""
	s = _state()
	if not s or not s.get("show"):
		return 0
	return cint(s.get("fillable")) + cint(s.get("answered"))


# ---- the page --------------------------------------------------------------------------------
QUOTE, SO = "Quotation", "Sales Order"


def _need() -> dict:
	s = _state()
	if not s or not s.get("show"):
		frappe.throw(_("RxPharmily isn't available to you here."), frappe.PermissionError)
	return s


@frappe.whitelist()
def page_state() -> dict:
	"""rx_pharmily's state, and whether this person may turn awards into Sales Orders."""
	s = dict(_need())
	s["awards"] = bool(s.get("connected") and frappe.has_permission(SO, "create"))
	return s


@frappe.whitelist()
def rfqs(kind: str) -> dict:
	"""Open RxRFQs (kind "open") or awards won ("awarded"), each with the Quotation / Sales
	Order already made from it and where that stands."""
	_need()
	from rx_pharmily.ui_api import RFQ_KINDS, list_rfqs

	if kind not in RFQ_KINDS:
		frappe.throw(_("Unknown list."))
	doctype = RFQ_KINDS[kind][1]
	rows = list_rfqs(kind)
	names = [r["imported"] for r in rows if r.get("imported")]
	fields = ["name", "docstatus", "status", "grand_total", "currency"]
	meta = frappe.get_meta(doctype)
	fields += [f for f in ("rx_pharmily_sent_on", "rx_pharmily_delivery_date") if meta.has_field(f)]
	docs = {d.name: d for d in frappe.get_all(doctype, {"name": ("in", names or [""])}, fields)}
	for r in rows:
		d = docs.get(r.get("imported"))
		r["doc"] = {**d, "rx_pharmily_sent_on": str(d.rx_pharmily_sent_on) if d.get("rx_pharmily_sent_on") else None} if d else None
	return {"rows": rows, "doctype": doctype, "can_submit": bool(frappe.has_permission(doctype, "submit"))}


@frappe.whitelist(methods=["POST"])
def submit_quotation(name: str, delivery_date: str | None = None) -> dict:
	"""Submit a draft Quotation made from an RxRFQ, with the delivery date RxPharmily needs,
	so it can be sent. Prices, taxes and charges are changed in the desk before this."""
	_need()
	doc = frappe.get_doc(QUOTE, name)
	if not doc.get("rx_pharmily_rfq_id"):
		frappe.throw(_("This Quotation didn't come from an RxRFQ."))
	doc.check_permission("submit")
	if doc.docstatus != 0:
		frappe.throw(_("{0} is already submitted.").format(name))
	if delivery_date:
		doc.rx_pharmily_delivery_date = delivery_date
	if not doc.get("rx_pharmily_delivery_date"):
		frappe.throw(_("Say when you can deliver."))
	free = [r.item_code for r in doc.items if flt(r.rate) <= 0]
	if free:
		frappe.throw(_("Give every line a price before quoting: {0}.").format(", ".join(free)))
	doc.submit()
	return {"name": doc.name, "docstatus": doc.docstatus, "grand_total": doc.grand_total}


@frappe.whitelist(methods=["POST"])
def place_award(name: str) -> dict:
	"""An award's draft Sales Order (made by rx_pharmily, which knows no branches) put on the
	person's branch, as the Sales order form makes its orders: sold from their branch's
	warehouse, on that branch's cost center, every line from it."""
	_need()
	from rx_ui import scope
	from rx_ui.forms.sales_order import _sell_from

	doc = frappe.get_doc(SO, name)
	if not doc.get("rx_pharmily_rfq_id") or doc.docstatus != 0:
		frappe.throw(_("{0} isn't a draft order from an RxPharmily award.").format(name))
	doc.check_permission("write")
	wh = scope.default_warehouse([w["name"] for w in _sell_from()])
	if not wh:
		return {"name": name, "warehouse": None}
	company = frappe.db.get_value("Warehouse", wh, "company")
	if company != doc.company:  # the branch's company: what belonged to the other one goes
		doc.company = company
		doc.taxes_and_charges = None
		doc.set("taxes", [])
	doc.set_warehouse = wh
	doc.cost_center = scope.warehouse_cost_center(wh) or frappe.get_cached_value("Company", company, "cost_center")
	for row in doc.items:
		row.warehouse = wh
		row.cost_center = doc.cost_center
	doc.save()
	return {"name": name, "warehouse": wh}
