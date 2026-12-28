"""Settings (the settings dialog): every part of Rx Setup Settings a pharmacy changes for itself
(its "business" sections, and the accounts ones for accounts staff), in groups of collapsible
sections; and Advanced: the platform sections (rx_setup.levels: company, naming, modules,
features, stock policy, warehouses, RxLabel, Quick View tabs, Rx Home, branding, email,
numbering, administration, drift check, backups), for the RxPharm administrator only (System
Manager: the platform level). Passwords and licence keys are never drawn here: they're set in
the desk or come from the environment. What only the desk form can do (the POS Next JSON, Quick View
tabs' fields, roles on Rx Home tiles, the edition preset button…) is linked to there, at the option.
Price rules, markups by item group and credit customer groups are on their own screens (Pricing, Credit). Tables (item groups, units, print documents) are edited
row by row here too.

RxPharmily (when rx_pharmily is installed and switched on): its Settings' sections, keyed
rxp:<section>, through rx_pharmily.ui_api: a Connection card (the status; connecting,
reconnecting and disconnecting stay on the desk) and, once connected, Prices and MediScope.
Who sees and changes them is RxPharmily Settings' own permission (read / write).

index    every section's title, description and its options' labels (no values): enough to
         draw the closed sections and search every option, quick to load
section  one section's options and values, when it's opened
save     one section's changes, saved as the desk form would (Rx Setup's rules: who may change
         which section, rx_setup.levels; its checks on save)

The options are Rx Setup's own (labels, help text, choices, depends-on): this module picks
which sections show and draws nothing itself. Most take effect at once; those marked
"after Apply" reach the system at the next Preview & Apply (Advanced → Preview & Apply, rx_ui.api.setup_apply).
"""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import cint, flt

SETTINGS = "Rx Setup Settings"
DESK = "/app/rx-setup-settings"
GROUPS = [
	("Business", ["sb_company_details"]),
	("Till", ["sb_pos", "sb_pos_credit", "sb_pos_screen", "sb_pos_search", "sb_cart_preview", "sb_send_to_label", "sb_printing_receipts"]),
	("Pricing", ["sb_pricing", "sb_pricing_defaults"]),
	("Buying", ["sb_purchasing", "sb_po_approval"]),
	("Selling", ["sb_selling", "sb_credit_customers", "sb_controlled"]),
	(
		"Stock and items",
		["sb_stock_tables", "sb_item_codes", "sb_item_defaults", "sb_uoms", "sb_uom_units", "sb_counts", "sb_shelf", "sb_alternatives", "sb_transfers", "sb_pings"],
	),
	("Printing", ["sb_printing"]),
	("Chat", ["sb_chat"]),
	("Accounts", ["sb_taxes", "sb_withholding", "sb_write_offs", "sb_cheques"]),
	("RxPharmily", ["rxp:connection", "rxp:sb_prices", "rxp:sb_mediscope"]),
	(
		"Advanced",
		[
			"sb_company", "sb_naming", "sb_modules", "sb_features", "sb_stock", "sb_warehouses", "sb_rxlabel", "sb_item_form",
			"sb_home", "sb_home_tiles", "sb_home_dashboard", "sb_branding", "sb_email", "sb_numbering", "sb_admin", "sb_drift",
			"sb_backups",
		],
	),
]
# groups drawn apart in the dialog's menu: the platform's, for the administrator
ADVANCED = {"Advanced"}
# what a section can't do here (its secret stays in the desk), added to its help
NOTES = {
	"sb_email": "The password is set in Rx Setup in the desk, or comes from the environment variable: it's never shown here.",
	"sb_rxlabel": "The licence key is set in Rx Setup in the desk, or comes from the environment variable: it's never shown here.",
	"sb_backups": "The latest backup's status is in Rx Setup in the desk.",
}
# a section with no fields of its own above its table: drawn as one card with the one before it
CONTINUES = {
	"sb_printing_tables": "sb_printing",
	"sb_warehouses_tables": "sb_warehouses",
	"sb_item_form_tables": "sb_item_form",
	"sb_home_widgets": "sb_home_dashboard",
	"sb_numbering_tables": "sb_numbering",
}
# a section break with no label of its own
LABELS = {"sb_stock_tables": "Item Groups"}
AFTER_APPLY = {
	"sb_item_defaults", "sb_taxes", "sb_company_details", "sb_pos", "sb_pos_credit", "sb_purchasing", "sb_po_approval",
	"sb_stock_tables", "sb_uoms", "sb_uom_units", "sb_printing", "sb_chat", "sb_withholding", "sb_write_offs", "sb_cheques",
	# the platform's: written to the system by their Preview & Apply steps
	"sb_company", "sb_naming", "sb_modules", "sb_stock", "sb_warehouses", "sb_rxlabel", "sb_item_form", "sb_branding",
	"sb_email", "sb_numbering",
}
TYPES = {
	"Check": "check", "Select": "select", "Data": "data", "Small Text": "text", "Text": "text", "Int": "int",
	"Float": "float", "Currency": "currency", "Percent": "percent", "Link": "link", "Autocomplete": "link",
	"Table MultiSelect": "multi", "Attach Image": "image", "Table": "table",
}
# a table's columns: these types only (others stay in the desk)
COLUMN_TYPES = {k: v for k, v in TYPES.items() if v in ("check", "select", "data", "int", "float", "currency", "percent", "link")}
# options only the desk form has (a JSON box, a button, a read-only time): linked to there, field by
# field; never these (a password, the desk's own drawings)
NOT_LINKED = {"Section Break", "Column Break", "Tab Break", "Fold", "Heading", "HTML", "Password"}
# Autocomplete fields with no options of their own: what they pick from
AUTOCOMPLETE = {"credit_default_group": "Customer Group"}


