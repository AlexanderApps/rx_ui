"""What the sidebar and the phone's tabs hold, besides Home and the full list of actions:

- the working branch: staff who cover several branches choose the one they are working
  at; rx_ui's defaults follow it (warehouse, cost center, company). It never widens or
  narrows what they may see: that stays rx_setup's.
- pins: a person's daily actions, a few. Until they choose, a default by what they do
  (accounts staff: the money screens; everyone else: the counter and stock ones).
- To do: one list of work waiting, gathered from rx_ui's screens (drafts, transfers, stock
  counts, expired stock) and Rx Home's badges (refills due, orders to approve, deliveries,
  stock advice...), each opening where it's cleared.
"""

from __future__ import annotations

import json

from urllib.parse import quote

import frappe
from frappe import _

from rx_ui import scope

BRANCH_KEY = "rx_ui_branch"
PINS_KEY = "rx_ui_pins"
MAX_PINS = 8
ACCOUNTS_ROLES = {"Accounts User", "Accounts Manager"}
# everyone starts with these pinned (the ones they may open); the rest is filled from their
# kind of work: the first match of FILL wins
DEFAULT_PINS = ["dashboard", "customers", "lookup"]
FILL = [
	(ACCOUNTS_ROLES, ["pay-in", "pay-out", "f/expense", "f/supplier_invoice"]),
	(None, ["transfers", "receive", "count", "sales"]),
]
DEFAULT_PIN_COUNT = 3


# ---- working branch ----------------------------------------------------------------------------
def branch_choices() -> list[str]:
	"""The branches this person may work at (theirs, or every branch when not limited)."""
	if not frappe.db.exists("DocType", "Rx Branch"):
		return []
	mine = scope.my_branches()
	f = {"name": ("in", mine)} if mine is not None else {}
	return frappe.get_all("Rx Branch", f, pluck="name", order_by="name")


def chosen_branch() -> str | None:
	"""The branch chosen in /rx, if it's still one of theirs."""
	b = frappe.defaults.get_user_default(BRANCH_KEY)
	return b if b and b in branch_choices() else None


@frappe.whitelist(methods=["POST"])
def set_branch(branch: str) -> dict:
	if branch not in branch_choices():
		frappe.throw(_("{0} isn't one of your branches.").format(branch), frappe.PermissionError)
	frappe.defaults.set_user_default(BRANCH_KEY, branch)
	from rx_ui.api.boot import boot

	return boot()  # defaults, badges and To do all follow the branch


# ---- pins ---------------------------------------------------------------------------------------
def default_pins(allowed: list[str], user: str | None = None) -> list[str]:
	"""Overview, Customers, Item lookup, as far as they may open them; short of three, filled
	from their kind of work, then from anything else they can do."""
	roles = set(frappe.get_roles(user or frappe.session.user))
	wanted = [k for k in DEFAULT_PINS if k in allowed]
	fill = next((keys for need, keys in FILL if need is None or roles & need), [])
	wanted += [k for k in fill if k in allowed and k not in wanted]
	wanted += [k for k in allowed if k not in wanted and not k.startswith("link/")]
	return wanted[:DEFAULT_PIN_COUNT]


def pins(allowed: list[str], user: str | None = None) -> list[str]:
	saved = frappe.defaults.get_user_default(PINS_KEY, user=user or frappe.session.user)
	if saved:
		try:
			keys = json.loads(saved)
			return [k for k in keys if k in allowed][:MAX_PINS]
		except ValueError:
			pass
	return default_pins(allowed, user)


@frappe.whitelist(methods=["POST"])
def set_pins(keys) -> list[str]:
	"""Save the person's pins (in order); [] means none, reset() goes back to the default."""
	from rx_ui.api.boot import actions

	keys = json.loads(keys) if isinstance(keys, str) else (keys or [])
	allowed = [a["key"] for a in actions() if not a["key"].startswith("link/")]
	keys = [k for k in dict.fromkeys(keys) if k in allowed][:MAX_PINS]
	frappe.defaults.set_user_default(PINS_KEY, json.dumps(keys))
	return keys


@frappe.whitelist(methods=["POST"])
def reset_pins() -> list[str]:
	from rx_ui.api.boot import actions

	frappe.defaults.clear_user_default(PINS_KEY)
	return default_pins([a["key"] for a in actions()])


