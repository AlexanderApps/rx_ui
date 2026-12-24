"""Today's sales (/rx/sales): a day's takings for a branch, the person's own, or every branch.

Built on Rx Home's dashboard (rx_setup.home): its sales widgets and their scopes decide who
sees what (sellers: their own sales; branch leads: their branches'; owners: all), and its
functions do the sums. Here: one day at a time, against the same weekday a week before
(a Tuesday against a Tuesday), plus the tills (shifts open, takings by till), returns and
the latest sales.
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, get_datetime, getdate, nowdate

from rx_ui import scope as rx_scope

SI = "Sales Invoice"
RECENT = 12


def _dash():
	from rx_setup.ui_api import dashboard

	return dashboard


def my_scope(user: str | None = None) -> str | None:
	"""mine / branch / all, from Rx Home's Sales widget and the person's roles."""
	if "rx_setup" not in frappe.get_installed_apps():
		return None
	user = user or frappe.session.user
	if not frappe.has_permission(SI, "read", user=user):
		return None
	try:
		from rx_setup.ui_api.role_variants import with_bases

		d = _dash()
		w = d.by_key().get("sales")
		if not w:
			return None
		roles = with_bases(frappe.get_roles(user))
		if user == "Administrator":
			roles |= {"System Manager"}
		return d.scope_of(w, roles)
	except Exception:  # noqa: BLE001 -- a check
		frappe.clear_last_message()
		return None


def can_use(user: str | None = None) -> bool:
	return bool(my_scope(user))


def _choices(sc: str) -> list[str]:
	"""Branches the person may look at one by one."""
	if sc == "mine":
		return []
	if sc == "all":
		return frappe.get_all("Rx Branch", {"status": ("!=", "Closed")}, pluck="name", order_by="name")
	mine = _dash().user_branches(frappe.session.user)
	if mine is None:
		return frappe.get_all("Rx Branch", {"status": ("!=", "Closed")}, pluck="name", order_by="name")
	return mine


def _ctx(sc: str, branch: str | None, day) -> frappe._dict:
	d = _dash()
	ctx = d.context(frappe.session.user, sc, "today", {})
	ctx.start = ctx.end = day
	ctx.prev_start = ctx.prev_end = getdate(add_days(day, -7))
	if branch:  # one branch: its tills and cost centre
		bits = d.branch_bits([branch])
		ctx.update(scope="branch", branches=bits.names, profile_of=bits.profile_of, cc_of=bits.cc_of, warehouses=bits.warehouses)
	return ctx


def _call(fn, ctx):
	try:
		return fn(ctx)
	except Exception:  # noqa: BLE001 -- one part missing, never the page
		frappe.log_error(title=f"RxPharm Plus: today's sales ({fn.__name__})")
		return None


def _where(ctx) -> tuple[str, dict]:
	from rx_setup.ui_api.widgets import scope_sql

	return scope_sql(ctx)


def _tills(ctx) -> list[dict]:
	"""Takings by till (POS profile) for the day, with the shifts open now."""
	where, p = _where(ctx)
	rows = frappe.db.sql(
		f"""select si.pos_profile, sum(si.base_grand_total) amt, sum(si.is_return = 0) n
		from `tabSales Invoice` si where si.docstatus = 1 and si.posting_date = %(d)s {where}
		group by si.pos_profile""",
		{"d": ctx.start, **p},
		as_dict=True,
	)
	by = {r.pos_profile or "": r for r in rows}
	shifts = {}
	if ctx.start == getdate(nowdate()) and frappe.db.exists("DocType", "POS Opening Shift"):  # open now: today only
		f = {"status": "Open", "docstatus": 1}
		if ctx.scope == "mine":
			f["user"] = ctx.user
		elif ctx.scope == "branch":
			f["pos_profile"] = ("in", list(ctx.profile_of) or [""])
		for s in frappe.get_all("POS Opening Shift", f, ["name", "pos_profile", "user", "period_start_date"]):
			shifts.setdefault(s.pos_profile, []).append(
				{"name": s.name, "user": frappe.utils.get_fullname(s.user), "since": str(get_datetime(s.period_start_date))}
			)
	out = []
	for prof in sorted(set(by) | set(shifts)):
		r = by.get(prof) or frappe._dict(amt=0, n=0)
		out.append({
			"till": prof or None,
			"label": prof or _("Not at a till"),
			"branch": ctx.profile_of.get(prof),
			"amount": flt(r.amt),
			"sales": cint(r.n),
			"open": shifts.get(prof, []),
		})
	out.sort(key=lambda t: (-t["amount"], t["label"]))
	return out


def _staff(ctx) -> list[dict]:
	"""Net sales by who made them (returns taken off), with how many sales (returns not counted)."""
	where, p = _where(ctx)
	rows = frappe.db.sql(
		f"""select si.owner, sum(si.base_grand_total) amt, sum(si.is_return = 0) n, sum(si.is_return = 1) r
		from `tabSales Invoice` si where si.docstatus = 1 and si.posting_date = %(d)s {where}
		group by si.owner order by amt desc limit 8""",
		{"d": ctx.start, **p},
	)
	out = []
	for u, amt, n, r in rows:
		bits = [f"{cint(n)} sale{'s' if cint(n) != 1 else ''}"]
		if cint(r):
			bits.append(f"{cint(r)} return{'s' if cint(r) != 1 else ''}")
		out.append({"label": frappe.utils.get_fullname(u), "value": flt(amt), "sub": ", ".join(bits)})
	return out


def _returns(ctx) -> dict:
	where, p = _where(ctx)
	rows = frappe.db.sql(
		f"""select si.name, si.customer_name, si.base_grand_total amt, si.posting_time, si.return_against
		from `tabSales Invoice` si where si.docstatus = 1 and si.is_return = 1 and si.posting_date = %(d)s {where}
		order by si.posting_time desc""",
		{"d": ctx.start, **p},
		as_dict=True,
	)
	return {
		"count": len(rows),
		"amount": -sum(flt(r.amt) for r in rows),
		"rows": [
			{"name": r.name, "customer": r.customer_name, "amount": -flt(r.amt), "time": str(r.posting_time)[:5], "against": r.return_against}
			for r in rows[:RECENT]
		],
	}


def _recent(ctx) -> list[dict]:
	where, p = _where(ctx)
	rows = frappe.db.sql(
		f"""select si.name, si.customer, si.customer_name, si.base_grand_total amt, si.posting_time, si.owner,
			si.pos_profile, si.outstanding_amount, si.is_return
		from `tabSales Invoice` si where si.docstatus = 1 and si.posting_date = %(d)s {where}
		order by si.posting_time desc, si.creation desc limit {RECENT}""",
		{"d": ctx.start, **p},
		as_dict=True,
	)
	modes = {}
	if rows:
		for parent, mode in frappe.db.sql(
			"""select parent, mode_of_payment from `tabSales Invoice Payment`
			where parent in %(n)s and amount != 0 order by idx""",
			{"n": tuple(r.name for r in rows)},
		):
			modes.setdefault(parent, []).append(mode)
	return [
		{
			"name": r.name, "customer": r.customer, "customer_name": r.customer_name, "amount": flt(r.amt),
			"time": str(r.posting_time)[:5], "by": frappe.utils.get_fullname(r.owner) if ctx.scope != "mine" else None,
			"till": r.pos_profile, "on_account": flt(r.outstanding_amount) > 0.005 and not r.is_return,
			"return": bool(r.is_return), "paid_by": ", ".join(dict.fromkeys(modes.get(r.name, []))),
		}
		for r in rows
	]


@frappe.whitelist()
def day(date: str | None = None, branch: str | None = None) -> dict:
	sc = my_scope()
	if not sc:
		frappe.throw(_("You can't see sales."), frappe.PermissionError)
	today = getdate(nowdate())
	d = getdate(date) if date else today
	if d > today:
		d = today
	choices = _choices(sc)
	if branch and branch not in choices:
		frappe.throw(_("Not one of your branches: {0}").format(branch), frappe.PermissionError)
	if not branch and sc == "branch" and choices:
		here = rx_scope.my_branch()
		branch = here if here in choices else (choices[0] if len(choices) == 1 else None)
	ctx = _ctx(sc, branch, d)

	from rx_setup.ui_api import widgets as W

	total = _call(W.sales, ctx) or {}
	before, n_before = W.sales_total(ctx, ctx.prev_start, ctx.prev_end)
	now_total, n = W.sales_total(ctx, ctx.start, ctx.end)
	rets = _returns(ctx)
	return {
		"scope": sc,
		"date": str(d),
		"today": str(today),
		"before": str(ctx.prev_start),
		"branch": branch,
		"branches": choices,
		"all_allowed": sc == "all" or (sc == "branch" and len(choices) > 1),
		"currency": ctx.currency,
		"total": now_total,
		"gross": now_total + rets["amount"],
		"sales": n,
		"average": now_total / n if n else 0,
		"last_week": before,
		"last_week_sales": n_before,
		"delta": total.get("delta"),
		"hours": _call(W.sales_trend, ctx),
		"payments": (_call(W.payments, ctx) or {}).get("rows", []),
		"items": (_call(W.top_items, ctx) or {}).get("rows", []),
		"staff": _staff(ctx) if sc != "mine" else [],
		"tills": _tills(ctx),
		"returns": rets,
		"recent": _recent(ctx),
	}
