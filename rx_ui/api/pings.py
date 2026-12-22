"""Asked for (/rx/pings), on rx_stock's Rx Ping: what customers asked for, in stock or not,
per branch.

List        each product asked for: our item (or typed freely), branch, how many times and how
            many were wanted in the retention period, customers waiting (open requests), last
            asked, status (open / ordered / stocked / dismissed); search, by status and branch
Count an ask  type what the customer asked for: our items and earlier asks are suggested (close
            spellings too); rx_stock.pings.ping counts it at the person's branch
An ask's detail  its recent asks (when, from the till or the desk), other spellings merged in
Managers    tick and mark ordered / stocked / dismissed, or merge spellings of the same product
            (rx_stock.pings.set_status / merge)
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import cint, flt

PING, LOG = "Rx Ping", "Rx Ping Log"
PAGE = 100
SHOW = ("Open", "Ordered", "Stocked", "Dismissed", "Archived")


def _on() -> bool:
	return "rx_stock" in frappe.get_installed_apps() and bool(frappe.db.exists("DocType", PING))


def can_use(user: str | None = None) -> bool:
	return _on() and bool(frappe.has_permission(PING, "read", user=user)) and bool(frappe.has_permission("Item", "read", user=user))


def _need() -> None:
	if not can_use():
		frappe.throw(_("You can't see what customers asked for."), frappe.PermissionError)


@frappe.whitelist()
def overview(status: str | None = "Open", branch: str | None = None, txt: str | None = None, start: int = 0) -> dict:
	_need()
	from rx_stock import ui_api as P

	f = {}
	if status in SHOW:
		f["status"] = status
	if branch:
		f["branch"] = branch
	or_filters = None
	if txt and txt.strip():
		k = P.key_of(txt)
		or_filters = [["match_key", "like", f"%{k}%"], ["aliases", "like", f"%{k}%"], ["item", "like", f"%{txt.strip()}%"]]
	rows = frappe.get_all(
		PING,
		filters=f,
		or_filters=or_filters,
		fields=["name", "product", "item", "branch", "status", "pings", "qty", "open_requests", "first_pinged", "last_pinged", "aliases"],
		order_by="open_requests desc, pings desc, last_pinged desc",
		start=cint(start),
		limit=PAGE + 1,
	)
	more = len(rows) > PAGE
	rows = rows[:PAGE]
	items = [r.item for r in rows if r.item]
	names = dict(frappe.get_all("Item", {"name": ("in", items)}, ["name", "item_name"], as_list=True)) if items else {}
	# stock now at the ping's branch, for items
	stock = {}
	for r in rows:
		if r.item:
			wh = P.branch_warehouse(r.branch)
			if wh:
				stock[r.name] = flt(frappe.db.get_value("Bin", {"item_code": r.item, "warehouse": wh}, "actual_qty"))
	for r in rows:
		r.pings, r.qty, r.open_requests = cint(r.pings), flt(r.qty), cint(r.open_requests)
		r.item_name = names.get(r.item)
		r.stock = stock.get(r.name)
		r.spellings = len([a for a in (r.aliases or "").splitlines() if a.strip()])
		r.first_pinged, r.last_pinged = str(r.first_pinged or "")[:16], str(r.last_pinged or "")[:16]
		del r["aliases"]
	counts = dict(frappe.db.sql(f"select status, count(*) from `tab{PING}`" + (" where branch = %s" if branch else "") + " group by status", (branch,) if branch else ()))
	months, _after = P.retention()
	mine = P.my_branches()
	return {
		"rows": rows,
		"more": more,
		"counts": {s: cint(counts.get(s)) for s in SHOW},
		"branches": mine,
		"my_branch": P.my_branch(),
		"is_manager": P.is_manager(),
		"months": months,
	}


@frappe.whitelist()
def detail(name: str) -> dict:
	"""An ask's recent asks and its other spellings."""
	_need()
	doc = frappe.get_doc(PING, name)
	logs = frappe.get_all(LOG, {"ping": name}, ["asked_on", "qty", "source", "pos_profile"], order_by="asked_on desc", limit=20)
	waiting = frappe.db.sql(
		"""select r.name, r.customer_name, r.status, r.needed_by from `tabRx Customer Request Item` i
		join `tabRx Customer Request` r on r.name = i.parent where i.ping = %s and r.status in ('Open', 'Ready', 'Partly Fulfilled')
		order by r.needed_by""",
		name,
		as_dict=True,
	)
	return {
		"name": doc.name,
		"logs": [{"asked_on": str(x.asked_on)[:16], "qty": flt(x.qty), "source": x.source, "till": x.pos_profile} for x in logs],
		"spellings": [a for a in (doc.aliases or "").splitlines() if a.strip()],
		"waiting": waiting,
	}
