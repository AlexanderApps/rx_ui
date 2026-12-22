"""Pricing (/rx/pricing), on rx_setup's pricing (rx_setup.pricing): prices from cost, by rule.

Prices      items with their cost, current price, the rule's price and margin; set the ones
            that should go up (rx_setup.pricing.preview / apply, called from the page)
Markups     the default markup, Markup by Item Group (every row: for every price list or one
            price list, the one for a list winning) and how a price is updated; saved through
            Rx Setup Settings, so its checks apply
Rules       Rx Setup's Price Rules (which list is priced, from what, where stock comes in, its
            markup and rounding): listed, added, changed, turned off, removed here; saved
            through Rx Setup Settings, so its checks apply (rx_setup.levels: business)
Price lists ERPNext's price lists: selling or buying, currency, how many prices; add one,
            turn one off

The setup options (prices from cost on or off, the defaults) are Settings' Pricing sections.
"""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import cint, flt

SETTINGS = "Rx Setup Settings"
RULE_FIELDS = (
	"price_list", "based_on", "base_price_list", "inbound_to", "warehouse_kind", "warehouse", "branch",
	"on_purchase", "on_transfer", "on_material_receipt", "on_landed_cost", "markup", "exclude_vat",
	"customer_group", "round_to", "update", "disabled",
)
CHECKS = ("on_purchase", "on_transfer", "on_material_receipt", "on_landed_cost", "exclude_vat", "disabled")


def _on() -> bool:
	return "rx_setup" in frappe.get_installed_apps()


def can_use(user: str | None = None) -> bool:
	if not _on():
		return False
	from rx_setup.ui_api.pricing import PAGE_ROLES

	user = user or frappe.session.user
	return user == "Administrator" or bool(set(PAGE_ROLES) & set(frappe.get_roles(user)))


def can_rules(user: str | None = None) -> bool:
	from rx_setup.ui_api.levels import levels

	return _on() and "business" in levels(user)


def _need() -> None:
	if not can_use():
		frappe.throw(_("Pricing is for price managers."), frappe.PermissionError)


@frappe.whitelist()
def overview() -> dict:
	"""What the page opens with: the rules, the price lists, who may change what."""
	_need()
	s = frappe.get_cached_doc(SETTINGS)
	kinds = [r.type_name for r in s.get("warehouse_types") or [] if r.type_name]
	return {
		"enabled": bool(s.get("pricing_enabled")),
		"rules": _rules(s),
		"price_lists": price_lists(),
		"can_rules": can_rules(),
		"can_lists": bool(frappe.has_permission("Price List", "create")),
		"warehouse_kinds": kinds,
		"currency": frappe.db.get_default("currency"),
	}


def _rules(s) -> list[dict]:
	out = []
	for r in s.get("pricing_rules") or []:
		row = {f: r.get(f) for f in RULE_FIELDS}
		for c in CHECKS:
			row[c] = cint(row[c])
		row["idx"] = r.idx
		row["gross_profit"] = flt(r.get("gross_profit")) or None
		out.append(row)
	return out


@frappe.whitelist(methods=["POST"])
def save_rule(values, idx: int | None = None) -> dict:
	"""Add a Price Rule, or change the one at idx; Rx Setup Settings checks it on save."""
	_need()
	if not can_rules():
		frappe.throw(_("Only the owner can change price rules."), frappe.PermissionError)
	v = json.loads(values) if isinstance(values, str) else (values or {})
	s = frappe.get_single(SETTINGS)
	rows = s.get("pricing_rules") or []
	if idx:
		row = next((r for r in rows if r.idx == cint(idx)), None)
		if not row:
			frappe.throw(_("That rule was removed meanwhile: open Pricing again."))
	else:
		row = s.append("pricing_rules", {})
	for f in RULE_FIELDS:
		if f in v:
			val = v[f]
			row.set(f, cint(val) if f in CHECKS else (flt(val) if f in ("markup", "round_to") and val not in (None, "") else (val or None)))
	s.flags.ignore_mandatory = True
	s.save()
	frappe.clear_document_cache(SETTINGS, SETTINGS)
	return overview()


