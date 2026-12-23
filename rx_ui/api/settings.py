"""Settings (/rx/settings): the parts of Rx Setup Settings a pharmacy changes for itself (its
"business" sections, and taxes for accounts staff), in groups of collapsible sections.

index    every section's title, description and its options' labels (no values): enough to
         draw the closed sections and search every option, quick to load
section  one section's options and values, when it's opened
save     one section's changes, saved as the desk form would (Rx Setup's rules: who may change
         which section, rx_setup.levels; its checks on save)

The options are Rx Setup's own (labels, help text, choices, depends-on): this module picks
which sections show and draws nothing itself. Most take effect at once; those marked
"after Apply" reach the system when the owner runs Preview & Apply in Rx Setup.
"""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import cint, flt

SETTINGS = "Rx Setup Settings"
GROUPS = [
	("Business", ["sb_company_details"]),
	("Till", ["sb_pos_screen", "sb_pos_search", "sb_cart_preview", "sb_printing_receipts"]),
	("Pricing", ["sb_pricing", "sb_pricing_defaults"]),
	("Stock and items", ["sb_item_codes", "sb_item_defaults", "sb_shelf", "sb_alternatives", "sb_transfers", "sb_pings"]),
	("Selling", ["sb_credit_customers", "sb_controlled"]),
	("Taxes", ["sb_taxes"]),
]
AFTER_APPLY = {"sb_item_defaults", "sb_taxes", "sb_company_details"}
TYPES = {
	"Check": "check", "Select": "select", "Data": "data", "Small Text": "text", "Text": "text", "Int": "int",
	"Float": "float", "Currency": "currency", "Percent": "percent", "Link": "link", "Autocomplete": "link",
	"Table MultiSelect": "multi", "Attach Image": "image",
}
# Autocomplete fields with no options of their own: what they pick from
AUTOCOMPLETE = {"credit_default_group": "Customer Group"}


def _on() -> bool:
	return "rx_setup" in frappe.get_installed_apps() and bool(frappe.db.exists("DocType", SETTINGS))


def _levels() -> set[str]:
	from rx_setup.ui_api.levels import levels

	return levels()


def can_use(user: str | None = None) -> bool:
	if not _on():
		return False
	from rx_setup.ui_api.levels import levels

	return bool(levels(user) & {"business", "accounts"})


def _need() -> None:
	if not can_use():
		frappe.throw(_("Settings are for the owner and managers."), frappe.PermissionError)


def _sections() -> dict[str, dict]:
	"""section fieldname -> {label, description, fields: [docfield]} for the sections shown."""
	wanted = {s for _g, ss in GROUPS for s in ss}
	out, cur = {}, None
	for df in frappe.get_meta(SETTINGS).fields:
		if df.fieldtype == "Section Break":
			cur = df.fieldname if df.fieldname in wanted else None
			if cur:
				out[cur] = {"label": _(df.label or ""), "description": _(df.description or ""), "fields": []}
			continue
		if cur and df.fieldtype in TYPES and not df.hidden:
			out[cur]["fields"].append(df)
	return out


def _level_of(section: str) -> str:
	from rx_setup.ui_api.levels import section_levels

	return section_levels().get(section, "business")


@frappe.whitelist()
def index() -> dict:
	_need()
	mine = _levels()
	secs = _sections()
	groups = []
	for label, keys in GROUPS:
		rows = []
		for k in keys:
			s = secs.get(k)
			if not s:
				continue
			level = _level_of(k)
			if level not in mine and level != "business":  # taxes: accounts staff only
				continue
			rows.append(
				{
					"key": k,
					"label": s["label"] or _(label),
					"description": s["description"],
					"editable": level in mine,
					"after_apply": k in AFTER_APPLY,
					"fields": [{"fieldname": f.fieldname, "label": _(f.label or ""), "description": _(f.description or "")} for f in s["fields"]],
				}
			)
		if rows:
			groups.append({"label": _(label), "sections": rows})
	return {"groups": groups, "desk_url": "/app/rx-setup-settings"}


