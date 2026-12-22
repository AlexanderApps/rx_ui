"""Generics and ATC codes (/rx/generics), on rx_setup's Rx Generic and its WHO ATC list.

Generics    each generic (active ingredient + strength, dosage form, ATC code with its WHO
            substance), how many items use it; search; with or without a code, off; add or
            change one (rx_setup tidies the name and strength and warns about a code WHO
            doesn't have or a form WHO gives no route for); its items
Codes to fill  generics without an ATC code, a page at a time, each with rx_setup's suggestion
            (atc_match.suggest: exact, synonym, salt, combination; a substance with a code per
            use asks to pick); tick and Set codes (atc_match.apply: the generic, and its items
            that have none)
ATC lookup  the WHO list by code or substance (rx_setup.atc.search), by anatomical group; a code:
            its substance, routes, other uses, and the generics and items that carry it
"""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import cint

GENERIC = "Rx Generic"
ATC = "Rx ATC Code"
FIELDS = ("active_ingredient", "strength", "dosage_form", "interchangeable_forms", "atc_code", "description", "disabled")
PAGE = 50
FILL_PAGE = 20
GROUPS = [
	("A", "Alimentary tract and metabolism"), ("B", "Blood and blood forming organs"), ("C", "Cardiovascular system"),
	("D", "Dermatologicals"), ("G", "Genito-urinary system and sex hormones"), ("H", "Systemic hormonal preparations"),
	("J", "Anti-infectives for systemic use"), ("L", "Antineoplastic and immunomodulating agents"), ("M", "Musculo-skeletal system"),
	("N", "Nervous system"), ("P", "Antiparasitic products"), ("R", "Respiratory system"), ("S", "Sensory organs"), ("V", "Various"),
]


def _on() -> bool:
	return "rx_setup" in frappe.get_installed_apps() and bool(frappe.db.exists("DocType", GENERIC))


def can_use(user: str | None = None) -> bool:
	return _on() and bool(frappe.has_permission(GENERIC, "read", user=user))


def can_edit(user: str | None = None) -> bool:
	return _on() and bool(frappe.has_permission(GENERIC, "write", user=user))


def _need(edit: bool = False) -> None:
	if not can_use():
		frappe.throw(_("You can't see generics."), frappe.PermissionError)
	if edit and not can_edit():
		frappe.throw(_("You can't change generics."), frappe.PermissionError)


def _substances(codes) -> dict[str, str]:
	codes = [c for c in set(codes) if c]
	return dict(frappe.get_all(ATC, {"name": ("in", codes)}, ["name", "substance"], as_list=True)) if codes else {}


def _forms() -> list[str]:
	from rx_setup.ui_api import dosage_forms

	return list(dosage_forms.FORMS)


@frappe.whitelist()
def overview(txt: str | None = None, show: str | None = None, start: int = 0) -> dict:
	_need()
	filters = {"disabled": 0}
	if show == "uncoded":
		filters["atc_code"] = ("is", "not set")
	elif show == "off":
		filters = {"disabled": 1}
	or_filters = None
	if txt and txt.strip():
		t = f"%{txt.strip()}%"
		or_filters = [["name", "like", t], ["active_ingredient", "like", t], ["atc_code", "like", t]]
	rows = frappe.get_all(GENERIC, filters=filters, or_filters=or_filters, fields=["name", *FIELDS], order_by="name asc", start=cint(start), limit=PAGE + 1)
	more = len(rows) > PAGE
	rows = rows[:PAGE]
	names = [r.name for r in rows]
	counts = dict(frappe.db.sql("select rx_generic_name, count(*) from `tabItem` where rx_generic_name in %s and disabled = 0 group by rx_generic_name", (tuple(names),))) if names and frappe.get_meta("Item").has_field("rx_generic_name") else {}
	subs = _substances(r.atc_code for r in rows)
	for r in rows:
		r.disabled, r.interchangeable_forms = cint(r.disabled), cint(r.interchangeable_forms)
		r.item_count = cint(counts.get(r.name))
		r.substance = subs.get(r.atc_code)
	return {
		"rows": rows,
		"more": more,
		"counts": {
			"all": frappe.db.count(GENERIC, {"disabled": 0}),
			"uncoded": frappe.db.count(GENERIC, {"disabled": 0, "atc_code": ("is", "not set")}),
			"off": frappe.db.count(GENERIC, {"disabled": 1}),
		},
		"forms": _forms(),
		"can_edit": can_edit(),
		"atc_loaded": bool(frappe.db.count(ATC)),
	}


@frappe.whitelist()
def items_of(generic: str) -> list[dict]:
	_need()
	return frappe.get_all("Item", {"rx_generic_name": generic, "disabled": 0}, ["name as item_code", "item_name", "rx_dosage_form as dosage_form", "rx_atc_code as atc_code"], order_by="item_name", limit=100)