RXP = "rxp:"  # RxPharmily Settings' sections
RXP_CONNECTION = "rxp:connection"


def _rxp():
	"""rx_pharmily's ui_api when its settings are shown here: installed, switched on (Rx Setup →
	Features), and RxPharmily Settings readable by this person; else None."""
	if "rx_pharmily" not in frappe.get_installed_apps():
		return None
	try:
		from rx_pharmily import ui_api as x

		x.SETTINGS_DOCTYPE, x.settings_connection  # noqa: B018 -- an older rx_pharmily: compat names it
	except (ImportError, AttributeError):
		return None
	if not x.switched_on() or not frappe.has_permission(x.SETTINGS_DOCTYPE, "read"):
		return None
	return x


def _connection_card(x) -> dict:
	c = x.settings_connection()
	if c["connected"]:
		desc = _("Connected to {0} as {1}, since {2}.").format(c["facility"] or "?", c["email"] or "?", c["linked_on"] or "?")
		link = _("Reconnect or disconnect")
	else:
		desc = _("{0}. Connect in the desk to share prices and use MediScope here.").format(_(c["status"]))
		link = _("Connect")
	return {
		"label": _("Connection"),
		"description": desc,
		"fields": [],
		"in_desk": [{"fieldname": "", "label": link}],
		"doctype": x.SETTINGS_DOCTYPE,
		"desk": x.SETTINGS_DESK,
		"info": True,
		"connection": c,
	}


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
	"""section key -> {label, description, fields: [docfield], in_desk, doctype, desk} for the
	sections shown: Rx Setup Settings', then RxPharmily Settings' (rxp:…) when shown here."""
	wanted = {s for _g, ss in GROUPS for s in ss if not s.startswith(RXP)}
	out = _collect(SETTINGS, wanted, DESK)
	if x := _rxp():
		card = _connection_card(x)
		out[RXP_CONNECTION] = card
		if card["connection"]["connected"]:  # the desk form shows them only then too
			rxp = _collect(x.SETTINGS_DOCTYPE, set(x.SETTINGS_SECTIONS), x.SETTINGS_DESK, RXP, skip_read_only=True)
			c = card["connection"]
			if prices := rxp.get(RXP + "sb_prices"):
				last = _("Last shared {0}: {1}").format(c["last_sync"], c["last_result"] or "") if c["last_sync"] else _("Not shared yet.")
				if c["last_error"]:
					last += " " + _("Last error: {0}").format(c["last_error"])
				prices["description"] = " ".join(t for t in (prices["description"], last) if t)
			out.update(rxp)
	return out


