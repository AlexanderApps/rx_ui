"""A simple form over a desk form: what the person fills, how the document is built.

A Definition lists a few header fields (Field) and, optionally, item lines (Lines).
The shared screens (frontend/src/pages/forms) draw any definition; the API
(rx_ui.api.forms) reads, lists, saves and submits through it. The document is always
built on the server, with ERPNext's own functions where they exist, so its rules hold.

A definition can refuse to edit a document it can't show faithfully (complex()): the
screen shows it read-only with "Open in desk". Fields a site adds to the form's Quick
View (rx_setup → Rx Form View) are offered as extras when they're plain fields.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Callable

import frappe
from frappe import _
from frappe.utils import cint, flt

if TYPE_CHECKING:
	from rx_ui.forms.money import Money

# never offered as extras, whatever the Quick View holds: they change what the document
# does (stock, returns, money, numbering), which is the desk's job
BEHAVIOUR = {
	"company", "naming_series", "amended_from", "currency", "conversion_rate", "plc_conversion_rate",
	"price_list_currency", "buying_price_list", "selling_price_list", "update_stock", "is_return",
	"return_against", "is_paid", "is_opening", "is_subcontracted", "is_internal_supplier",
	"is_internal_customer", "set_posting_time", "taxes_and_charges", "tax_category", "apply_discount_on",
	"discount_amount", "additional_discount_percentage", "ignore_pricing_rule", "disable_rounded_total",
	"is_pos", "pos_profile", "docstatus", "status", "voucher_type", "multi_currency", "is_system_generated",
}

TYPES = ("data", "text", "int", "float", "currency", "date", "select", "link", "check")
# desk field types a Quick View field may have to be offered as an extra
PLAIN = {
	"Data": "data",
	"Small Text": "text",
	"Text": "text",
	"Long Text": "text",
	"Int": "int",
	"Float": "float",
	"Currency": "currency",
	"Date": "date",
	"Select": "select",
	"Link": "link",
	"Check": "check",
}


@dataclass
class Field:
	fieldname: str
	label: str
	type: str = "data"
	required: bool = False
	options: Any = None  # select: [value] or [{value, label}]; link: the doctype
	default: Any = None  # a value, or f(definition) -> value
	description: str = ""
	show_if: dict | None = None  # {"field": x, "in": [...]} or {"field": x, "set": True}
	fills_lines: bool = False  # choosing a value fills the lines (Definition.fill)
	reprices: bool = False  # choosing a value prices the lines again (Definition.item_rate)
	search: Callable | None = None  # f(txt, values) -> [{value, label, description}]
	link_filters: Callable | None = None  # f(values) -> filters for the generic search
	extra: bool = False  # from the Quick View
	auto: bool = False  # follows the server's choice (forms.preview) until the person picks a value

	def as_dict(self, d: "Definition") -> dict:
		default = self.default(d) if callable(self.default) else self.default
		opts = self.options
		if self.type == "select" and opts:
			opts = [o if isinstance(o, dict) else {"value": o, "label": _(o)} for o in opts]
		return {
			"fieldname": self.fieldname,
			"label": _(self.label),
			"type": self.type,
			"required": self.required,
			"options": opts,
			"default": default,
			"description": _(self.description) if self.description else "",
			"show_if": self.show_if,
			"fills_lines": self.fills_lines,
			"reprices": self.reprices,
			"extra": self.extra,
			"auto": self.auto,
		}


@dataclass
class Lines:
	table: str = "items"
	rate: bool = False  # the person enters the rate
	qty_label: str = "Qty"
	rate_label: str = "Rate"
	item_filters: dict = field(default_factory=lambda: {"is_stock_item": 1})
	link_keys: tuple = ()  # row fields carried to and from the screen (e.g. pr_detail)
	priced: bool = False  # a new line's rate is the definition's item_rate (else the last purchase rate)
	empty_text: str = "Scan or search the items."
	units: bool = False  # a line may be in any of its item's units (UOM), priced in it
	default_unit: str | None = None  # the item's field with a new line's unit (purchase_uom, sales_uom)


class Definition:
	key: str = ""
	doctype: str = ""
	label: str = ""
	description: str = ""
	icon: str = "file-text"
	section: str = ""
	title_field: str | None = None  # shown in lists
	list_fields: tuple = ()  # (fieldname, label, type)
	lines: Lines | None = None
	submit_label: str = "Submit"
	new_label: str = "New"
	skip_extras: tuple = ()  # Quick View fields this form never offers
	listed: bool = True  # an action of its own (boot); False when another screen leads to it
	disabled: bool = False  # switched off: not offered anywhere (rx_ui.api.boot, "Screens switched off")
	parent: dict | None = None  # the page it sits under ({label, to}: breadcrumbs, the phone's back)
	screens: tuple = ()  # other screens (boot action keys) linked from its header, where the person may use them
	money: Money | None = None  # taxes and discounts (rx_ui.forms.money)

	# ---- what the screen shows -----------------------------------------------------------
	def fields(self) -> list[Field]:
		return []

	def can_use(self, user: str | None = None) -> bool:
		return bool(frappe.has_permission(self.doctype, "create", user=user or frappe.session.user))

	def list_filters(self) -> list:
		return []

	def quick_view(self) -> list[Field]:
		"""Plain fields the site's Quick View (rx_setup) adds to this form, not already shown."""
		names = quick_view_names(self.doctype)
		shown = {f.fieldname for f in self.fields()} | {self.lines.table if self.lines else ""}
		meta = frappe.get_meta(self.doctype)
		out = []
		for n in names:
			df = meta.get_field(n)
			if not df or n in shown or n in BEHAVIOUR or n in self.skip_extras or df.fieldtype not in PLAIN or df.hidden or df.read_only or df.fetch_from:
				continue
			out.append(
				Field(
					n,
					df.label or n,
					PLAIN[df.fieldtype],
					required=bool(df.reqd),
					options=(
						[o for o in (df.options or "").split("\n") if o]
						if df.fieldtype == "Select"
						else df.options if df.fieldtype == "Link" else None
					),
					default=df.default if df.default and not str(df.default).startswith(("eval", "__")) else None,
					description=df.description or "",
					extra=True,
				)
			)
		return out

	def money_fields(self) -> list[Field]:
		"""The Taxes field (rx_ui.forms.money), when the form has taxes."""
		if not self.money:
			return []
		from rx_ui.forms import money

		return [
			Field(
				money.TAXES,
				"Taxes",
				"link",
				options=self.money.taxes,
				search=money.search(self.money.taxes),
				auto=True,
				description="The supplier's or customer's default until you pick one.",
			)
		]

	def all_fields(self) -> list[Field]:
		return self.fields() + self.money_fields() + self.quick_view()

	def field(self, fieldname: str) -> Field | None:
		return next((f for f in self.all_fields() if f.fieldname == fieldname), None)

	def context(self) -> dict:
		"""Anything else the screen needs (e.g. a currency)."""
		return {}

	def as_dict(self) -> dict:
		slug = frappe.scrub(self.doctype).replace("_", "-")
		return {
			"key": self.key,
			"doctype": self.doctype,
			"label": _(self.label),
			"description": _(self.description),
			"icon": self.icon,
			"title_field": self.title_field,
			"fields": [f.as_dict(self) for f in self.all_fields()],
			"lines": None
			if not self.lines
			else {
				"rate": self.lines.rate,
				"qty_label": _(self.lines.qty_label),
				"rate_label": _(self.lines.rate_label),
				"empty_text": _(self.lines.empty_text),
				"discount": bool(self.money and self.money.line_discount and self.lines.rate),
				"units": self.lines.units,
			},
			"money": self.money.as_dict() if self.money else None,
			"list_fields": [{"fieldname": f, "label": _(l), "type": t} for f, l, t in self.list_fields],
			"list_tabs": list(self.list_tabs()),
			"submit_label": _(self.submit_label),
			"new_label": _(self.new_label),
			"can_submit": self.can_submit_new(),
			"parent": self.parent,
			"screens": list(self.screens),
			"desk_new_url": f"/app/{slug}/new",
			"desk_list_url": f"/app/{slug}",
			"context": self.context(),
		}

	# ---- submitting ------------------------------------------------------------------------------------
	def can_submit_new(self) -> bool:
		return bool(frappe.has_permission(self.doctype, "submit"))

	def can_submit(self, doc) -> bool:
		return bool(frappe.has_permission(self.doctype, "submit", doc=doc))

	def submit(self, doc) -> None:
		"""The submit button (a definition may go through a workflow instead)."""
		doc.submit()

	# ---- reading a document ---------------------------------------------------------------------
	def values_of(self, doc) -> dict:
		out = {f.fieldname: doc.get(f.fieldname) for f in self.all_fields()}
		if self.money:
			from rx_ui.forms import money

			out.update(money.values_of(doc))
		return out

	def labels_of(self, doc) -> dict:
		"""Labels for values the screen can't name by itself (link field -> label)."""
		if not self.money:
			return {}
		from rx_ui.forms import money

		return {money.TAXES: money.label(doc, self.money.taxes)}

	def lines_of(self, doc) -> list[dict]:
		if not self.lines:
			return []
		out = []
		rows = doc.get(self.lines.table) or []
		units = units_of([r.item_code for r in rows]) if self.lines.units else {}
		for r in rows:
			line = {
				"name": r.name,
				"item_code": r.item_code,
				"item_name": r.item_name,
				"qty": flt(r.qty),
				"uom": r.get("uom") or r.get("stock_uom"),
				"rate": flt(r.get("rate")),
				"amount": flt(r.get("amount")),
				"rate_locked": False,
			}
			for k in self.lines.link_keys:
				line[k] = r.get(k)
			if self.money and self.money.line_discount:
				from rx_ui.forms import money

				money.line_of(r, line)
			if self.lines.units:
				line["uoms"] = units.get(r.item_code) or []
				line["conversion_factor"] = flt(r.get("conversion_factor")) or 1
				line["uom_locked"] = self.uom_locked(r)
			out.append(line)
		return out

	def note(self, doc) -> dict | None:
		"""Something to know about the document, shown above it: {text, tone: amber|red}."""
		return None

	def steps(self, doc) -> dict | None:
		"""What comes after the document (a Sales Order: deliver, invoice…), or None."""
		return None

	def list_tabs(self) -> dict[str, list]:
		"""Extra list tabs: label -> filters (e.g. a Sales Order's "To deliver")."""
		return {}

	def can_update_items(self, doc) -> bool:
		"""May this person change the lines of the submitted document here (the desk's
		Update Items)? Off unless a definition says how."""
		return False

	def update_items(self, doc, lines: list[dict]) -> None:
		"""Change the submitted document's lines (can_update_items)."""
		frappe.throw(_("{0} can't be changed here: open it in the desk.").format(doc.name))

	def complex(self, doc) -> str | None:
		"""Why this screen can't edit the document faithfully, or None."""
		if doc.meta.has_field("currency") and doc.meta.has_field("company") and doc.get("currency"):
			cur = frappe.get_cached_value("Company", doc.company, "default_currency")
			if cur and doc.currency != cur:
				return _("It's in {0}, not {1}.").format(doc.currency, cur)
		if self.money:
			from rx_ui.forms import money

			return money.complex(self.money, doc)
		return None

	def totals(self, doc) -> dict | None:
		if doc.meta.has_field("grand_total"):
			out = {
				"net_total": flt(doc.get("net_total")),
				"taxes": flt(doc.get("total_taxes_and_charges")),
				"grand_total": flt(doc.get("grand_total")),
				"currency": doc.get("currency"),
			}
			if self.money:
				from rx_ui.forms import money

				out.update(money.totals(doc))
			return out
		return None

	def item_rates(self, item_codes: list[str], values: dict) -> dict[str, float]:
		"""{item: rate} for new lines, by the header's values (Lines.priced)."""
		return {}

	def unit_rates(self, pairs: list[tuple[str, str, float]], values: dict) -> list[float | None]:
		"""A line's price in a unit, for (item, unit, factor) each: priced forms, the item's price
		(item_rates, in its stock unit) × the factor; others, the last purchase rate (per stock
		unit) × the factor. A definition may price a unit of its own (a price list's Box price)."""
		codes = [*dict.fromkeys(p[0] for p in pairs)]
		if self.lines and self.lines.priced:
			stock = self.item_rates(codes, values)
		else:
			stock = dict(frappe.get_all("Item", {"name": ("in", codes or [""])}, ["name", "last_purchase_rate"], as_list=True))
		return [flt(stock[i]) * flt(f) if stock.get(i) is not None else None for i, _u, f in pairs]

	def default_unit(self, item: dict) -> str:
		"""A new line's unit: the item's purchase or sales unit when it's one of its units, else its stock unit."""
		u = item.get(self.lines.default_unit) if self.lines and self.lines.default_unit else None
		return u or item.get("stock_uom")

	def uom_locked(self, row) -> bool:
		"""A line whose unit stays: one from another document (a delivery, an order)."""
		return any(row.get(k) for k in (self.lines.link_keys if self.lines else ()))

	# ---- building a document ------------------------------------------------------------------------
	def fill(self, fieldname: str, value, values: dict) -> list[dict]:
		"""Lines for a field that fills them (Field.fills_lines)."""
		return []

	def new_doc(self, values: dict, lines: list[dict]):
		return frappe.new_doc(self.doctype)

	def apply(self, doc, values: dict, lines: list[dict]) -> None:
		"""Header fields onto the document, then the lines, then the definition's own work, then
		the taxes and discounts (rx_ui.forms.money)."""
		own = {f.fieldname for f in self.money_fields()}
		for f in self.all_fields():
			if f.fieldname in own:
				continue  # the taxes go on after ERPNext's defaults (money.apply)
			if f.fieldname in values and doc.meta.has_field(f.fieldname):
				# a field the screen hides (show_if) is cleared, not kept from earlier
				doc.set(f.fieldname, _coerce(f, values.get(f.fieldname)) if _shown(f, values) else None)
		if self.lines:
			self.apply_lines(doc, values, lines)
		self.complete(doc, values, lines)
		if self.money:
			from rx_ui.forms import money

			money.apply(self.money, self, doc, values, lines)

	def apply_lines(self, doc, values: dict, lines: list[dict]) -> None:
		"""Rows kept by name (their other fields, links and taxes stay), new rows added,
		rows left out removed."""
		table = self.lines.table
		existing = {r.name: r for r in doc.get(table) or []}
		rows = []
		for line in lines:
			row = existing.get(line.get("name")) if line.get("name") else None
			if row is None:
				row = frappe._dict({"item_code": line.get("item_code")})
				for k in self.lines.link_keys:
					if line.get(k):
						row[k] = line[k]
			row.qty = flt(line.get("qty"))
			if self.lines.rate and line.get("rate") is not None and not self.rate_locked(row):
				row.rate = flt(line.get("rate"))
			if self.lines.units and not self.uom_locked(row):
				set_unit(row, line.get("uom"))
			rows.append(row)
		doc.set(table, [])
		for row in rows:
			doc.append(table, row if isinstance(row, dict) else row.as_dict())
		for row, line in zip(doc.get(table), lines, strict=True):
			self.line_defaults(doc, row, line, values)

	def rate_locked(self, row) -> bool:
		return False

	def line_defaults(self, doc, row, line: dict, values: dict) -> None:
		pass

	def complete(self, doc, values: dict, lines: list[dict]) -> None:
		"""After the fields and lines are set: company, defaults, ERPNext's missing values."""

	def check(self, values: dict, lines: list[dict]) -> None:
		for f in self.all_fields():
			if f.required and _shown(f, values) and values.get(f.fieldname) in (None, ""):
				frappe.throw(_("{0} is required.").format(_(f.label)))
		if self.lines:
			if not [l for l in lines if flt(l.get("qty")) > 0]:
				frappe.throw(_("Add at least one item."))
			for l in lines:
				if flt(l.get("qty")) <= 0:
					frappe.throw(_("{0}: the quantity must be more than 0.").format(l.get("item_name") or l.get("item_code")))
		if self.money:
			from rx_ui.forms import money

			money.check(lines, values)


