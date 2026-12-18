"""Stock health (/rx/stock-health): one branch's stock at a glance, from rx_stock.

  Running low   items that sell here and won't last: below their reorder point, or less
                cover than the lead time (rx_stock's Rx Demand Profile), or below an Item
                Reorder level; out of stock first. Any open suggestion for it (Rx Stock
                Advice: a transfer or a purchase) is shown, to decide in the desk.
  Expiring      batches here expiring within the window (90 days), and expired ones still
                on the shelves (to write off); at-risk ones flagged from rx_stock's advice.
  Not moving    stock that has been here a while and not sold for 90 days: what it's
                worth, when it last sold.

Read-only: decisions stay where they are made (stock advice in the desk, write-off and
the item card here).
"""

from __future__ import annotations

from collections import defaultdict

import frappe
from frappe import _
from frappe.utils import add_days, date_diff, flt, getdate, nowdate

from rx_ui import scope

PROFILE = "Rx Demand Profile"
ADVICE = "Rx Stock Advice"
WINDOW = 90  # expiring within, days
STILL = 90  # not sold for, days
SOLD = ("Sales Invoice", "POS Invoice", "Delivery Note")
LIMIT = 200  # rows per list


def can_use(user: str | None = None) -> bool:
	user = user or frappe.session.user
	return (
		"rx_stock" in frappe.get_installed_apps()
		and bool(frappe.has_permission("Item", "read", user=user))
		and bool(frappe.has_permission("Bin", "read", user=user))
	)


def _branches() -> dict[str, set[str]]:
	"""The person's branches -> their selling warehouses (rx_stock's view of a branch)."""
	from rx_stock.demand.history import branch_warehouses

	allb = branch_warehouses()
	mine = scope.my_branches()
	whs = {w["name"] for w in scope.my_warehouses()}
	out = {}
	for b, ws in allb.items():
		if mine is not None and b not in mine:
			continue
		ws = ws & whs
		if ws:
			out[b] = ws
	return out


def _pick(branch: str | None) -> tuple[str, set[str], dict]:
	bs = _branches()
	if not bs:
		frappe.throw(_("You don't work at a branch with stock."), frappe.PermissionError)
	if branch and branch not in bs:
		frappe.throw(_("Not one of your branches: {0}").format(branch), frappe.PermissionError)
	b = branch or (scope.my_branch() if scope.my_branch() in bs else None) or sorted(bs)[0]
	return b, bs[b], bs


def _names(codes) -> dict[str, frappe._dict]:
	if not codes:
		return {}
	return {
		r.name: r
		for r in frappe.get_all("Item", {"name": ("in", list(codes))}, ["name", "item_name", "stock_uom"])
	}


def _bins(whs: set[str], codes=None) -> dict[str, frappe._dict]:
	"""item -> qty, on order, value and valuation rate across the warehouses."""
	f = {"warehouse": ("in", list(whs))}
	if codes is not None:
		f["item_code"] = ("in", list(codes) or [""])
	out: dict[str, frappe._dict] = {}
	for r in frappe.get_all("Bin", f, ["item_code", "actual_qty", "ordered_qty", "indented_qty", "stock_value"]):
		o = out.setdefault(r.item_code, frappe._dict(qty=0, on_order=0, value=0))
		o.qty += flt(r.actual_qty)
		o.on_order += flt(r.ordered_qty) + flt(r.indented_qty)
		o.value += flt(r.stock_value)
	for o in out.values():
		o.rate = o.value / o.qty if o.qty > 0 else 0
	return out