@frappe.whitelist(methods=["POST"])
def save(values, name: str | None = None) -> dict:
	"""Add or change a generic; rx_setup tidies it and may warn (returned as warnings)."""
	_need(edit=True)
	v = json.loads(values) if isinstance(values, str) else (values or {})
	if name:
		doc = frappe.get_doc(GENERIC, name)
	else:
		doc = frappe.new_doc(GENERIC)
		doc.generic_name = " ".join((v.get("generic_name") or "").split()) or None
	for f in FIELDS:
		if f not in v:
			continue
		if f in ("interchangeable_forms", "disabled"):
			doc.set(f, cint(v[f]))
		elif f == "dosage_form":
			doc.dosage_form = v[f] if v[f] in _forms() else ""
		else:
			doc.set(f, (v[f] or "").strip() or None)
	if doc.is_new() and not doc.generic_name and not doc.active_ingredient:
		frappe.throw(_("Give the active ingredient (and strength), or the generic's name."))
	if doc.is_new():
		import re

		wanted = doc.generic_name or " ".join(f"{doc.active_ingredient or ''} {re.sub(r'(\d)\s+(mcg|mg|ml|g|iu|%)\b', r'\1\2', doc.strength or '', flags=re.I)}".split())
		if frappe.db.sql(f"select 1 from `tab{GENERIC}` where lower(name) = lower(%s)", wanted):
			frappe.throw(_("{0} is already a generic.").format(wanted))
	before = len(frappe.local.message_log or [])
	doc.save()
	warnings = [json.loads(m).get("message") if isinstance(m, str) else (m or {}).get("message") for m in (frappe.local.message_log or [])[before:]]
	frappe.clear_messages()
	return {"name": doc.name, "warnings": [frappe.utils.strip_html(w) for w in warnings if w]}


def _options(codes: list[str]) -> list[dict]:
	rows = frappe.get_all(ATC, {"name": ("in", codes)}, ["name", "substance", "anatomical_group", "routes"]) if codes else []
	by = {r.name: r for r in rows}
	return [
		{"value": c, "label": f"{c} · {by[c].substance}", "description": " · ".join(x for x in ((by[c].anatomical_group or "").split(" – ", 1)[-1], f"routes {by[c].routes}" if by[c].routes else None) if x)}
		for c in codes
		if c in by
	]


@frappe.whitelist()
def suggest(active_ingredient: str | None = None, dosage_form: str | None = None, strength: str | None = None, generic_name: str | None = None) -> dict:
	"""rx_setup's ATC suggestion for what's typed in the form."""
	_need()
	from rx_setup.ui_api.atc_match import suggest as who

	s = who(active_ingredient, dosage_form or None, generic_name, strength)
	return {**s, "note": frappe.utils.strip_html(s.get("note") or ""), "options": _options(s["codes"])}


@frappe.whitelist()
def to_fill(start: int = 0) -> dict:
	"""Generics without a code, a page at a time, each with rx_setup's suggestion."""
	_need(edit=True)
	from rx_setup.ui_api.atc_match import suggest as who

	rows = frappe.get_all(GENERIC, {"disabled": 0, "atc_code": ("is", "not set")}, ["name", "active_ingredient", "strength", "dosage_form"], order_by="name", start=cint(start), limit=FILL_PAGE + 1)
	out = []
	for g in rows[:FILL_PAGE]:
		s = who(g.active_ingredient, g.dosage_form or None, g.name, g.strength)
		out.append({"generic": g.name, "ingredient": g.active_ingredient, "dosage_form": g.dosage_form, "how": s["how"], "note": frappe.utils.strip_html(s.get("note") or ""), "choose": s["choose"], "options": _options(s["codes"])})
	return {"rows": out, "more": len(rows) > FILL_PAGE, "total": frappe.db.count(GENERIC, {"disabled": 0, "atc_code": ("is", "not set")})}


@frappe.whitelist(methods=["POST"])
def set_codes(choices) -> dict:
	"""{generic: code}: through rx_setup (the generic, and its items without a code)."""
	_need(edit=True)
	from rx_setup.ui_api.atc_match import apply

	return apply(choices)


@frappe.whitelist()
def lookup(txt: str | None = None, group: str | None = None) -> dict:
	"""WHO codes by code or substance; a main group's subgroups; a subgroup's codes."""
	_need()
	if group and len(group.strip()) == 1:  # a main group: its subgroups (C01, C02, …), with a few substances each
		g = group.strip().upper()
		subs = frappe.db.sql(
			f"""select substr(name, 1, 3) sub, count(*) n, group_concat(substance order by uses desc, substance separator '|') names
			from `tab{ATC}` where name like %s group by sub order by sub""",
			(f"{g}%",),
			as_dict=True,
		)
		return {
			"rows": [],
			"subgroups": [{"code": r.sub, "count": r.n, "sample": ", ".join(dict.fromkeys((r.names or "").split("|")[:4]))} for r in subs],
			"groups": [{"value": c, "label": f"{c} · {n}"} for c, n in GROUPS],
		}
	if group:
		rows = frappe.db.sql(
			f"select name, substance, anatomical_group, routes, uses from `tab{ATC}` where name like %s order by name limit 300",
			(f"{group.strip().upper()}%",),
			as_dict=True,
		)
	elif txt and txt.strip():
		from rx_setup.ui_api.atc import search

		return {"rows": search(txt.strip(), 50), "groups": [{"value": c, "label": f"{c} · {n}"} for c, n in GROUPS]}
	else:
		rows = []
	from rx_setup.ui_api.atc import describe_row

	return {"rows": [describe_row(r) for r in rows], "groups": [{"value": c, "label": f"{c} · {n}"} for c, n in GROUPS]}


@frappe.whitelist()
def code(code: str) -> dict:
	"""One WHO code: what it is, and the generics and items here that carry it."""
	_need()
	from rx_setup.ui_api.atc import describe

	d = describe(code) or {}
	c = (code or "").strip().upper()
	like = c if len(c) == 7 else f"{c}%"
	op = "=" if len(c) == 7 else "like"
	gens = frappe.db.sql(f"select name from `tab{GENERIC}` where atc_code {op} %s and disabled = 0 order by name limit 50", like, pluck=True)
	items = (
		frappe.db.sql(f"select name item_code, item_name from `tabItem` where rx_atc_code {op} %s and disabled = 0 order by item_name limit 50", like, as_dict=True)
		if frappe.get_meta("Item").has_field("rx_atc_code")
		else []
	)
	return {"code": d, "generics": gens, "items": items}
