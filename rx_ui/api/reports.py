"""Reports in RxPharm Plus: the desk's reports (the domain apps' and ERPNext's), run here with
filters, figures, a chart and a table (/rx/reports, /rx/report/<key>), in their own workspace.

Each app says how its reports are shown (rx_<app>.ui_api.reports.definitions(); ERPNext's are
rx_ui.api.report_defs). A definition is a dict:

  report       the desk Report's name (it is run through Frappe's report runner, so the
               report's roles and its own limits apply)
  key          the address: /rx/report/<key>
  label, description, section  (Sales, Stock, Buying, Money, Care, Compliance, Delivery)
  period       {from, to, default}: the two date filters drawn as one period picker; default
               today | this_week | this_month | last_month | last_30 | this_quarter | this_year
  filters      [{fieldname, label, type: link|select|check|data|date, options (a doctype for a
               link, a list for a select), default, multi, tabs (a select drawn as tabs),
               scope: branch|warehouse — held to the person's own: a value outside them is
               refused, none means all of theirs; link_filters: {field: value} for a link's
               choices}]
  fixed        {fieldname: value} always sent ("@company": the person's company)
  columns      the columns shown, in order (all of them when left out; Export has them all)
  chart        "report" (the report's own) or {type: bar|line|donut, x, y (a column or a list),
               label, top (the largest N of x), horizontal}; summed by x
  cards        "report" (its summary) or [{label, column, agg: sum|count|avg, where: a column
               that must be non-zero}]
  totals       True (every number column but rates and percentages) or [columns]
  links        {column: doctype} or {column: [doctype, column holding the name]}: the cell
               opens it here (items, customers, suppliers, batches, documents) or in the desk;
               "@<column>" as the doctype reads it off the row (a statement's voucher type);
               "@link": the column's own Link doctype (a report whose first column changes)
  mobile       the columns a phone shows ("@first": the report's first column)
  money        number columns shown as money ("@numbers": all of them)
  hide         columns never shown (the report's hidden ones never are)
  unrestricted_only  only for those not held to branches (the report can't be limited)
  actions      [{label, icon, to: "/pay-in/{customer}", action: the screen it needs}]: buttons
               shown once the filters they name are set

A filter may be required: until it's set the report isn't run and the screen asks for it.
A filter (and the period) may show only for some choices of another: when: {fieldname:
[values]}; otherwise it isn't drawn or sent. Types also include int. A chart's top N may be
the smallest: order: asc; a tree's chart may draw its deepest rows: rows: detail.
A select's options may be [value] or [{value, label}]. scope may also be cost_center (the
person's branches' cost centres). A chart may sum columns instead of grouping rows:
{type, columns: [...], label}. A card may be {label, agg: ratio, num, den} (a percentage).
Rows with an indent (a tree) are shown indented, and totals count only its top rows (they
hold the rest), so nothing is counted twice.

Results are kept two minutes per person and filters (Refresh runs it again); the first
MAX_ROWS rows come to the screen, Export has them all.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import time
from datetime import date, datetime, timedelta
from decimal import Decimal
from urllib.parse import quote, urlencode

import frappe
from frappe import _
from frappe.utils import add_days, add_months, cint, flt, get_first_day, get_quarter_start, get_year_start, getdate, nowdate

from rx_ui import scope

APPS = ("rx_setup", "rx_stock", "rx_care", "rx_delivery", "rx_pharmily")
SECTIONS = ("Sales", "Stock", "Buying", "Money", "Care", "Compliance", "Delivery")
PERIODS = ("today", "this_week", "this_month", "last_month", "last_30", "this_quarter", "this_year")
MAX_ROWS = 2000
KEEP = 120  # seconds a result is kept
NUMBER = {"Currency", "Float", "Int", "Percent"}
# rx_ui's own report screens, listed on the hub beside the desk's reports
SCREENS = ("dashboard", "transfer-register", "payments-by-method", "returns", "stock-health", "batches")


# ---- the definitions --------------------------------------------------------------------------
def registry() -> dict[str, dict]:
	"""key -> definition, from rx_ui (ERPNext's) and each installed domain app."""
	from rx_ui.api import report_defs

	out: dict[str, dict] = {}
	sources = [("rx_ui", report_defs.definitions)]
	installed = set(frappe.get_installed_apps())
	for app in APPS:
		if app not in installed:
			continue
		try:
			sources.append((app, frappe.get_module(f"{app}.ui_api.reports").definitions))
		except ImportError:  # an app whose ui_api is one module: its report_definitions
			fn = getattr(frappe.get_module(f"{app}.ui_api"), "report_definitions", None) if _has_module(f"{app}.ui_api") else None
			if fn:
				sources.append((app, fn))
	for app, fn in sources:
		try:
			defs = fn()
		except Exception:  # noqa: BLE001 -- one app's broken list mustn't hide the others
			frappe.log_error(title=f"RxPharm Plus: {app} report definitions")
			continue
		for d in defs:
			if d.get("key") and d.get("report") and d["key"] not in out:
				out[d["key"]] = {**d, "app": app}
	return out


def _has_module(name: str) -> bool:
	try:
		frappe.get_module(name)
		return True
	except ImportError:
		return False


def _permitted(d: dict, user: str | None = None) -> bool:
	if not frappe.db.exists("Report", d["report"]):
		return False
	if d.get("unrestricted_only") and scope.my_branches() is not None:
		return False
	try:
		rep = frappe.get_cached_doc("Report", d["report"])
		return bool(rep.is_permitted()) and not cint(rep.disabled)
	except Exception:  # noqa: BLE001
		return False


def _def(key: str) -> dict:
	d = registry().get(key)
	if not d or not _permitted(d):
		frappe.throw(_("No such report: {0}").format(key), frappe.PermissionError)
	return d


def allowed(user: str | None = None) -> list[dict]:
	return [d for d in registry().values() if _permitted(d, user)]


def can_use(user: str | None = None) -> bool:
	return bool(allowed(user))


def actions(user: str | None = None) -> list[dict]:
	"""Each report as a screen of the Reports workspace (sidebar, Find)."""
	return [
		{"key": f"report/{d['key']}", "icon": "chart-column", "section": "Reports", "label": d["label"], "description": d.get("description") or ""}
		for d in sorted(allowed(user), key=lambda d: (SECTIONS.index(d["section"]) if d.get("section") in SECTIONS else 99, d["label"]))
	]


# ---- what the screens read ------------------------------------------------------------------------
@frappe.whitelist()
def catalog() -> dict:
	"""The hub: the reports by section, and rx_ui's own report screens this person may use."""
	from rx_ui.api.boot import actions as screens

	mine = {a["key"]: a for a in screens()}
	groups: dict[str, list] = {}
	for d in allowed():
		groups.setdefault(d.get("section") or "Other", []).append({"key": d["key"], "label": d["label"], "description": d.get("description") or ""})
	order = [s for s in SECTIONS if s in groups] + [s for s in groups if s not in SECTIONS]
	return {
		"sections": [{"label": _(s), "reports": sorted(groups[s], key=lambda r: r["label"])} for s in order],
		"screens": [{"key": k, "label": mine[k]["label"], "description": mine[k].get("description") or "", "icon": mine[k].get("icon")} for k in SCREENS if k in mine],
	}


@frappe.whitelist()
def get(key: str) -> dict:
	"""How the screen draws the report: its filters with their defaults, the period."""
	d = _def(key)
	return {
		"key": d["key"],
		"report": d["report"],
		"label": d["label"],
		"description": d.get("description") or "",
		"section": d.get("section"),
		"period": d.get("period"),
		"filters": [{**f, "default": _default(f)} for f in d.get("filters") or []],
		"can_export": _can_export(d),
		"print": True,
		"actions": [a for a in d.get("actions") or [] if not a.get("action") or a["action"] in _screens()],
		"desk_url": f"/app/query-report/{quote(d['report'])}",
	}


def _screens() -> set[str]:
	from rx_ui.api.boot import actions as screens

	return {a["key"] for a in screens()}


def _default(f: dict):
	if f.get("default") == "@today":
		return nowdate()
	if f.get("default") is not None:
		return f["default"]
	return [] if f.get("multi") else None


@frappe.whitelist()
def search(key: str, fieldname: str, txt: str = "") -> list[dict]:
	"""Choices for a link filter: the person's own branches / warehouses for a scoped one."""
	d = _def(key)
	f = next((x for x in d.get("filters") or [] if x["fieldname"] == fieldname and x.get("type") == "link"), None)
	if not f:
		frappe.throw(_("No such filter: {0}").format(fieldname))
	t = (txt or "").strip().lower()
	if f.get("scope"):
		return [c for c in _scope_choices(f["scope"]) if not t or t in c["value"].lower() or t in (c["label"] or "").lower()][:50]
	dt = f["options"]
	meta = frappe.get_meta(dt)
	title = meta.title_field if meta.title_field and meta.has_field(meta.title_field) else None
	fields = ["name"] + ([title] if title else [])
	or_f = [["name", "like", f"%{t}%"]] + ([[title, "like", f"%{t}%"]] if title else []) if t else None
	flt_ = {"disabled": 0} if meta.has_field("disabled") else {}
	flt_.update(f.get("link_filters") or {})  # e.g. controlled drugs only
	rows = frappe.get_list(dt, filters=flt_, or_filters=or_f, fields=fields, order_by=f"{title or 'name'} asc", limit_page_length=20)
	return [{"value": r.name, "label": (r.get(title) if title else None) or r.name, "description": r.name if title and r.get(title) != r.name else ""} for r in rows]


def _scope_choices(kind: str) -> list[dict]:
	if kind == "warehouse":
		from rx_ui.api.supplier_returns import _places

		labels = _places()[0]
		return [{"value": w, "label": l} for w, l in labels.items()]
	mine = scope.my_branches()
	if kind == "cost_center":
		if mine is None:
			return [{"value": c.name, "label": c.cost_center_name or c.name} for c in frappe.get_all("Cost Center", {"is_group": 0, "disabled": 0, "company": scope.default_company()}, ["name", "cost_center_name"], order_by="name")]
		out = []
		for b in mine:
			cc = scope.branch_cost_center(b)
			if cc:
				out.append({"value": cc, "label": b})
		return out
	names = mine if mine is not None else frappe.get_all("Rx Branch", pluck="name", order_by="name") if frappe.db.exists("DocType", "Rx Branch") else []
	return [{"value": b, "label": b} for b in names]


# ---- running ------------------------------------------------------------------------------------------
def _period(kind: str | None) -> tuple[str, str]:
	today = getdate(nowdate())
	k = kind if kind in PERIODS else "this_month"
	if k == "today":
		a = today
	elif k == "this_week":
		a = add_days(today, -today.weekday())
	elif k == "last_month":
		a = get_first_day(add_months(today, -1))
		return str(a), str(add_days(get_first_day(today), -1))
	elif k == "last_30":
		a = add_days(today, -29)
	elif k == "this_quarter":
		a = get_quarter_start(today)
	elif k == "this_year":
		a = get_year_start(today)
	else:
		a = get_first_day(today)
	return str(a), str(today)


def resolve(d: dict, given: dict | str | None) -> dict:
	"""The filters the report runs with: the declared ones (defaults for what's missing), the
	fixed ones, the period, each scoped one held to the person's own."""
	given = json.loads(given) if isinstance(given, str) else (given or {})
	out: dict = {}
	sel = {f["fieldname"]: given.get(f["fieldname"], _default(f)) for f in d.get("filters") or []}
	on = lambda x: all(sel.get(k) in vs for k, vs in (x.get("when") or {}).items())  # noqa: E731
	p = d.get("period")
	if p and on(p):
		a, b = _period(p.get("default"))
		out[p["from"]] = given.get(p["from"]) or a
		out[p["to"]] = given.get(p["to"]) or b
		if getdate(out[p["from"]]) > getdate(out[p["to"]]):
			frappe.throw(_("The period's start is after its end."))
	for f in d.get("filters") or []:
		if not on(f):
			continue
		v = given.get(f["fieldname"], _default(f))
		if f.get("multi"):
			v = [x for x in (v if isinstance(v, list) else [v] if v else []) if x]
		elif f.get("type") == "check":
			v = 1 if cint(v) else 0
		elif f.get("type") == "int":
			v = cint(v) if v not in (None, "") else None
		elif f.get("type") == "select" and v not in _values(f) and v not in (None, ""):
			frappe.throw(_("{0}: no such choice {1}").format(f["label"], v))
		if f.get("scope"):
			v = _held(f, v)
		if v not in (None, "", []):
			out[f["fieldname"]] = v
	for k, v in (d.get("fixed") or {}).items():
		out[k] = scope.default_company() if v == "@company" else v
	return out


def _values(f: dict) -> list:
	return [o["value"] if isinstance(o, dict) else o for o in f.get("options") or []]


def missing(d: dict, f: dict) -> list[str]:
	"""The required filters not set yet."""
	return [x["label"] for x in d.get("filters") or [] if x.get("required") and f.get(x["fieldname"]) in (None, "", [])]


def _held(f: dict, v):
	"""A scoped filter's value within the person's branches / warehouses (all of theirs when
	empty, for a warehouse; a branch report limits itself when no branch is chosen)."""
	choices = [c["value"] for c in _scope_choices(f["scope"])]
	restricted = f["scope"] == "warehouse" or scope.my_branches() is not None
	wanted = v if isinstance(v, list) else [v] if v else []
	if restricted and any(x not in choices for x in wanted):
		frappe.throw(_("{0}: not one of yours.").format(f["label"]), frappe.PermissionError)
	if f["scope"] == "warehouse" and not wanted:
		return choices if f.get("multi") else None  # one warehouse: the report limits itself, or asks
	if f["scope"] == "cost_center" and not wanted and scope.my_branches() is not None:
		return choices if f.get("multi") else (choices[0] if choices else None)
	return v


def _plain(v):
	if isinstance(v, Decimal):
		return float(v)
	if isinstance(v, (date, datetime)):
		return str(v)
	if isinstance(v, timedelta):
		return str(v).split(".")[0]
	return v


def _columns(raw: list) -> list[dict]:
	out = []
	for c in raw:
		if isinstance(c, str):  # "Label:Type/Options:Width"
			parts = c.split(":")
			label = parts[0]
			ft, _s, opts = (parts[1] if len(parts) > 1 else "Data").partition("/")
			c = {"label": label, "fieldtype": ft or "Data", "options": opts}
		fn = c.get("fieldname") or frappe.scrub(c.get("label") or "")
		out.append({"fieldname": fn, "label": _(c.get("label") or fn), "type": c.get("fieldtype") or "Data", "options": c.get("options"), "hidden": bool(c.get("hidden"))})
	return out


def _rows(cols: list[dict], raw: list) -> list[dict]:
	names = [c["fieldname"] for c in cols]
	out = []
	for r in raw:
		if isinstance(r, dict):
			out.append({k: _plain(v) for k, v in r.items()})
		elif isinstance(r, (list, tuple)):
			out.append({n: _plain(v) for n, v in zip(names, r, strict=False)})
	return out


def _execute(d: dict, filters: dict) -> dict:
	from frappe.desk.query_report import run

	res = run(d["report"], filters=json.dumps(filters, default=str), ignore_prepared_report=True, are_default_filters=False)
	cols = _columns(res.get("columns") or [])
	rows = _rows(cols, res.get("result") or [])
	if res.get("add_total_row") and not res.get("skip_total_row") and rows:
		rows = rows[:-1]  # Frappe's total row: the screen totals for itself
	elif rows and cols and str(rows[-1].get(cols[0]["fieldname"]) or "").strip("'") in ("Total", _("Total")):
		rows = rows[:-1]  # a report's own total row (Gross Profit's), likewise
	return {"columns": cols, "rows": rows, "chart": res.get("chart"), "summary": res.get("report_summary"), "message": res.get("message")}


def _numbers(d: dict, cols: list[dict]) -> set[str]:
	return {c["fieldname"] for c in cols if c["type"] in NUMBER}


def leaves(rows: list[dict]) -> list[dict]:
	"""What a tree's totals count: its top rows, which hold everything under them (a parent
	may hold its own figures too, as an item group with items of its own does); all rows when
	it isn't a tree."""
	if not any(cint(r.get("indent")) > 0 for r in rows):
		return rows
	top = min(cint(r.get("indent")) for r in rows)
	return [r for r in rows if cint(r.get("indent")) == top]


def _totals(d: dict, cols: list[dict], rows: list[dict]) -> dict:
	t = d.get("totals")
	if not t:
		return {}
	if t is True:
		t = [c["fieldname"] for c in cols if c["type"] in ("Currency", "Float", "Int") and "rate" not in c["fieldname"]]
	rows = leaves(rows)
	return {k: flt(sum(flt(r.get(k)) for r in rows), 3) for k in t}


def _chart(d: dict, out: dict, rows: list[dict]) -> dict | None:
	c = d.get("chart")
	if c == "report":
		ch = out.get("chart") or {}
		data = ch.get("data") or {}
		if not data.get("labels"):
			return None
		return {
			"type": "line" if ch.get("type") == "line" else "donut" if ch.get("type") in ("pie", "donut", "percentage") else "bar",
			"label": ch.get("title") or "",
			"rows": [{"label": str(l), **{ds.get("name") or f"s{i}": flt((ds.get("values") or [])[j] if j < len(ds.get("values") or []) else 0) for i, ds in enumerate(data.get("datasets") or [])}} for j, l in enumerate(data["labels"])],
			"series": [ds.get("name") or f"s{i}" for i, ds in enumerate(data.get("datasets") or [])],
			"money": ch.get("fieldtype") == "Currency",
		}
	if not isinstance(c, dict):
		return None
	labels = {col["fieldname"]: col["label"] for col in out["columns"]}
	money = _money(d, out["columns"])
	if c.get("rows") == "detail" and any(cint(r.get("indent")) > 0 for r in rows):  # a tree's deepest rows (each day)
		deep = max(cint(r.get("indent")) for r in rows)
		rows = [r for r in rows if cint(r.get("indent")) == deep]
	else:
		rows = leaves(rows)
	if c.get("columns"):  # one bar per column, its sum
		have = [k for k in c["columns"] if k in labels]
		return {
			"type": c.get("type") or "bar",
			"label": c.get("label") or "",
			"rows": [{"label": labels[k], _("Amount"): flt(sum(flt(r.get(k)) for r in rows), 2)} for k in have],
			"series": [_("Amount")],
			"horizontal": bool(c.get("horizontal")),
			"money": all(k in money for k in have),
		}
	x = out["columns"][0]["fieldname"] if c.get("x") == "@first" and out["columns"] else c["x"]
	ys = c["y"] if isinstance(c["y"], list) else [c["y"]]
	acc: dict[str, dict] = {}
	for r in rows:
		k = str(r.get(x) or _("(none)"))
		a = acc.setdefault(k, {"label": k, **{y: 0.0 for y in ys}})
		for y in ys:
			a[y] += flt(r.get(y))
	sign = 1 if c.get("order") == "asc" else -1
	pts = sorted(acc.values(), key=lambda a: sign * a[ys[0]]) if c.get("top") else list(acc.values())
	if c.get("top"):
		pts = pts[: c["top"]]
	return {
		"type": c.get("type") or "bar",
		"label": c.get("label") or "",
		"rows": [{"label": p["label"], **{labels.get(y, y): flt(p[y], 2) for y in ys}} for p in pts],
		"series": [labels.get(y, y) for y in ys],
		"horizontal": bool(c.get("horizontal")),
		"money": all(y in money for y in ys),
	}


def _money(d: dict, cols: list[dict]) -> set[str]:
	m = set(d.get("money") or [])
	if "@numbers" in m:
		m |= {c["fieldname"] for c in cols if c["type"] in ("Float", "Int", "Currency")}
	return m | {c["fieldname"] for c in cols if c["type"] == "Currency"}


def _cards(d: dict, out: dict, rows: list[dict]) -> list[dict]:
	c = d.get("cards")
	if c == "report":
		return [
			{"label": s.get("label"), "value": flt(s.get("value")) if s.get("datatype") in NUMBER else s.get("value"), "money": s.get("datatype") == "Currency", "percent": s.get("datatype") == "Percent", "tone": (s.get("indicator") or "").lower()}
			for s in out.get("summary") or []
			if isinstance(s, dict) and s.get("label")
		]
	if not isinstance(c, list):
		return []
	money = _money(d, out["columns"])
	rows = leaves(rows)
	cards = []
	for x in c:
		pick = [r for r in rows if not x.get("where") or flt(r.get(x["where"]))]
		if x.get("agg") == "ratio":
			den = sum(flt(r.get(x["den"])) for r in pick)
			cards.append({"label": x["label"], "value": flt(100 * sum(flt(r.get(x["num"])) for r in pick) / den, 1) if den else 0, "percent": True})
			continue
		if x.get("agg") == "count":
			v = len({r.get(x["column"]) for r in pick})
		else:
			vals = [flt(r.get(x["column"])) for r in pick]
			v = sum(vals) / len(vals) if x.get("agg") == "avg" and vals else sum(vals)
		cards.append({"label": x["label"], "value": flt(v, 2), "money": x.get("agg") != "count" and x["column"] in money})
	return cards


def _link(doctype: str, name) -> dict | None:
	if not name:
		return None
	n = quote(str(name), safe="")
	own = {"Item": f"/lookup?item={n}", "Customer": f"/customers/{n}", "Supplier": f"/suppliers/{n}", "Batch": f"/batches/{n}", "Rx Stock Count Session": f"/counts/{n}",
		"Rx ADR Report": f"/adr/{n}", "Rx Chronic Medication": f"/medication/{n}", "Rx POS Offline Issue": f"/offline/{n}",
		"Rx Customer Request": f"/requests/{n}",
	}.get(doctype)
	if own:
		return {"to": own}
	from rx_ui.api import docs

	lk = docs.link(doctype, str(name)) or {}
	return {k: v for k, v in lk.items() if k in ("to", "href")}


def _links(d: dict, rows: list[dict], cols: list[dict] | None = None) -> None:
	own = {c["fieldname"]: c.get("options") for c in cols or [] if c.get("type") == "Link"}
	for col, spec in (d.get("links") or {}).items():
		dt, src = (spec[0], spec[1]) if isinstance(spec, (list, tuple)) else (spec, col)
		if dt == "@link":
			dt = own.get(col)
			if not dt:
				continue
		for r in rows:
			kind = r.get(dt[1:]) if dt.startswith("@") else dt
			if not kind or not frappe.db.exists("DocType", kind):
				continue
			lk = _link(kind, r.get(src))
			if lk:
				r.setdefault("_links", {})[col] = lk


def _shown(d: dict, cols: list[dict]) -> list[dict]:
	want = d.get("columns")
	hide = set(d.get("hide") or [])
	if not want:
		return [c for c in cols if not c.get("hidden") and c["fieldname"] not in hide]
	by = {c["fieldname"]: c for c in cols}
	return [by[f] for f in want if f in by]


def _key(d: dict, filters: dict) -> str:
	raw = json.dumps([frappe.session.user, d["key"], d["report"], filters], sort_keys=True, default=str)
	return "rx_ui:report:" + hashlib.sha1(raw.encode()).hexdigest()  # noqa: S324 -- a cache key


@frappe.whitelist()
def run(key: str, filters=None, fresh: int = 0) -> dict:
	"""The report with these filters: figures, chart, columns, rows (the first MAX_ROWS) and
	their totals, and where it is in the desk."""
	d = _def(key)
	f = resolve(d, filters)
	need = missing(d, f)
	if need:  # not run until they're chosen
		return {"key": key, "needs": need, "filters": f, "desk_url": _desk_url(d, f)}
	ck = _key(d, f)
	if not cint(fresh):
		hit = frappe.cache.get_value(ck)
		if hit:
			return {**hit, "cached": True}
	t = time.monotonic()
	out = _execute(d, f)
	rows = out["rows"]
	cols = _shown(d, out["columns"])
	money = _money(d, out["columns"])
	for c in cols:
		if c["fieldname"] in money:
			c["type"] = "Currency"
	_links(d, rows[:MAX_ROWS], out["columns"])
	first = out["columns"][0]["fieldname"] if out["columns"] else None
	res = {
		"key": key,
		"filters": f,
		"columns": cols,
		"mobile": [first if m == "@first" else m for m in (d.get("mobile") or [])],
		"rows": rows[:MAX_ROWS],
		"count": len(rows),
		"more": len(rows) > MAX_ROWS,
		"totals": _totals(d, out["columns"], rows),
		"chart": _chart(d, out, rows),
		"cards": _cards(d, out, rows),
		"message": out.get("message") if isinstance(out.get("message"), str) else None,
		"currency": frappe.get_cached_value("Company", scope.default_company(), "default_currency") if scope.default_company() else None,
		"desk_url": _desk_url(d, f),
		"ran_at": str(frappe.utils.now_datetime()),
		"ms": int((time.monotonic() - t) * 1000),
	}
	frappe.cache.set_value(ck, res, expires_in_sec=KEEP)
	return {**res, "cached": False}


def _desk_url(d: dict, f: dict) -> str:
	q = {k: (json.dumps(v) if isinstance(v, list) else v) for k, v in f.items()}
	return f"/app/query-report/{quote(d['report'])}?{urlencode(q)}"


# ---- export ------------------------------------------------------------------------------------------
def _can_export(d: dict) -> bool:
	ref = frappe.get_cached_value("Report", d["report"], "ref_doctype")
	try:
		return bool(ref and frappe.permissions.can_export(ref))
	except Exception:  # noqa: BLE001
		return False


@frappe.whitelist()
def export(key: str, filters=None, file_format: str = "xlsx") -> None:
	"""Every row of the report with these filters, every column, as Excel or CSV."""
	d = _def(key)
	if not _can_export(d):
		frappe.throw(_("You can't export this report."), frappe.PermissionError)
	f = resolve(d, filters)
	if missing(d, f):
		frappe.throw(_("Choose {0} first.").format(", ".join(missing(d, f))))
	out = _execute(d, f)
	cols = [c for c in out["columns"] if not c.get("hidden")]
	def cell(c, v):
		if c["type"] in ("Currency", "Float", "Percent") and isinstance(v, (int, float)):
			return round(v, 2 if c["type"] == "Currency" else 3)
		return v

	data = [[c["label"] for c in cols]] + [[cell(c, r.get(c["fieldname"])) for c in cols] for r in out["rows"]]
	name = f"{d['label']} {nowdate()}"
	if file_format == "csv":
		buf = io.StringIO()
		csv.writer(buf).writerows(data)
		frappe.response["filename"] = f"{name}.csv"
		frappe.response["filecontent"] = buf.getvalue()
	else:
		from frappe.utils.xlsxutils import make_xlsx

		frappe.response["filename"] = f"{name}.xlsx"
		frappe.response["filecontent"] = make_xlsx(data, d["label"][:31]).getvalue()
	frappe.response["type"] = "binary"
