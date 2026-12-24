"""Workspaces: the screens grouped by the work they're for, so the sidebar (and Home, and the
phone's Home) shows one kind of work at a time. Search, Home, To do and the pinned screens
are in every workspace; the sidebar shows a workspace's first few screens (TOP) and the rest
under More.

  sell     the counter: sales, customers, orders, deliveries, quotes, money in
  care     patients: refills due, vitals, their medication, referrals, ADR reports
  stock    looking items up, receiving, transfers, counts, stock health and advice, items
  buy      orders, deliveries from suppliers, supplier invoices, suppliers, paying them
  manage   tills and shifts, offline sales, approvals, expenses, money in and out
  reports  the Overview, every report (each its own screen), the register-like screens

A screen's workspace comes from its section (SECTIONS); a few belong to two (ALSO). The
person sees only workspaces with screens they may use. Which one they're in is kept as a
user default (it follows them between devices); a new person starts in the one their roles
point to (START).
"""

from __future__ import annotations

import frappe
from frappe import _

KEY = "rx_ui_workspace"
# the screens a workspace shows first in the sidebar, in this order (at most TOP_COUNT of the
# ones the person may use); the rest go under More. Chosen here, not by use, so they stay put.
TOP = {
	"sell": ["sales", "f/sales_order", "deliveries", "requests", "pay-in"],
	"care": ["refills", "medication", "vitals", "referrals", "adr"],
	"stock": ["transfers", "receive", "count", "advice", "stock-health"],
	"buy": ["purchase-orders", "receive", "suppliers", "pings", "pay-out"],
	"manage": ["approvals", "staff", "pricing", "shifts", "settings"],
	"reports": ["dashboard", "reports"],
}
TOP_COUNT = 5
# the sidebar never shows more than this many of a workspace's screens: one with something
# waiting, or the one open, takes the place of the last of TOP (AppSidebar.vue)
MAX_SHOWN = 6
WORKSPACES = [
	{"key": "sell", "label": "Sell", "icon": "shopping-cart"},
	{"key": "care", "label": "Care", "icon": "heart-pulse"},
	{"key": "stock", "label": "Stock", "icon": "package"},
	{"key": "buy", "label": "Buy", "icon": "truck"},
	{"key": "manage", "label": "Manage", "icon": "briefcase"},
	{"key": "reports", "label": "Reports", "icon": "chart-column"},
]
SECTIONS = {"Sell": "sell", "Care": "care", "Stock": "stock", "Items": "stock", "Buy": "buy", "Manage": "manage", "Accounts": "manage", "Reports": "reports"}
# screens two kinds of people use
ALSO = {
	"receive": ["stock"],
	"pay-in": ["sell"],
	"customers": ["care"],
	"pay-out": ["buy"],
	"credit": ["manage"],
	"insurers": ["sell"],
	"pings": ["buy"],
	"rxpharmily": ["buy", "sell"],
	"transfer-register": ["reports"],
	"payments-by-method": ["sell"],  # cashiers reconcile their till too
	"transfer-funds": ["sell"],
	"cheques": ["sell"],
	"returns": ["buy"],  # supplier returns too
}
# a new person's first workspace: the first rule their roles match (and that they have)
START = [
	({"System Manager", "Rx Setup Manager", "Accounts Manager", "Sales Manager"}, "manage"),
	({"Rx Care Pharmacist", "POSNext Cashier", "Rx Care Recorder", "Sales User"}, "sell"),
	({"Purchase Manager", "Purchase User"}, "buy"),
	({"Stock Manager", "Stock User", "Rx Stock Counter"}, "stock"),
]
KEYS = [w["key"] for w in WORKSPACES]


def spaces_of(action: dict) -> list[str]:
	"""The workspaces a screen is in; apps (links to other apps) are in none."""
	if action.get("url") or str(action.get("key", "")).startswith("link/"):
		return []
	first = SECTIONS.get(action.get("section") or "", "manage")
	return list(dict.fromkeys([first, *ALSO.get(action["key"], [])]))


def available(actions: list[dict]) -> list[dict]:
	"""The workspaces with at least one of these screens, in order."""
	have = {s for a in actions for s in a.get("spaces") or []}
	return [{**w, "label": _(w["label"]), "top": TOP.get(w["key"], [])} for w in WORKSPACES if w["key"] in have]


def start(user: str, keys: list[str]) -> str | None:
	if not keys:
		return None
	roles = set(frappe.get_roles(user))
	for need, key in START:
		if roles & need and key in keys:
			return key
	return keys[0]


def current(user: str, keys: list[str]) -> str | None:
	"""The person's workspace: the one they were last in, if they still have it."""
	saved = frappe.defaults.get_user_default(KEY, user=user)
	return saved if saved in keys else start(user, keys)


@frappe.whitelist(methods=["POST"])
def set_workspace(workspace: str) -> str:
	if workspace not in KEYS:
		frappe.throw(_("No workspace {0}").format(workspace))
	frappe.defaults.set_user_default(KEY, workspace)
	return workspace