def units_of(codes) -> dict[str, list[dict]]:
	"""Each item's units: its stock unit (1) first, then its conversions, as {uom, factor}."""
	codes = [*dict.fromkeys(c for c in codes if c)]
	if not codes:
		return {}
	stock = dict(frappe.get_all("Item", {"name": ("in", codes)}, ["name", "stock_uom"], as_list=True))
	out = {c: [{"uom": stock[c], "factor": 1.0}] for c in codes if stock.get(c)}
	for r in frappe.get_all("UOM Conversion Detail", {"parenttype": "Item", "parent": ("in", codes)}, ["parent", "uom", "conversion_factor"], order_by="idx"):
		got = out.get(r.parent)
		if got is not None and r.uom and all(u["uom"] != r.uom for u in got) and flt(r.conversion_factor) > 0:
			got.append({"uom": r.uom, "factor": flt(r.conversion_factor)})
	return out


def set_unit(row, uom) -> None:
	"""The line's unit and its conversion factor (the item's own, never the screen's). No unit
	sent: as it is. A unit the item doesn't have: refused."""
	if not uom:
		return
	units = units_of([row.item_code]).get(row.item_code) or []
	hit = next((u for u in units if u["uom"] == uom), None)
	if not hit:
		frappe.throw(_("{0} isn't one of {1}'s units.").format(uom, row.item_code))
	row.uom = uom
	row.conversion_factor = hit["factor"]


def quick_view_names(doctype: str) -> list[str]:
	"""The field names of the doctype's Quick View (rx_setup → Rx Form View), in order."""
	if not frappe.db.exists("DocType", "Rx Form View"):
		return []
	row = frappe.db.get_value("Rx Form View", {"form": doctype, "enabled": 1}, "fields")
	return [n.strip() for n in (row or "").replace("\n", ",").split(",") if n.strip()]


def _shown(f: Field, values: dict) -> bool:
	s = f.show_if
	if not s:
		return True
	v = values.get(s["field"])
	if "in" in s:
		return v in s["in"]
	if s.get("set") is not None:
		return bool(v) == bool(s["set"])
	return True


def _coerce(f: Field, v):
	if v in ("", None):
		return None if f.type not in ("check", "int", "float", "currency") else 0
	if f.type == "check":
		return 1 if cint(v) else 0
	if f.type == "int":
		return cint(v)
	if f.type in ("float", "currency"):
		return flt(v)
	return v