def _collect(doctype: str, wanted: set[str], desk: str, prefix: str = "", skip_read_only: bool = False) -> dict[str, dict]:
	"""One settings doctype's wanted sections, keyed prefix + section fieldname. skip_read_only:
	its read-only options (a status, a time) aren't drawn or linked (they're in a description)."""
	out, cur = {}, None
	for df in frappe.get_meta(doctype).fields:
		if df.fieldtype == "Section Break":
			raw = df.fieldname if df.fieldname in wanted else CONTINUES.get(df.fieldname) if prefix + (CONTINUES.get(df.fieldname) or "") in out else None
			cur = prefix + raw if raw else None
			if cur and cur not in out:
				desc = " ".join(x for x in (_(df.description or ""), _(NOTES[raw]) if raw in NOTES else "") if x)
				out[cur] = {"label": _(df.label or LABELS.get(raw, "")), "description": desc, "fields": [], "in_desk": [], "doctype": doctype, "desk": desk}
			continue
		if not cur or df.hidden or (skip_read_only and df.read_only):
			continue
		if df.fieldtype in TYPES:
			out[cur]["fields"].append(df)
			if df.fieldtype == "Table":  # its columns drawn only in the desk
				rest = [c for c in frappe.get_meta(df.options).fields if not c.hidden and c.fieldtype not in COLUMN_TYPES and c.fieldtype not in NOT_LINKED]
				if rest:
					out[cur]["in_desk"].append({"fieldname": df.fieldname, "label": f"{_(df.label)}: {', '.join(_(c.label) for c in rest)}"})
		elif df.fieldtype not in NOT_LINKED:
			out[cur]["in_desk"].append({"fieldname": df.fieldname, "label": _(df.label or df.fieldname)})
	return out


def _level_of(section: str) -> str:
	from rx_setup.ui_api.levels import section_levels

	return section_levels().get(section, "business")


def _editable(key: str, s: dict | None = None) -> bool:
	"""May this person change the section? RxPharmily's: its Settings' write permission."""
	if key.startswith(RXP):
		return not (s or {}).get("info") and bool(frappe.has_permission((s or {}).get("doctype") or "RxPharmily Settings", "write"))
	return _level_of(key) in _levels()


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
			if not k.startswith(RXP):  # RxPharmily's: shown only to who may read its Settings (_rxp)
				level = _level_of(k)
				if level not in mine and level != "business":  # taxes: accounts staff only
					continue
			rows.append(
				{
					"key": k,
					"label": s["label"] or _(label),
					"description": s["description"],
					"editable": _editable(k, s),
					"info": bool(s.get("info")),
					"after_apply": k in AFTER_APPLY,
					"fields": [{"fieldname": f.fieldname, "label": _(f.label or ""), "description": _(f.description or "")} for f in s["fields"]],
					# in the desk only: opened there at the option (the desk form scrolls to #fieldname)
					"in_desk": [{**d, "url": f"{s['desk']}#{d['fieldname']}" if d["fieldname"] else s["desk"]} for d in s["in_desk"]],
				}
			)
		if rows:
			g = {"label": _(label), "sections": rows, "advanced": label in ADVANCED}
			if keys[0].startswith(RXP):  # its own desk form and line
				g.update(desk_url=secs[rows[0]["key"]]["desk"], desk_label=_("RxPharmily Settings in the desk"), description=_("The pharmacy's link to RxPharmily: what it shares there and who may use MediScope."))
			groups.append(g)
	from rx_ui.api.setup_apply import can_apply

	return {"groups": groups, "desk_url": DESK, "can_apply": can_apply()}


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
	elif t == "table":
		cols = _columns(df)
		out["columns"] = [_column(c) for c in cols]
		# rows can be added and taken out unless the table is a fixed list (only ticks change)
		out["can_add"] = any(not c.read_only for c in cols if COLUMN_TYPES[c.fieldtype] != "check")
	return out