# ---- running low ---------------------------------------------------------------------------------------
def _low(branch: str, whs: set[str]) -> list[dict]:
	rows: dict[str, dict] = {}
	for p in frappe.get_all(
		PROFILE,
		{"branch": branch, "total_daily": (">", 0)},
		["item", "total_daily", "reorder_point", "stock_now", "on_order", "days_cover", "below_reorder", "lead_time", "last_sale"],
	):
		lead = max(flt(p.lead_time), 7)
		if not (p.below_reorder or flt(p.stock_now) <= 0 or flt(p.stock_now) <= flt(p.reorder_point) and flt(p.reorder_point) > 0 or flt(p.days_cover) < lead):
			continue
		rows[p.item] = {
			"item_code": p.item, "per_day": round(flt(p.total_daily), 2), "reorder_point": flt(p.reorder_point),
			"days": round(flt(p.days_cover), 1), "lead": round(lead), "why": "demand",
		}
	# Item Reorder levels, for items the forecast doesn't cover
	for r in frappe.get_all(
		"Item Reorder", {"warehouse": ("in", list(whs)), "warehouse_reorder_level": (">", 0)},
		["parent as item_code", "warehouse_reorder_level as level"],
	):
		if r.item_code in rows:
			continue
		rows.setdefault(r.item_code, {"item_code": r.item_code, "reorder_point": 0, "days": None, "per_day": None, "why": "level"})
		rows[r.item_code]["reorder_point"] += flt(r.level)
	if not rows:
		return []
	bins = _bins(whs, rows)
	names = _names(rows)
	advice = defaultdict(list)
	if frappe.db.table_exists(ADVICE):
		for a in frappe.get_all(
			ADVICE,
			{"status": "Open", "branch": branch, "item": ("in", list(rows)), "advice_type": ("in", ("Purchase", "Transfer"))},
			["item", "advice_type", "qty", "source_warehouse", "supplier", "priority"],
		):
			advice[a.item].append(
				{"kind": a.advice_type, "qty": flt(a.qty), "from": a.source_warehouse or a.supplier, "priority": a.priority}
			)
	out = []
	for code, r in rows.items():
		b = bins.get(code) or frappe._dict(qty=0, on_order=0)
		if r["why"] == "level" and b.qty + b.on_order > r["reorder_point"]:
			continue
		n = names.get(code) or frappe._dict()
		out.append({
			**r, "item_name": n.get("item_name") or code, "uom": n.get("stock_uom"), "qty": b.qty,
			"on_order": b.on_order, "out": b.qty <= 0, "advice": advice.get(code, []),
		})
	out.sort(key=lambda r: (not r["out"], r["days"] if r["days"] is not None else 999, r["item_name"]))
	return out[:LIMIT]


# ---- expiring -------------------------------------------------------------------------------------------
def _expiring(branch: str, whs: set[str], window: int) -> list[dict]:
	from rx_stock.demand.engine import conf
	from rx_stock.write_offs import batches_in

	now = getdate(nowdate())
	until = getdate(add_days(now, window))
	rows = [r for r in batches_in(list(whs)) if r.expiry and getdate(r.expiry) <= until]
	if not rows:
		return []
	sell_by = conf().sell_by
	codes = {r.item_code for r in rows}
	names = _names(codes)
	rates = {}
	for b in frappe.get_all("Bin", {"warehouse": ("in", list(whs)), "item_code": ("in", list(codes))}, ["item_code", "warehouse", "valuation_rate"]):
		rates[(b.item_code, b.warehouse)] = flt(b.valuation_rate)
	risky = set()
	if frappe.db.table_exists(ADVICE):
		risky = set(frappe.get_all(ADVICE, {"status": ("in", ("Open", "Accepted")), "advice_type": "Expiry", "batch_no": ("in", list({r.batch_no for r in rows}))}, pluck="batch_no"))
	wh_label = dict(frappe.get_all("Warehouse", {"name": ("in", list(whs))}, ["name", "warehouse_name"], as_list=True))
	out = []
	for r in rows:
		days = date_diff(r.expiry, now)
		n = names.get(r.item_code) or frappe._dict()
		out.append({
			"item_code": r.item_code, "item_name": n.get("item_name") or r.item_code, "uom": n.get("stock_uom"),
			"batch_no": r.batch_no, "expiry_date": str(r.expiry), "days": days, "qty": flt(r.qty),
			"value": flt(r.qty) * rates.get((r.item_code, r.warehouse), 0),
			"warehouse": r.warehouse, "warehouse_label": wh_label.get(r.warehouse, r.warehouse),
			"expired": days < 0, "past_sell_by": 0 <= days <= sell_by, "at_risk": r.batch_no in risky,
		})
	out.sort(key=lambda r: (r["days"], r["item_name"]))
	return out[:LIMIT]