def _multi_link(df) -> tuple[str | None, str | None]:
	"""The doctype a Table MultiSelect picks from (its child's one Link field)."""
	child = frappe.get_meta(df.options)
	link = next((c for c in child.fields if c.fieldtype == "Link"), None)
	return (link.fieldname, link.options) if link else (None, None)


def _field(df) -> dict:
	t = TYPES[df.fieldtype]
	out = {
		"fieldname": df.fieldname,
		"label": _(df.label or ""),
		"description": _(df.description or ""),
		"type": t,
		"depends_on": df.depends_on or None,
	}
	if t == "select":
		out["options"] = [o for o in (df.options or "").split("\n")]
	elif t == "link":
		out["doctype"] = df.options if df.fieldtype == "Link" else AUTOCOMPLETE.get(df.fieldname)
	elif t == "multi":
		out["doctype"] = _multi_link(df)[1]
	return out


def _value(doc, df):
	v = doc.get(df.fieldname)
	t = TYPES[df.fieldtype]
	if t == "multi":
		field, _dt = _multi_link(df)
		return [r.get(field) for r in v or [] if r.get(field)]
	if t == "check":
		return cint(v)
	return v


@frappe.whitelist()
def section(key: str) -> dict:
	_need()
	s = _sections().get(key)
	if not s:
		frappe.throw(_("No section {0}").format(key))
	doc = frappe.get_cached_doc(SETTINGS)
	return {
		"key": key,
		"editable": _level_of(key) in _levels(),
		"fields": [_field(df) for df in s["fields"]],
		"values": {df.fieldname: _value(doc, df) for df in s["fields"]},
	}


@frappe.whitelist(methods=["POST"])
def save(key: str, values) -> dict:
	"""This section's changes only, saved through Rx Setup's own checks."""
	_need()
	s = _sections().get(key)
	if not s:
		frappe.throw(_("No section {0}").format(key))
	if _level_of(key) not in _levels():
		frappe.throw(_("You can't change {0}.").format(s["label"]), frappe.PermissionError)
	values = json.loads(values) if isinstance(values, str) else (values or {})
	doc = frappe.get_single(SETTINGS)
	for df in s["fields"]:
		if df.fieldname not in values:
			continue
		v = values[df.fieldname]
		t = TYPES[df.fieldtype]
		if t == "multi":
			field, _dt = _multi_link(df)
			doc.set(df.fieldname, [{field: x} for x in dict.fromkeys(v or []) if x])
		elif t == "check":
			doc.set(df.fieldname, cint(v))
		elif t in ("int",):
			doc.set(df.fieldname, cint(v) if v not in (None, "") else None)
		elif t in ("float", "currency", "percent"):
			doc.set(df.fieldname, flt(v) if v not in (None, "") else None)
		else:
			doc.set(df.fieldname, v if v not in ("",) else None)
	doc.flags.ignore_mandatory = True  # a section saves on its own; the rest of the form isn't touched
	doc.save()
	frappe.clear_document_cache(SETTINGS, SETTINGS)
	return section(key)


@frappe.whitelist()
def search_link(key: str, fieldname: str, txt: str = "") -> list[dict]:
	"""Choices for a link or multi-select option of a section."""
	_need()
	s = _sections().get(key)
	df = next((f for f in (s or {}).get("fields", []) if f.fieldname == fieldname), None)
	if not df:
		frappe.throw(_("No option {0}").format(fieldname))
	f = _field(df)
	dt = f.get("doctype")
	if not dt:
		return []
	meta = frappe.get_meta(dt)
	filters = {}
	if meta.has_field("disabled"):
		filters["disabled"] = 0
	if meta.has_field("enabled"):
		filters["enabled"] = 1
	if meta.has_field("is_group") and dt in ("Item Group", "Customer Group", "Supplier Group"):
		pass  # groups of groups can be chosen too
	rows = frappe.get_list(dt, filters=filters, or_filters=[["name", "like", f"%{txt}%"]] if txt else None, pluck="name", order_by="name", limit_page_length=30)
	return [{"value": r, "label": r} for r in rows]