# ---- To do --------------------------------------------------------------------------------------
def _ours(user: str) -> list[dict]:
	"""rx_ui's own work waiting."""
	from rx_ui.api.boot import ACTIONS, _allowed, _drafts

	ok = {a["key"] for a in ACTIONS if _allowed(a, user)}
	out = []
	n = _drafts()
	if n:
		out.append({"key": "drafts", "label": _("Drafts to finish"), "count": n, "to": "/drafts", "icon": "file-pen", "tone": "gray"})
	if "transfers" in ok:
		from rx_ui.api.transfers import counts

		c = counts()
		if c.get("arriving"):
			out.append({"key": "arriving", "label": _("Transfers arriving"), "count": c["arriving"], "to": "/transfers?tab=arriving", "icon": "package-open", "tone": "orange"})
		if c.get("to_approve"):
			out.append({"key": "to_approve", "label": _("Transfer requests to approve"), "count": c["to_approve"], "to": "/transfers?tab=to_approve", "icon": "badge-check", "tone": "orange"})
		if c.get("to_send"):
			out.append({"key": "to_send", "label": _("Requests to send"), "count": c["to_send"], "to": "/transfers?tab=to_send", "icon": "package", "tone": "orange"})
	if "refills" in ok:
		from rx_care.ui_api import refills_badge as home_badge

		b = home_badge(user)
		if b and b.get("count"):
			out.append({"key": "refills", "label": _("Refills due"), "title": b.get("title"), "count": int(b["count"]), "to": "/refills", "icon": "pill", "tone": b.get("tone") or "orange"})
	if "approvals" in ok:
		from rx_ui.api.approvals import count

		n = count(user)
		if n:
			out.append({"key": "approvals", "label": _("Orders to approve"), "count": n, "to": "/approvals", "icon": "badge-check", "tone": "orange"})
	from rx_ui.forms import REGISTRY

	so = REGISTRY.get("sales_order")
	if so and so.can_use(user):  # orders waiting on their next step (rx_setup.sell_steps)
		from rx_ui.api.sell_steps import counts as order_counts

		c = order_counts()
		tabs = list(so.list_tabs())
		if c.get("deliver") and len(tabs) > 1:
			out.append({"key": "orders_deliver", "label": _("Orders to issue"), "count": c["deliver"], "to": f"/f/sales_order?status={quote(tabs[0])}", "icon": "package-check", "tone": "orange"})
		if c.get("bill"):
			out.append({"key": "orders_bill", "label": _("Orders to invoice"), "count": c["bill"], "to": f"/f/sales_order?status={quote(tabs[-1])}", "icon": "receipt", "tone": "orange"})
	if "count" in ok:
		from rx_ui.api.stock import open_counts

		n = open_counts()
		if n:
			out.append({"key": "count", "label": _("Stock counts open"), "count": n, "to": "/count", "icon": "clipboard-check", "tone": "blue"})
	if "write-off" in ok:
		from rx_ui.api.stock import expired_count

		n = expired_count()
		if n:
			out.append({"key": "expired", "label": _("Expired stock to write off"), "count": n, "to": "/write-off", "icon": "archive-x", "tone": "red"})
	return out


OWN = {"/approvals", "/refills"}  # screens whose waiting work _ours() already lists

# Rx Home tiles with a screen here though the tile itself goes to the desk (another app
# owns the tile, or rx_ui doesn't replace it): tile key -> (action, route). Besides these,
# every tile an action names in its `home` (boot.ACTIONS) opens that action.
TILE_ROUTES = {
	"dashboard": ("dashboard", "/dashboard"),
	"items": ("lookup", "/items"),
	"prices": ("pricing", "/pricing"),
	"transfer_stock": ("transfers", "/transfers/push"),
	"stock_count": ("count", "/count"),
	"count_sessions": ("count", "/count"),
	"staff": ("staff", "/staff"),
	"insurers": ("insurers", "/insurers"),
	"credit_customers": ("credit", "/credit"),
	"supplier_invoice": ("f/supplier_invoice", "/f/supplier_invoice"),
	"expiring": ("stock-health", "/stock-health?tab=expiring"),
	"low_stock": ("stock-health", "/stock-health?tab=low"),
}
# counted by their screen's own To do entry when it has one (Stock health): not twice
COUNTED_BY_SCREEN = {"expiring", "low_stock"}


def _tile_routes() -> dict[str, tuple[str, str]]:
	from rx_ui.api.boot import ACTIONS

	out = {}
	for a in ACTIONS:
		homes = a.get("home") or []
		for h in homes if isinstance(homes, list) else [homes]:
			out[h["key"]] = (a["key"], f"/{a['key']}{h.get('query') or ''}")
	return {**out, **TILE_ROUTES}