# ---- not moving -----------------------------------------------------------------------------------------
def _still(whs: set[str], days: int) -> list[dict]:
	since = add_days(nowdate(), -days)
	held = {c: b for c, b in _bins(whs).items() if b.qty > 0}
	if not held:
		return []
	codes = list(held)
	sold = dict(frappe.db.sql(
		"""select item_code, max(posting_date) from `tabStock Ledger Entry`
		where is_cancelled = 0 and actual_qty < 0 and warehouse in %(whs)s and item_code in %(codes)s
		  and voucher_type in %(sold)s group by item_code""",
		{"whs": tuple(whs), "codes": tuple(codes), "sold": SOLD},
	))
	first = dict(frappe.db.sql(
		"""select item_code, min(posting_date) from `tabStock Ledger Entry`
		where is_cancelled = 0 and actual_qty > 0 and warehouse in %(whs)s and item_code in %(codes)s
		group by item_code""",
		{"whs": tuple(whs), "codes": tuple(codes)},
	))
	since_d = getdate(since)
	names = _names(codes)
	out = []
	for c, b in held.items():
		last = sold.get(c)
		if last and getdate(last) >= since_d:
			continue
		if not first.get(c) or getdate(first[c]) > since_d:  # not here long enough to tell
			continue
		n = names.get(c) or frappe._dict()
		out.append({
			"item_code": c, "item_name": n.get("item_name") or c, "uom": n.get("stock_uom"), "qty": b.qty,
			"value": b.value, "last_sale": str(last) if last else None, "since": str(first[c]),
		})
	out.sort(key=lambda r: (-r["value"], r["item_name"]))
	return out[:LIMIT]


# ---- the page ------------------------------------------------------------------------------------------
@frappe.whitelist()
def health(branch: str | None = None, window: int = WINDOW) -> dict:
	if not can_use():
		frappe.throw(_("You can't see stock health."), frappe.PermissionError)
	window = min(max(int(window or WINDOW), 7), 365)
	b, whs, bs = _pick(branch)
	low = _low(b, whs)
	exp = _expiring(b, whs, window)
	still = _still(whs, STILL)
	return {
		"branch": b,
		"branches": sorted(bs),
		"window": window,
		"still_days": STILL,
		"low": low,
		"expiring": exp,
		"still": still,
		"summary": {
			"out": sum(1 for r in low if r["out"]),
			"low": len(low),
			"expired": sum(1 for r in exp if r["expired"]),
			"expiring": len(exp),
			"expiring_value": sum(r["value"] for r in exp),
			"still": len(still),
			"still_value": sum(r["value"] for r in still),
		},
		"can_write_off": _write_off(),
		"advice": bool(frappe.db.table_exists(ADVICE) and frappe.has_permission(ADVICE, "read")),
	}


def _write_off() -> bool:
	from rx_ui.api.stock import can_write_off

	return can_write_off()


def _counts(user: str | None = None) -> tuple[str, int, int, int] | None:
	if not can_use(user):
		return None
	try:
		from rx_stock.write_offs import expired_in

		b, whs, _bs = _pick(None)
		low = _low(b, whs)
		return b, sum(1 for r in low if r["out"]), len(low), len(expired_in(list(whs)))
	except Exception:  # noqa: BLE001 -- a badge
		return None


def badge(user: str | None = None) -> int:
	"""The sidebar: out of stock and expired batches at the person's branch."""
	c = _counts(user)
	return (c[1] + c[3]) if c else 0


def home_badge(user: str | None = None) -> dict | None:
	"""Rx Home's tile: red for out of stock / expired, amber for running low."""
	c = _counts(user)
	if not c:
		return None
	b, out, low, expired = c
	if out or expired:
		bits = [f"{out} out of stock" if out else None, f"{expired} expired batch(es)" if expired else None]
		return {"count": out + expired, "tone": "red", "title": ", ".join(filter(None, bits)) + f" at {b}"}
	if low:
		return {"count": low, "tone": "amber", "title": f"{low} running low at {b}"}
	return None