@frappe.whitelist(methods=["POST"])
def remove_rule(idx: int) -> dict:
	_need()
	if not can_rules():
		frappe.throw(_("Only the owner can change price rules."), frappe.PermissionError)
	s = frappe.get_single(SETTINGS)
	s.set("pricing_rules", [r for r in s.get("pricing_rules") or [] if r.idx != cint(idx)])
	s.flags.ignore_mandatory = True
	s.save()
	frappe.clear_document_cache(SETTINGS, SETTINGS)
	return overview()


# ---- markups --------------------------------------------------------------------------------

MODES = {"Max": "max", "Min": "min", "Average": "avg", "New": "new"}  # rx_setup.pricing.MODES


@frappe.whitelist()
def markups() -> dict:
	"""The default markup, every Markup by Item Group row, how prices are updated."""
	_need()
	s = frappe.get_cached_doc(SETTINGS)
	groups = frappe.get_all("Item Group", {"name": ["!=", "All Item Groups"]}, ["name"], order_by="lft", pluck="name")
	return {
		"markup": flt(s.get("pricing_markup")) or None,
		"update": MODES.get(s.get("pricing_update") or "Max", "max"),
		"round_to": flt(s.get("pricing_round_to")) or 0.1,
		"rows": [
			{"item_group": r.item_group, "price_list": r.get("price_list") or "", "markup": flt(r.markup)}
			for r in s.get("pricing_groups") or []
			if r.item_group
		],
		"item_groups": groups,
		"price_lists": frappe.get_all("Price List", {"selling": 1, "enabled": 1}, pluck="name", order_by="name"),
	}


@frappe.whitelist(methods=["POST"])
def save_markups(markup, rows, update: str | None = None) -> dict:
	"""Replace the default markup and every Markup by Item Group row; Rx Setup checks them
	(1 to 10, a group listed once per price list) and works out the gross profit."""
	_need()
	rows = json.loads(rows) if isinstance(rows, str) else (rows or [])
	s = frappe.get_single(SETTINGS)
	s.pricing_markup = flt(markup) or None
	if update:
		label = {v: k for k, v in MODES.items()}.get(update)
		if not label:
			frappe.throw(_("Update must be one of {0}.").format(", ".join(MODES.values())))
		s.pricing_update = label
	s.set(
		"pricing_groups",
		[
			{"item_group": r["item_group"], "price_list": r.get("price_list") or None, "markup": flt(r.get("markup"))}
			for r in rows
			if r.get("item_group")
		],
	)
	s.flags.ignore_mandatory = True
	s.save(ignore_permissions=True)  # as rx_setup.pricing.save_rules: the page roles decide
	frappe.clear_document_cache(SETTINGS, SETTINGS)
	return markups()


# ---- price lists ---------------------------------------------------------------------------------
def price_lists() -> list[dict]:
	rows = frappe.get_all("Price List", fields=["name", "selling", "buying", "currency", "enabled"], order_by="enabled desc, name asc")
	counts = dict(frappe.db.sql("select price_list, count(*) from `tabItem Price` group by price_list"))
	for r in rows:
		r.prices = cint(counts.get(r.name))
		r.selling, r.buying, r.enabled = cint(r.selling), cint(r.buying), cint(r.enabled)
	return rows


@frappe.whitelist(methods=["POST"])
def new_price_list(name: str, selling: int = 1, buying: int = 0, currency: str | None = None) -> dict:
	_need()
	if not frappe.has_permission("Price List", "create"):
		frappe.throw(_("You can't add price lists."), frappe.PermissionError)
	name = (name or "").strip()
	if not name:
		frappe.throw(_("Give the price list a name."))
	if frappe.db.exists("Price List", name):
		frappe.throw(_("There's already a price list called {0}.").format(name))
	if not (cint(selling) or cint(buying)):
		frappe.throw(_("A price list is for selling, buying or both."))
	frappe.get_doc(
		{"doctype": "Price List", "price_list_name": name, "selling": cint(selling), "buying": cint(buying), "currency": currency or frappe.db.get_default("currency"), "enabled": 1}
	).insert()
	return {"price_lists": price_lists()}


@frappe.whitelist(methods=["POST"])
def set_price_list_enabled(name: str, enabled: int) -> dict:
	_need()
	doc = frappe.get_doc("Price List", name)
	doc.check_permission("write")
	doc.enabled = cint(enabled)
	doc.save()
	return {"price_lists": price_lists()}