def _columns(df) -> list:
	return [c for c in frappe.get_meta(df.options).fields if c.fieldtype in COLUMN_TYPES and not c.hidden]


def _column(c) -> dict:
	t = COLUMN_TYPES[c.fieldtype]
	out = {"fieldname": c.fieldname, "label": _(c.label or ""), "type": t, "read_only": cint(c.read_only), "reqd": cint(c.reqd)}
	if t == "select":
		out["options"] = (c.options or "").split("\n")
	elif t == "link":
		out["doctype"] = c.options
	return out


def _coerce(t: str, v):
	if t == "check":
		return cint(v)
	if t == "int":
		return cint(v) if v not in (None, "") else None
	if t in ("float", "currency", "percent"):
		return flt(v) if v not in (None, "") else None
	return v if v not in ("",) else None


def _set_table(doc, df, rows) -> None:
	"""A table's rows as edited: existing rows (by name) keep what can't be edited; new rows and
	taking rows out only where the table allows it."""
	cols = _columns(df)
	editable = [c for c in cols if not c.read_only]
	can_add = any(not c.read_only for c in cols if COLUMN_TYPES[c.fieldtype] != "check")
	existing = {r.name: r for r in doc.get(df.fieldname) or []}
	out, seen = [], set()
	for i, row in enumerate(rows or [], start=1):
		r = existing.get(row.get("name"))
		if r is None and not can_add:
			continue
		values = {c.fieldname: _coerce(COLUMN_TYPES[c.fieldtype], row.get(c.fieldname)) for c in editable}
		if not any(v not in (None, 0) for v in values.values()) and r is None:
			continue  # an empty new row
		for c in editable:
			if c.reqd and values[c.fieldname] in (None, ""):
				frappe.throw(_("{0}, row {1}: {2} is needed.").format(_(df.label), i, _(c.label)))
		if r is None:
			out.append(values)
		else:
			r.update(values)
			out.append(r)
			seen.add(r.name)
	if not can_add:  # a fixed list: rows not sent stay as they are
		out += [r for n, r in existing.items() if n not in seen]
	doc.set(df.fieldname, out)
	for i, r in enumerate(doc.get(df.fieldname), start=1):  # kept rows had their old places
		r.idx = i


def _value(doc, df):
	v = doc.get(df.fieldname)
	t = TYPES[df.fieldtype]
	if t == "multi":
		field, _dt = _multi_link(df)
		return [r.get(field) for r in v or [] if r.get(field)]
	if t == "table":
		cols = _columns(df)
		return [{"name": r.name, **{c.fieldname: r.get(c.fieldname) for c in cols}} for r in v or []]
	if t == "check":
		return cint(v)
	return v


def _may_see(key: str) -> None:
	"""A section beyond the person's levels isn't theirs to read either (the menu doesn't show
	it): the platform's for the administrator, the accounts ones for accounts staff. Business
	sections show to all who use Settings (view only without the business level)."""
	if key.startswith(RXP):
		if not _rxp():
			frappe.throw(_("That section isn't yours to see."), frappe.PermissionError)
		return
	level = _level_of(key)
	if level != "business" and level not in _levels():
		frappe.throw(_("That section isn't yours to see."), frappe.PermissionError)


@frappe.whitelist()
def section(key: str) -> dict:
	_need()
	s = _sections().get(key)
	if not s:
		frappe.throw(_("No section {0}").format(key))
	_may_see(key)
	doc = frappe.get_cached_doc(s["doctype"])
	fields = [_field(df) for df in s["fields"]]
	fills = _presets() if s["doctype"] == SETTINGS else {}
	for f in fields:  # a choice that ticks other options (a purchase or selling flow)
		if f["fieldname"] in fills:
			f["fills"] = fills[f["fieldname"]]
	return {
		"key": key,
		"editable": _editable(key, s),
		"fields": fields,
		"values": {df.fieldname: _value(doc, df) for df in s["fields"]},
	}