class _Here:
	"""Which of rx_ui's screens this person may use, each checked once, when first asked."""

	def __init__(self, user: str):
		self.user, self.seen = user, {}

	def action(self, key: str) -> dict | None:
		if key not in self.seen:
			from rx_ui.api.boot import ACTIONS, _allowed

			if key.startswith("f/"):
				from rx_ui.forms import REGISTRY

				d = REGISTRY.get(key[2:])
				try:
					ok = bool(d and d.can_use(self.user))
				except Exception:  # noqa: BLE001
					ok = False
				self.seen[key] = {"key": key} if ok else None
			else:
				a = next((a for a in ACTIONS if a["key"] == key), None)
				self.seen[key] = a if a and _allowed(a, self.user) else None
		return self.seen[key]

	def route(self, tile_key: str, routes: dict) -> tuple[dict, str] | None:
		"""(action, route) when the tile has a screen here this person may use."""
		got = routes.get(tile_key)
		a = got and self.action(got[0])
		return (a, got[1]) if a else None


def _rx_home(user: str) -> list[dict]:
	"""Rx Home's badges (its own setting turns them off), each opening its tile."""
	if "rx_setup" not in frappe.get_installed_apps():
		return []
	from rx_setup.ui_api.home_page import get_badges, visible

	from rx_ui.api.boot import _href

	badges = get_badges()
	if not badges:
		return []
	routes, here = _tile_routes(), _Here(user)
	out = []
	for t in visible(user):
		b = badges.get(t["key"])
		if not b:
			continue
		href = _href(t)
		if not href:
			continue
		item = {
			"key": f"home/{t['key']}",
			"label": _(t["label"]),
			"title": b.get("title"),
			"count": int(b.get("count") or 0),
			"tone": b.get("tone") or "gray",
			"icon": t.get("icon"),
		}
		got = None if href.startswith("/rx/") else here.route(t["key"], routes)
		if href.startswith("/rx/") or got:  # a screen here: open it here
			item["to"] = got[1] if got else href[len("/rx") :]
			if item["to"].split("?")[0] in OWN:  # rx_ui counts these itself (above)
				continue
			if t["key"] in COUNTED_BY_SCREEN and any(o.get("to", "").split("?")[0] == item["to"].split("?")[0] for o in out):
				continue  # that screen is listed already, with its own count
			a = got and got[0]
			if a and a.get("badge"):  # the screen's own count, so the two always agree
				try:
					n = int(frappe.get_attr(a["badge"])(user) or 0)
				except Exception:  # noqa: BLE001 -- a count
					n = item["count"]
				if n != item["count"]:
					item.update(count=n, title=None)
				if not n:
					continue
		else:
			item["url"] = href
		out.append(item)
	return out


# a document's page in rx_ui, where there is one; else the desk's form
DOC_ROUTES = {
	"Purchase Order": "/f/purchase_order/{}",
	"Sales Order": "/f/sales_order/{}",
	"Material Request": "/f/material_request/{}",
	"Purchase Invoice": "/f/supplier_invoice/{}",
	"Customer": "/customers/{}",
	"Supplier": "/suppliers/{}",
	"Sales Invoice": "/doc/sales-invoice/{}",
	"Delivery Note": "/doc/delivery-note/{}",
	"Purchase Receipt": "/doc/purchase-receipt/{}",
	"Payment Entry": "/doc/payment-entry/{}",
	"Stock Entry": "/doc/stock-entry/{}",
	"Rx ADR Report": "/adr/{}",
	"Rx Quotation Import": "/quotes/{}",
	"Rx Invoice Import": "/invoice-imports/{}",
	"Rx POS Offline Issue": "/offline/{}",
	"POS Closing Shift": "/shifts/{}",
	"Rx Customer Request": "/requests/{}",
	"Rx Branch": "/branches/{}",
	"Product Bundle": "/bundles/{}",
}
ASSIGNED_MAX = 20
NOTES_MAX = 15


def doc_link(doctype: str | None, name: str | None) -> dict:
	"""{to} for a page in rx_ui, {url} for the desk's form, or {} without a document."""
	if not doctype or not name:
		return {}
	from urllib.parse import quote

	if doctype in DOC_ROUTES:
		return {"to": DOC_ROUTES[doctype].format(quote(name, safe=""))}
	return {"url": f"/desk/{frappe.scrub(doctype).replace('_', '-')}/{quote(name, safe='')}"}


def _text(html: str | None, n: int = 140) -> str:
	t = frappe.utils.strip_html(html or "").strip()
	return t if len(t) <= n else t[: n - 1].rstrip() + "…"


