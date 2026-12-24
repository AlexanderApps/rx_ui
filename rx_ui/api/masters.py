"""Groups and brands (/rx/lists/<kind>, Settings → Set up): item groups, customer groups and
supplier groups (trees), brands and manufacturers (flat lists). Add, rename, move (another
parent group), switch off (rx_setup's Disabled check: hidden from pickers, what uses it
keeps it) and delete what nothing uses. Each shows how many records use it.

What Rx Setup looks after is marked and left to it: the item groups in Rx Setup Settings
(kept on by its apply, so they're renamed, switched off or deleted there) and the credit
customer groups' terms (set on the Credit screen). The person's own permissions on each list
apply (create, write, delete).

kinds   the lists this person may open, for the screen's tabs
rows    one list: each entry, its parent and depth, what uses it, what may be done to it
save    add one, or change one (its name, parent, the list's own fields)
toggle  switch one off or on
remove  delete one that nothing uses and that has no entries under it
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import cint

# kind -> the list: doctype, its parent field (a tree), what uses it, its own fields
KINDS = {
	"item-groups": {
		"label": "Item groups",
		"doctype": "Item Group",
		"parent": "parent_item_group",
		"uses": [("Item", "item_group", "items")],
		"fields": [("rx_code_prefix", "Item code prefix", "data")],
	},
	"customer-groups": {
		"label": "Customer groups",
		"doctype": "Customer Group",
		"parent": "parent_customer_group",
		"uses": [("Customer", "customer_group", "customers")],
		"fields": [("default_price_list", "Default price list", "link:Price List"), ("payment_terms", "Payment terms", "link:Payment Terms Template")],
	},
	"supplier-groups": {
		"label": "Supplier groups",
		"doctype": "Supplier Group",
		"parent": "parent_supplier_group",
		"uses": [("Supplier", "supplier_group", "suppliers")],
		"fields": [("payment_terms", "Payment terms", "link:Payment Terms Template")],
	},
	"brands": {
		"label": "Brands",
		"doctype": "Brand",
		"parent": None,
		"uses": [("Item", "brand", "items")],
		"fields": [("description", "Description", "text")],
	},
	"manufacturers": {
		"label": "Manufacturers",
		"doctype": "Manufacturer",
		"parent": None,
		"uses": [("Item Manufacturer", "manufacturer", "items"), ("Item", "default_item_manufacturer", None)],
		"fields": [("full_name", "Full name", "data"), ("country", "Country", "link:Country")],
	},
}
DISABLED = "disabled"


def _kind(kind: str) -> dict:
	k = KINDS.get(kind)
	if not k:
		frappe.throw(_("No such list: {0}").format(kind), frappe.DoesNotExistError)
	return k


def _may(k: dict, ptype: str = "read", user: str | None = None) -> bool:
	return bool(frappe.has_permission(k["doctype"], ptype, user=user))


def can_use(user: str | None = None) -> bool:
	"""Settings → Set up: for those who may change one of the lists."""
	return any(_may(k, "write", user) or _may(k, "create", user) for k in KINDS.values())


def _need(k: dict, ptype: str) -> None:
	if not _may(k, ptype):
		frappe.throw(_("You can't change {0}.").format(_(k["label"]).lower()), frappe.PermissionError)


def _fields(k: dict) -> list[tuple]:
	meta = frappe.get_meta(k["doctype"])
	return [f for f in k["fields"] if meta.has_field(f[0])]


def _managed(kind: str) -> tuple[set, set]:
	"""(item groups Rx Setup keeps, customer groups whose terms it sets)."""
	if "rx_setup" not in frappe.get_installed_apps():
		return set(), set()
	from rx_setup.ui_api.masters import credit_groups, setup_item_groups

	if kind == "item-groups":
		return {g.casefold() for g in setup_item_groups()}, set()
	if kind == "customer-groups":
		return set(), {g.casefold() for g in credit_groups()}
	return set(), set()


@frappe.whitelist()
def kinds() -> list[dict]:
	return [
		{"key": key, "label": _(k["label"]), "tree": bool(k["parent"]), "can_add": _may(k, "create"), "can_edit": _may(k, "write"), "can_delete": _may(k, "delete")}
		for key, k in KINDS.items()
		if _may(k)
	]


def _uses(k: dict, names: list[str]) -> dict[str, int]:
	out = dict.fromkeys(names, 0)
	if not names:
		return out
	for dt, field, _word in k["uses"]:
		if not frappe.get_meta(dt).has_field(field):
			continue
		for name, n in frappe.db.sql(f"select `{field}`, count(*) from `tab{dt}` where `{field}` in %(n)s group by `{field}`", {"n": names}):  # noqa: S608 -- fields from KINDS
			if name in out:
				out[name] += n
	return out


@frappe.whitelist()
def rows(kind: str) -> dict:
	k = _kind(kind)
	if not _may(k):
		frappe.throw(_("You can't see {0}.").format(_(k["label"]).lower()), frappe.PermissionError)
	meta = frappe.get_meta(k["doctype"])
	has_off = meta.has_field(DISABLED)
	tree = bool(k["parent"])
	extra = [f[0] for f in _fields(k)]
	cols = ["name", *extra] + ([k["parent"], "is_group", "lft"] if tree else []) + ([DISABLED] if has_off else [])
	recs = frappe.get_all(k["doctype"], fields=cols, order_by="lft asc" if tree else "name asc", limit_page_length=0)
	uses = _uses(k, [r.name for r in recs])
	setup, credit = _managed(kind)
	tabs = _till_tabs() if kind == "item-groups" else set()
	children: dict[str, int] = {}
	if tree:
		for r in recs:
			children[r.get(k["parent"]) or ""] = children.get(r.get(k["parent"]) or "", 0) + 1
	depth: dict[str, int] = {}
	out = []
	for r in recs:
		parent = r.get(k["parent"]) if tree else None
		depth[r.name] = depth.get(parent, -1) + 1 if parent else 0
		root = tree and not parent
		out.append(
			{
				"name": r.name,
				"parent": parent,
				"depth": depth[r.name],
				"is_group": cint(r.get("is_group")) if tree else 0,
				"root": root,
				"disabled": cint(r.get(DISABLED)) if has_off else 0,
				"uses": uses.get(r.name, 0),
				"children": children.get(r.name, 0),
				"values": {f: r.get(f) for f in extra},
				# Rx Setup's: its item groups are changed in Settings; a credit group's terms on Credit
				"in_setup": r.name.casefold() in setup,
				"credit": r.name.casefold() in credit,
				# a tab on the tills (Rx Setup Settings → POS → Till Group Tabs), with all under it
				"till_tab": r.name.casefold() in tabs,
			}
		)
	use_word = next((w for _dt, _f, w in k["uses"] if w), "records")
	return {
		"kind": kind,
		"label": _(k["label"]),
		"tree": tree,
		"rows": out,
		"fields": [{"fieldname": f, "label": _(label), "type": t.split(":")[0], "options": t.split(":")[1] if ":" in t else None} for f, label, t in _fields(k)],
		"groups": [r["name"] for r in out if r["is_group"]] if tree else [],
		"uses_word": _(use_word),
		"can_off": has_off,
		"can_add": _may(k, "create"),
		"can_edit": _may(k, "write"),
		"can_delete": _may(k, "delete"),
		"desk_url": f"/app/{frappe.scrub(k['doctype']).replace('_', '-')}",
	}


def _till_tabs() -> set:
	if "rx_setup" not in frappe.get_installed_apps():
		return set()
	from rx_setup.ui_api.masters import till_tab_groups

	return {g.casefold() for g in till_tab_groups()}


def _setup_guard(kind: str, name: str, what: str) -> None:
	setup, _credit = _managed(kind)
	if name.casefold() in setup:
		frappe.throw(_("{0} is one of Rx Setup's item groups: {1} it in Settings → Stock and items → Item Groups.").format(name, what))


@frappe.whitelist(methods=["POST"])
def save(kind: str, values, name: str | None = None) -> dict:
	"""Add one (name None) or change one: values {name, parent, is_group, <the list's fields>}."""
	k = _kind(kind)
	v = frappe._dict(frappe.parse_json(values) if isinstance(values, str) else values)
	new_name = (v.get("name") or "").strip()
	if not new_name:
		frappe.throw(_("Give it a name."))
	dt, tree = k["doctype"], bool(k["parent"])
	fields = {f[0] for f in _fields(k)}
	if not name:
		_need(k, "create")
		if frappe.db.exists(dt, new_name):
			frappe.throw(_("{0} already exists.").format(new_name))
		doc = frappe.new_doc(dt)
		title = frappe.get_meta(dt).autoname.replace("field:", "")
		doc.set(title, new_name)
		if tree:
			doc.set(k["parent"], v.get("parent") or frappe.db.get_value(dt, {k["parent"]: ("in", ("", None))}, "name"))
			doc.is_group = cint(v.get("is_group"))
	else:
		_need(k, "write")
		doc = frappe.get_doc(dt, name)
		if tree and not doc.get(k["parent"]):
			frappe.throw(_("{0} is the top of the list: it stays as it is.").format(name))
		if new_name != name:
			_setup_guard(kind, name, _("rename"))
			if frappe.db.exists(dt, new_name) and new_name.casefold() != name.casefold():
				frappe.throw(_("{0} already exists.").format(new_name))
			frappe.rename_doc(dt, name, new_name)
			doc = frappe.get_doc(dt, new_name)
		if tree and v.get("parent") and v.get("parent") != doc.get(k["parent"]):
			if v.get("parent") == doc.name:
				frappe.throw(_("A group can't go under itself."))
			doc.set(k["parent"], v.get("parent"))
		# a group of groups, or an ordinary one again (only with nothing under it): what's placed
		# directly in it stays there either way
		if tree and "is_group" in v and cint(v.get("is_group")) != cint(doc.is_group):
			if not cint(v.get("is_group")) and frappe.db.count(dt, {k["parent"]: doc.name}):
				frappe.throw(_("{0} has groups under it: move them out first to make it an ordinary group.").format(doc.name))
			doc.is_group = cint(v.get("is_group"))
	credit = _managed(kind)[1]
	for f in fields:
		if f in v:
			if f == "payment_terms" and doc.name.casefold() in credit and (v.get(f) or None) != (doc.get(f) or None):
				frappe.throw(_("{0}'s terms come from the Credit screen (Rx Setup's credit customer groups).").format(doc.name))
			doc.set(f, v.get(f) or None)
	doc.save() if not doc.is_new() else doc.insert()
	return {"name": doc.name}


@frappe.whitelist(methods=["POST"])
def toggle(kind: str, name: str, disabled: int) -> dict:
	k = _kind(kind)
	_need(k, "write")
	if not frappe.get_meta(k["doctype"]).has_field(DISABLED):
		frappe.throw(_("{0} can't be switched off.").format(_(k["label"])))
	if cint(disabled):
		_setup_guard(kind, name, _("take it out of the list to switch"))
		if k["parent"] and not frappe.db.get_value(k["doctype"], name, k["parent"]):
			frappe.throw(_("{0} is the top of the list: it stays on.").format(name))
	doc = frappe.get_doc(k["doctype"], name)
	doc.set(DISABLED, cint(disabled))
	doc.save()
	return {"name": name, "disabled": cint(disabled)}


@frappe.whitelist(methods=["POST"])
def remove(kind: str, name: str) -> dict:
	k = _kind(kind)
	_need(k, "delete")
	_setup_guard(kind, name, _("take it out of the list to delete"))
	if _uses(k, [name])[name]:
		frappe.throw(_("{0} is in use: switch it off instead.").format(name))
	if k["parent"] and frappe.db.count(k["doctype"], {k["parent"]: name}):
		frappe.throw(_("{0} has groups under it: move or delete them first.").format(name))
	frappe.delete_doc(k["doctype"], name)
	return {"name": name, "deleted": True}


@frappe.whitelist()
def search_link(kind: str, fieldname: str, txt: str = "") -> list[dict]:
	"""Choices for one of the list's own link fields (a price list, payment terms, a country)."""
	k = _kind(kind)
	f = next((f for f in _fields(k) if f[0] == fieldname and f[2].startswith("link:")), None)
	if not f:
		frappe.throw(_("No such field: {0}").format(fieldname))
	dt = f[2].split(":", 1)[1]
	filters = {"enabled": 1} if frappe.get_meta(dt).has_field("enabled") else {}
	if dt == "Price List":
		filters["selling"] = 1 if kind == "customer-groups" else filters.get("selling")
		filters = {k2: v for k2, v in filters.items() if v is not None}
	rows = frappe.get_list(dt, filters=filters, or_filters=[["name", "like", f"%{txt}%"]] if txt else None, pluck="name", order_by="name", limit_page_length=20)
	return [{"value": r, "label": r} for r in rows]