def _presets() -> dict:
	from rx_setup.ui_api.settings_form import presets

	return presets()


@frappe.whitelist(methods=["POST"])
def save(key: str, values) -> dict:
	"""This section's changes only, saved through Rx Setup's own checks."""
	_need()
	s = _sections().get(key)
	if not s:
		frappe.throw(_("No section {0}").format(key))
	_may_see(key)
	if not _editable(key, s):
		frappe.throw(_("You can't change {0}.").format(s["label"]), frappe.PermissionError)
	values = json.loads(values) if isinstance(values, str) else (values or {})
	doc = frappe.get_single(s["doctype"])
	# a flow picked anew also sets its ticks kept in another section (Approve Purchase Orders), as
	# the desk form does
	mine = {df.fieldname for df in s["fields"]}
	for select, choices in (_presets() if s["doctype"] == SETTINGS else {}).items():
		if select in mine and values.get(select) and values[select] != doc.get(select):
			for f, tick in (choices.get(values[select]) or {}).items():
				if f not in mine:
					doc.set(f, tick)
	for df in s["fields"]:
		if df.fieldname not in values:
			continue
		v = values[df.fieldname]
		t = TYPES[df.fieldtype]
		if t == "multi":
			field, _dt = _multi_link(df)
			doc.set(df.fieldname, [{field: x} for x in dict.fromkeys(v or []) if x])
		elif t == "table":
			_set_table(doc, df, v)
		elif t == "check":
			doc.set(df.fieldname, cint(v))
		elif t in ("int",):
			doc.set(df.fieldname, cint(v) if v not in (None, "") else None)
		elif t in ("float", "currency", "percent"):
			doc.set(df.fieldname, flt(v) if v not in (None, "") else None)
		else:
			doc.set(df.fieldname, v if v not in ("",) else None)
	doc.flags.ignore_mandatory = True  # a section saves on its own; the rest of the form isn't touched
	doc.save()  # the doctype's own checks (RxPharmily: a selling price list)
	frappe.clear_document_cache(s["doctype"], s["doctype"])
	return section(key)


@frappe.whitelist()
def search_link(key: str, fieldname: str, txt: str = "", column: str | None = None) -> list[dict]:
	"""Choices for a link or multi-select option of a section, or a table's link column."""
	_need()
	_may_see(key)
	s = _sections().get(key)
	df = next((f for f in (s or {}).get("fields", []) if f.fieldname == fieldname), None)
	if not df:
		frappe.throw(_("No option {0}").format(fieldname))
	if column:
		c = next((c for c in _columns(df) if c.fieldname == column and COLUMN_TYPES[c.fieldtype] == "link"), None)
		if not c:
			frappe.throw(_("No column {0}").format(column))
		dt = c.options
	else:
		dt = _field(df).get("doctype")
	if not dt:
		return []
	meta = frappe.get_meta(dt)
	filters = {}
	if meta.has_field("disabled"):
		filters["disabled"] = 0
	if meta.has_field("enabled"):
		filters["enabled"] = 1
	if dt == "DocType":
		filters.update({"istable": 0, "issingle": 0})  # documents only
	if dt == "Price List" and key.startswith(RXP):
		filters["selling"] = 1  # RxPharmily shares a selling price list
	if meta.has_field("is_group") and dt in ("Item Group", "Customer Group", "Supplier Group"):
		pass  # groups of groups can be chosen too
	rows = frappe.get_list(dt, filters=filters, or_filters=[["name", "like", f"%{txt}%"]] if txt else None, pluck="name", order_by="name", limit_page_length=30)
	return [{"value": r, "label": r} for r in rows]