def _assigned(user: str) -> dict:
	"""Open assignments (the desk's ToDo) for the person, soonest due first."""
	f = {"allocated_to": user, "status": "Open"}
	fields = ["name", "description", "reference_type", "reference_name", "date", "priority", "assigned_by", "assigned_by_full_name"]
	# the ones with a due date first, soonest first; then the undated, newest first
	rows = frappe.get_all("ToDo", {**f, "date": ("is", "set")}, fields, order_by="date asc", limit=ASSIGNED_MAX)
	if len(rows) < ASSIGNED_MAX:
		rows += frappe.get_all("ToDo", {**f, "date": ("is", "not set")}, fields, order_by="creation desc", limit=ASSIGNED_MAX - len(rows))
	today = frappe.utils.getdate()
	return {
		"count": frappe.db.count("ToDo", f),
		"rows": [
			{
				"name": r.name, "text": _text(r.description) or r.reference_name or _("A task"),
				"doc": f"{_(r.reference_type)} {r.reference_name}" if r.reference_type and r.reference_name else None,
				"due": str(r.date) if r.date else None, "late": bool(r.date and frappe.utils.getdate(r.date) < today),
				"high": r.priority == "High",
				"by": r.assigned_by_full_name if r.assigned_by and r.assigned_by != user else None,
				**doc_link(r.reference_type, r.reference_name),
			}
			for r in rows
		],
	}


def _notifications(user: str) -> dict:
	f = {"for_user": user}
	rows = frappe.get_all(
		"Notification Log", f, ["name", "subject", "document_type", "document_name", "read", "creation", "from_user", "link"],
		order_by="creation desc", limit=NOTES_MAX,
	)
	return {
		"unread": frappe.db.count("Notification Log", {**f, "read": 0}),
		"rows": [
			{
				"name": r.name, "text": _text(r.subject) or _("A notification"), "read": bool(r.read), "when": str(r.creation),
				"from": frappe.utils.get_fullname(r.from_user) if r.from_user and r.from_user != user else None,
				**(doc_link(r.document_type, r.document_name) or ({"url": r.link} if r.link else {})),
			}
			for r in rows
		],
	}


@frappe.whitelist()
def todo() -> dict:
	user = frappe.session.user
	items = _ours(user)
	try:
		items += _rx_home(user)
	except Exception:  # noqa: BLE001 -- Rx Home's badges are extras here
		frappe.log_error(title="RxPharm Plus: Rx Home badges for To do")
	assigned = _assigned(user)
	notes = _notifications(user)
	return {
		"items": items,
		"assigned": assigned,
		"notifications": notes,
		"count": sum(i["count"] for i in items) + assigned["count"] + notes["unread"],
	}


@frappe.whitelist(methods=["POST"])
def task_done(name: str) -> None:
	"""An assignment done (the ToDo closed), the person's own only."""
	t = frappe.get_doc("ToDo", name)
	if t.allocated_to != frappe.session.user:
		frappe.throw(_("That task isn't yours."), frappe.PermissionError)
	t.status = "Closed"
	t.save(ignore_permissions=True)


@frappe.whitelist(methods=["POST"])
def notifications_read(name: str | None = None) -> None:
	"""One notification read, or all of them."""
	from frappe.desk.doctype.notification_log.notification_log import mark_all_as_read, mark_as_read

	mark_as_read(name) if name else mark_all_as_read()


# ---- search -------------------------------------------------------------------------------------
@frappe.whitelist()
def rx_home() -> list[dict]:
	"""Rx Home's tiles this person sees, for search: what rx_ui doesn't already have. A tile
	rx_ui took over (it points at /rx/...) and the ones brought over as links are left out:
	search finds those among the actions."""
	if "rx_setup" not in frappe.get_installed_apps():
		return []
	from rx_setup.ui_api.home_page import visible

	from rx_ui.api.boot import LINKS, _href
	from rx_ui.api.boot import actions as boot_actions

	routes, here = _tile_routes(), _Here(frappe.session.user)
	labels = {(a.get("label") or "").lower() for a in boot_actions()}
	out = []
	for t in visible(frappe.session.user):
		if t["key"] in LINKS:
			continue
		href = _href(t)
		if not href or href.startswith("/rx/"):
			continue
		if got := here.route(t["key"], routes):
			# a screen here: found among the actions; under the tile's name too when it differs
			if _(t["label"]).lower() not in labels:
				out.append({"key": f"home/{t['key']}", "label": _(t["label"]), "section": t.get("section"), "icon": t.get("icon"), "to": got[1]})
			continue
		out.append(
			{
				"key": f"home/{t['key']}",
				"label": _(t["label"]),
				"section": t.get("section"),
				"icon": t.get("icon"),
				"url": href,
				"new_tab": bool(t.get("new_tab")),
				"desk": not t.get("new_tab"),
			}
		)
	return out
