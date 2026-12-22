"""Material Request: ask for stock, bought from a supplier or sent from another branch.
rx_setup's transfer rules (who sends, transit) apply when it's a transfer."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import add_days, nowdate

from rx_ui import scope
from rx_ui.forms.base import Definition, Field, Lines

TYPES = [
	{"value": "Purchase", "label": "Buy from a supplier"},
	{"value": "Material Transfer", "label": "Send from another branch or store"},
]


def _mine(txt, values):
	return _pick(scope.my_warehouses(), txt)


def _others(txt, values):
	to = values.get("set_warehouse")
	co = frappe.db.get_value("Warehouse", to, "company") if to else None
	return _pick([w for w in scope.all_stock_warehouses(co) if w["name"] != to], txt)


def _guess_from(d) -> str | None:
	"""Where the person's branch usually gets stock from: the central store that supplies the
	branch they're working at (Rx Branch → Supplied By), else where its last transfer request asked."""
	to = scope.default_warehouse([w["name"] for w in scope.my_warehouses()])
	guess = None
	branch = scope.my_branch()  # the branch they're working at in /rx
	if branch and frappe.get_meta("Rx Branch").has_field("supplied_by"):
		from rx_setup.ui_api.purchasing import branch_store

		guess = branch_store(frappe.db.get_value("Rx Branch", branch, "supplied_by"))
	if not guess and to:
		last = frappe.get_all(
			"Material Request",
			{"docstatus": 1, "material_request_type": "Material Transfer", "set_warehouse": to, "set_from_warehouse": ("is", "set")},
			pluck="set_from_warehouse",
			order_by="creation desc",
			limit=1,
		)
		guess = last[0] if last else None
	if not guess or guess == to or frappe.db.get_value("Warehouse", guess, "disabled"):
		return None
	return guess


def _guess_branch(d) -> str | None:
	"""The ERPNext Branch of where the stock goes (as rx_setup.transfers.fill_branch fills it on
	saving), shown from the start."""
	to = scope.default_warehouse([w["name"] for w in scope.my_warehouses()])
	if not to or not frappe.db.exists("DocType", "Rx Branch"):
		return None
	from rx_setup.ui_api.transfers import branch_of

	rx_branch = branch_of(to)
	return frappe.db.get_value("Rx Branch", rx_branch, "erpnext_branch") if rx_branch else None


def _pick(whs, txt):
	t = (txt or "").lower()
	return [{"value": w["name"], "label": w["label"]} for w in whs if t in w["name"].lower() or t in (w["label"] or "").lower()][:30]


class MaterialRequest(Definition):
	key = "material_request"
	doctype = "Material Request"
	label = "Request stock"
	description = "Ask for items to be bought or sent from another branch"
	icon = "clipboard-list"
	section = "Stock"
	title_field = "title"
	list_fields = (("material_request_type", "Type", "data"), ("schedule_date", "Needed by", "date"), ("status", "Status", "data"))
	lines = Lines(item_filters={"is_stock_item": 1}, empty_text="Scan or search the items you need.")
	new_label = "New request"

	def fields(self):
		out = [
			Field("material_request_type", "What kind", "select", required=True, options=TYPES, default="Purchase"),
			Field(
				"set_warehouse",
				"For",
				"link",
				required=True,
				options="Warehouse",
				search=_mine,
				default=lambda d: scope.default_warehouse([w["name"] for w in scope.my_warehouses()]),
			),
			Field(
				"set_from_warehouse",
				"From",
				"link",
				required=True,
				options="Warehouse",
				search=_others,
				show_if={"field": "material_request_type", "in": ["Material Transfer"]},
				default=_guess_from,
			),
			Field("schedule_date", "Needed by", "date", required=True, default=lambda d: add_days(nowdate(), 3)),
		]
		if frappe.get_meta(self.doctype).has_field("branch"):
			out.append(
				Field("branch", "Branch", "link", options="Branch", default=_guess_branch, description="Optional: filled from where the stock goes.")
			)
		return out

	def note(self, doc):
		"""A transfer request between branches: waiting for the sending branch, or declined and why
		(rx_setup.transfer_requests)."""
		if doc.docstatus != 1:
			return None
		try:
			from rx_setup.ui_api import transfer_requests as TR
		except ImportError:
			return None
		if not doc.meta.has_field(TR.STATE) or not TR.is_between_branches(doc):
			return None
		frm = TR.sides(doc)[0]
		who = frappe.utils.get_fullname(doc.rx_transfer_by) if doc.get("rx_transfer_by") else None
		st = TR.state(doc)
		if st == TR.DECLINED:
			by = f"{frm} ({who})" if who else frm
			return {"tone": "red", "text": _("Declined by {0}: {1}").format(by, doc.get("rx_transfer_reason") or "")}
		if st == TR.WAITING:
			return {"tone": "amber", "text": _("Waiting for {0}'s manager to approve it. Nothing is sent until then.").format(frm)}
		return None

	def complete(self, doc, values, lines):
		doc.company = frappe.db.get_value("Warehouse", doc.set_warehouse, "company") if doc.set_warehouse else doc.company
		mine = {w["name"] for w in scope.my_warehouses()}
		if doc.set_warehouse not in mine:
			frappe.throw(_("You can't request stock for {0}.").format(doc.set_warehouse), frappe.PermissionError)
		items = {
			r.name: r
			for r in frappe.get_all(
				"Item",
				{"name": ("in", [r.item_code for r in doc.items] or ["-"])},
				["name", "item_name", "stock_uom", "description"],
			)
		}
		for row in doc.items:
			it = items.get(row.item_code) or frappe._dict()
			row.item_name = row.item_name or it.item_name
			row.description = row.description or it.description or it.item_name
			row.stock_uom = row.stock_uom or it.stock_uom
			row.uom = row.uom or it.stock_uom
			row.conversion_factor = row.conversion_factor or 1
			row.schedule_date = doc.schedule_date
			row.warehouse = doc.set_warehouse
			row.from_warehouse = doc.set_from_warehouse if doc.material_request_type == "Material Transfer" else None

	def complex(self, doc):
		if why := super().complex(doc):
			return why
		if doc.material_request_type not in [t["value"] for t in TYPES]:
			return _("It's a {0} request.").format(_(doc.material_request_type))
		if any(r.warehouse != doc.set_warehouse for r in doc.items):
			return _("Its lines go to different warehouses.")
		if any((r.uom or r.stock_uom) != r.stock_uom for r in doc.items):
			return _("Some lines are in another unit.")
		return None


DEF = MaterialRequest()
