"""What the /rx app needs at start.

Each screen is an ACTION: a key (the route under /rx), a label, and a check saying who
may use it. Add a screen: add it here, its page in frontend/src/pages, its API module.
NOT_IN_SIDEBAR: screens kept out of the sidebar (still in Find an action, Home, the phone's
Start sheet, and the sidebar if the person pins it), each reached from another screen too.
An action's `home`: the Rx Home card key(s) it answers to here (To do, badges: rx_ui.api.nav).
Rx Home itself keeps its own cards, pointing at the desk: rx_ui adds or replaces none.
"""

from __future__ import annotations

import frappe
from frappe import _

# screens kept out of the sidebar, and where else they're reached from
NOT_IN_SIDEBAR = {
	"new-item": "Items list",
	"couriers": "Deliveries",
	"transfer-register": "Transfers",
	"f/material_request": "Transfers, Item lookup, Stock advice",
	"offline": "Tills and shifts (tab)",
	"cheques": "Receive payment",
	# set up once: Settings → Set up (and the Items list for the item ones)
	"branches": "Settings",
	"payment-methods": "Settings",
	"insurers": "Settings",
	"generics": "Settings, Items list",
	"shelves": "Settings, Items list",
	"item-names": "Settings, Items list",
	"bundles": "Settings, Items list",
	"lists": "Settings",
	"batches": "Items list, Item lookup, Stock health",
	"supplier-return": "Suppliers, Batches, Write off",
}
# a hidden screen's count shows on the screen it's reached from
BADGE_HOST = {"offline": "shifts", "cheques": "pay-in"}
# Screens switched off: still being built, or not wanted yet. Put "disabled": True on the
# action (or disabled = True on a simple form's Definition) and it isn't offered anywhere —
# sidebar, Home, search, Set up, the links on other screens — and its address goes Home.
# Its code and endpoints stay. A developer's site sees them all with rx_ui_show_disabled: 1
# in site_config.json.

ACTIONS = [
	{
		"key": "dashboard",
		"label": "Overview",
		"description": "The business at a glance: sales, margin, payments, stock, what's owed",
		"icon": "layout-dashboard",
		"section": "Reports",
		"check": "rx_ui.api.dashboard.can_use",
	},
	{
		"key": "reports",
		"label": "All reports",
		"description": "The desk's reports with figures, charts and tables, by section",
		"icon": "chart-column",
		"section": "Reports",
		"check": "rx_ui.api.reports.can_use",
	},
	{
		"key": "sales",
		"label": "Today's sales",
		"description": "Takings, tills, top items and returns for the day",
		"icon": "receipt",
		"section": "Sell",
		"check": "rx_ui.api.sales.can_use",
		"home": {"key": "todays_sales", "section": "Sell", "label": "Today's sales", "order": 30},
	},
	{
		"key": "purchase-orders",
		"label": "Purchase orders",
		"description": "What to order, new orders, and orders on their way",
		"icon": "file-plus",
		"section": "Buy",
		"check": "rx_ui.api.purchasing.can_use",
		"badge": "rx_ui.api.purchasing.badge",
		"tone": "red",
		"home": [
			{"key": "new_purchase_order", "section": "Buy", "label": "New purchase order", "order": 32, "query": "?new=1"},
			{"key": "orders_to_receive", "section": "Buy", "label": "Orders to receive", "order": 34, "query": "?tab=orders"},
		],
	},
	{
		"key": "new-item",
		"label": "New item",
		"description": "Add an item: name, group, generic, unit, price",
		"icon": "package-plus",
		"section": "Items",
		"check": "rx_ui.api.items.can_create",
		"home": {"key": "new_item", "section": "Items", "label": "New item", "order": 80},
	},
	{
		"key": "bundles",
		"label": "Product bundles",
		"description": "Items sold together as one: kits and packs",
		"icon": "boxes",
		"section": "Items",
		"check": "rx_ui.api.bundles.can_use",
	},
	{
		"key": "suppliers",
		"label": "Suppliers",
		"description": "What we owe, open orders, deliveries and their prices",
		"icon": "factory",
		"section": "Buy",
		"check": "rx_ui.api.suppliers.can_use",
		"home": {"key": "suppliers", "section": "Buy", "label": "Suppliers", "order": 43},
	},
	{
		"key": "item-names",
		"label": "Item names",
		"description": "How suppliers and customers name our items on invoices and requests",
		"icon": "tags",
		"section": "Buy",
		"check": "rx_ui.api.item_names.can_use",
		"disabled": True,  # the supplier wording is learnt from imports; no need to show it yet
	},
	{
		"key": "deliveries",
		"label": "Deliveries",
		"description": "Send orders out with a courier, record what happened",
		"icon": "truck",
		"section": "Sell",
		"check": "rx_ui.api.deliveries.can_use",
		"badge": "rx_ui.api.deliveries.badge",
		"tone": "amber",
		"home": {"key": "deliveries", "section": "Sell", "label": "Deliveries", "order": 128, "badge": "rx_delivery.ui_api.deliveries_badge"},
	},
	{
		"key": "requests",
		"label": "Customer requests",
		"description": "Products promised to customers: followed until given",
		"icon": "clipboard-list",
		"section": "Sell",
		"check": "rx_ui.api.customer_requests.can_use",
		"badge": "rx_ui.api.customer_requests.badge",
		"tone": "amber",
	},
	{
		"key": "pings",
		"label": "Asked for",
		"description": "What customers asked for, in stock or not",
		"icon": "message-circle-question",
		"section": "Stock",
		"check": "rx_ui.api.pings.can_use",
	},
	{
		"key": "couriers",
		"label": "Couriers and zones",
		"description": "Who delivers, where, for how much; delivery settings",
		"icon": "bike",
		"section": "Sell",
		"check": "rx_ui.api.couriers.can_use",
	},
	{
		"key": "refills",
		"label": "Refills due",
		"description": "Patients whose medication is due: call, sell at the till, vitals",
		"icon": "pill",
		"section": "Care",
		"check": "rx_ui.api.care.can_refills",
		"badge": "rx_ui.api.care.refills_badge",
		"tone": "red",
		"home": {"key": "refills_due", "section": "Sell", "label": "Refills due", "order": 36, "badge": "rx_care.ui_api.refills_badge"},
	},
	{
		"key": "vitals",
		"label": "Record vitals",
		"description": "Blood pressure, sugar and other tests for a patient",
		"icon": "activity",
		"section": "Care",
		"check": "rx_ui.api.care.can_vitals",
		"home": {"key": "record_vitals", "section": "Sell", "label": "Record vitals", "order": 35},
	},
	{
		"key": "rxpharmily",
		"label": "RxPharmily",
		"description": "The pharmacy marketplace: MediScope, RxRFQs to quote, awards won",
		"icon": "store",
		"section": "Stock",
		"check": "rx_ui.api.rxpharmily.can_use",
		"badge": "rx_ui.api.rxpharmily.badge",
		"tone": "blue",
		"home": {"key": "mediscope", "section": "Stock", "label": "MediScope requests", "order": 140, "badge": "rx_pharmily.ui_api.mediscope_badge"},
	},
	{
		"key": "quotes",
		"label": "Quote from a request",
		"description": "A customer's LPO, tender or list, read into a quotation",
		"icon": "file-check",
		"section": "Sell",
		"check": "rx_ui.api.quotes.can_use",
		"badge": "rx_ui.api.quotes.badge",
		"tone": "amber",
		"home": {"key": "quotation_import", "section": "Sell", "label": "Quote from a request", "order": 123},
	},
	{
		"key": "wecare",
		"label": "WeCare",
		"description": "Follow patients up on their medicines: reviews, adherence, courses until they recover",
		"icon": "heart-handshake",
		"section": "Care",
		"check": "rx_ui.api.wecare.can_use",
		"badge": "rx_ui.api.wecare.badge",
		"tone": "red",
		"home": {"key": "wecare", "section": "Sell", "label": "WeCare", "order": 38, "badge": "rx_care.ui_api.wecare_badge"},
	},
	{
		"key": "adr",
		"label": "Adverse reactions",
		"description": "Report a reaction or product problem to the FDA (Blue Form)",
		"icon": "shield-alert",
		"section": "Care",
		"check": "rx_ui.api.adr.can_use",
		"badge": "rx_ui.api.adr.badge",
		"tone": "red",
		"home": {"key": "adr_reports", "section": "Sell", "label": "ADR reports", "order": 39, "badge": "rx_care.ui_api.adr_badge"},
	},
	{
		"key": "advice",
		"label": "Stock advice",
		"description": "Move stock between branches, batches at risk of expiry",
		"icon": "lightbulb",
		"section": "Stock",
		"check": "rx_ui.api.advice.can_use",
		"badge": "rx_ui.api.advice.badge",
		"tone": "red",
		"home": [
			{"key": "stock_advice", "section": "Stock", "label": "Stock advice", "order": 42, "badge": "rx_stock.ui_api.badge_open"},
			{"key": "expiry_risk", "section": "Stock", "label": "At risk of expiry", "order": 46, "badge": "rx_stock.ui_api.badge_expiry", "query": "?tab=expiry"},
		],
	},
	{
		"key": "shifts",
		"label": "Tills and shifts",
		"description": "Tills open now and closings: short, over or balanced",
		"icon": "clock",
		"section": "Manage",
		"check": "rx_ui.api.shifts.can_use",
		"badge": "rx_ui.api.shifts.badge",
		"tone": "amber",
		"home": {"key": "shift_closings", "section": "Manage", "label": "Shift closings", "order": 110, "badge": "rx_setup.ui_api.badges.open_shifts"},
	},
	{
		"key": "offline",
		"label": "Offline sales",
		"description": "Sales a till made offline that didn't save, or saved with another batch",
		"icon": "wifi-off",
		"section": "Manage",
		"check": "rx_ui.api.offline.can_use",
		"badge": "rx_ui.api.offline.badge",
		"tone": "red",
		"home": {"key": "offline_sales", "section": "Manage", "label": "Offline sales", "order": 112, "badge": "rx_setup.ui_api.pos_offline.home_badge"},
	},
	{
		"key": "medication",
		"label": "Patients' medication",
		"description": "Who takes what long-term: start, change, pause or stop a medicine",
		"icon": "pill-bottle",
		"section": "Care",
		"check": "rx_ui.api.care_more.can_medication",
	},
	{
		"key": "referrals",
		"label": "Referrals",
		"description": "Refer a patient to a facility or doctor, with their record",
		"icon": "send",
		"section": "Care",
		"check": "rx_ui.api.care_more.can_refer",
	},
	{
		"key": "pricing",
		"label": "Pricing",
		"description": "Prices from cost: markups, price rules, price lists",
		"icon": "tag",
		"section": "Manage",
		"check": "rx_ui.api.pricing.can_use",
		"home": {"key": "pricing", "section": "Manage", "label": "Pricing", "order": 125},
	},
	{
		"key": "batches",
		"label": "Batches",
		"description": "Batches here, expiring and expired; their stock, dates and movements",
		"icon": "layers",
		"section": "Stock",
		"check": "rx_ui.api.batches.can_use",
	},
	{
		"key": "returns",
		"label": "Returns",
		"description": "Returns from customers and to suppliers: credit notes, goods returns, debit notes",
		"icon": "undo-2",
		"section": "Sell",
		"check": "rx_ui.api.return_notes.can_use",
	},
	{
		"key": "stock-in",
		"label": "Stock in & repack",
		"description": "Free goods, samples and donations into stock; one item broken into another",
		"icon": "package-plus",
		"section": "Stock",
		"check": "rx_ui.api.stock_in.can_use",
	},
	{
		"key": "supplier-return",
		"label": "Return to supplier",
		"description": "Expired, damaged or recalled stock back to the supplier it came from",
		"icon": "package-minus",
		"section": "Stock",
		"check": "rx_ui.api.supplier_returns.can_use",
	},
	{
		"key": "lists",
		"label": "Groups and brands",
		"description": "Item, customer and supplier groups; brands and manufacturers",
		"icon": "folder-tree",
		"section": "Items",
		"check": "rx_ui.api.masters.can_use",
	},
	{
		"key": "generics",
		"label": "Generics and ATC",
		"description": "Active ingredients, strengths and WHO ATC codes",
		"icon": "pill",
		"section": "Items",
		"check": "rx_ui.api.generics.can_use",
	},
	{
		"key": "shelves",
		"label": "Shelves and areas",
		"description": "Shelf locations, items not on a shelf, logistic areas",
		"icon": "layout-grid",
		"section": "Stock",
		"check": "rx_ui.api.shelves.can_use",
	},
	{
		"key": "branches",
		"label": "Branches",
		"description": "Shops, stores and their tills",
		"icon": "store",
		"section": "Manage",
		"check": "rx_ui.api.branches.can_use",
	},
	{
		"key": "staff",
		"label": "Staff",
		"description": "Who works here: roles, branches, sign-in",
		"icon": "users",
		"section": "Manage",
		"check": "rx_ui.api.staff.can_use",
	},
	{
		"key": "credit",
		"label": "Credit customers",
		"description": "Who buys on account, their limits, what they owe",
		"icon": "credit-card",
		"section": "Sell",
		"check": "rx_ui.api.credit.can_use",
	},
	{
		"key": "insurers",
		"label": "Insurers",
		"description": "NHIS and private insurers: prices, co-pay, members",
		"icon": "shield-plus",
		"section": "Manage",
		"check": "rx_ui.api.insurers.can_use",
	},
	{
		"key": "payment-methods",
		"label": "Payment methods",
		"description": "The ways to pay at the till, their accounts and balances",
		"icon": "wallet",
		"section": "Manage",
		"check": "rx_ui.api.payment_methods.can_use",
	},
	{
		"key": "settings",
		"label": "Settings",
		"description": "The till, receipts, items, credit, taxes: what the pharmacy sets for itself",
		"icon": "settings-2",
		"section": "Manage",
		"check": "rx_ui.api.settings.can_use",
	},
	{
		"key": "approvals",
		"label": "Approvals",
		"description": "Purchase and sales orders waiting for your approval",
		"icon": "badge-check",
		"section": "Manage",
		"check": "rx_ui.api.approvals.can_use",
		"badge": "rx_ui.api.boot.approvals_badge",
		"tone": "orange",
		# Rx Home's two approval cards answer to this screen here (each for its own approvers, with its badge)
		"home": [
			{"key": "approve_orders", "section": "Buy", "label": "Orders to approve", "order": 33, "query": "?type=po",
			 "check": "rx_ui.api.approvals.po_can_use", "badge": "rx_setup.ui_api.purchasing.pending_approval"},
			{"key": "approve_sales_orders", "section": "Sell", "label": "Sales orders to approve", "order": 126, "query": "?type=so",
			 "check": "rx_ui.api.approvals.so_can_use", "badge": "rx_setup.ui_api.selling.pending_approval"},
		],
	},
	{
		"key": "pay-in",
		"label": "Receive payment",
		"description": "A customer pays what they owe",
		"icon": "hand-coins",
		"section": "Accounts",
		"check": "rx_ui.api.payments.can_use",
		"home": {"key": "receive_payment", "section": "Accounts", "order": 100},
	},
	{
		"key": "pay-out",
		"label": "Pay a supplier",
		"description": "Pay supplier invoices, oldest first",
		"icon": "banknote",
		"section": "Accounts",
		"check": "rx_ui.api.payments.can_use",
		"home": {"key": "pay_supplier", "section": "Accounts", "order": 101},
	},
	{
		"key": "transfer-funds",
		"label": "Transfer funds",
		"description": "Move money between your own accounts: bank the day's cash or MoMo",
		"icon": "landmark",
		"section": "Accounts",
		"check": "rx_ui.api.funds.can_use",
		"home": {"key": "transfer_funds", "section": "Accounts", "order": 103},
	},
	{
		"key": "cheques",
		"label": "Cheques",
		"description": "Customers' cheques: bank them, see them clear, record bounced ones",
		"icon": "receipt",
		"section": "Accounts",
		"check": "rx_ui.api.cheques.can_use",
		"badge": "rx_ui.api.cheques.badge",
		"home": {"key": "cheques", "section": "Accounts", "order": 104, "badge": "rx_ui.api.cheques.home_badge"},
	},
	{
		"key": "payments-by-method",
		"label": "Payments by method",
		"description": "One way to pay at a branch over some days, to print and reconcile",
		"icon": "list-checks",
		"section": "Accounts",
		"check": "rx_ui.api.payment_report.can_use",
		"home": {"key": "payments_by_method", "section": "Accounts", "order": 102},
	},
	{
		"key": "customers",
		"label": "Customers",
		"description": "Find a customer: balance, recent sales, medication; returns to their account",
		"icon": "users",
		"section": "Sell",
		"check": "rx_ui.api.customers.can_customers",
	},
	{
		"key": "invoice-imports",
		"label": "Import supplier invoice",
		"description": "Their PDF, photo or spreadsheet read into the order and delivery, batches and expiry",
		"icon": "file-input",
		"section": "Buy",
		"check": "rx_ui.api.invoice_imports.can_use",
		"badge": "rx_ui.api.invoice_imports.badge",
		"tone": "amber",
	},
	{
		"key": "receive",
		"label": "Receive purchase",
		"description": "Goods bought from a supplier into stock, with batches and expiry",
		"icon": "truck",
		"section": "Buy",
		"check": "rx_ui.api.receive.can_use",
		# Rx Home's "Receive purchase" card answers to this screen here (rx_setup home/tiles.py)
		"home": {"key": "receive_stock", "section": "Buy", "label": "Receive purchase", "order": 40},
	},
	{
		"key": "transfers",
		"label": "Transfers",
		"description": "Send stock to other branches, receive what's on its way",
		"icon": "arrow-left-right",
		"section": "Stock",
		"check": "rx_ui.api.transfers.can_use",
		"badge": "rx_ui.api.boot.transfer_badge",
		"tone": "orange",
	},
	{
		"key": "pick-lists",
		"label": "Pick lists",
		"description": "What to take from the shelves for orders and transfers: picked, confirmed",
		"icon": "list-checks",
		"section": "Stock",
		"check": "rx_ui.api.pick_lists.can_use",
		"badge": "rx_ui.api.pick_lists.badge",
		"tone": "orange",
	},
	{
		"key": "transfer-register",
		"label": "Transfer register",
		"description": "Every transfer from the request to what arrived: fill rate, days, damage and loss",
		"icon": "chart-column",
		"section": "Stock",
		"check": "rx_ui.api.transfer_report.can_use",
	},
	{
		"key": "lookup",
		"label": "Item lookup",
		"description": "Scan or search: price, stock by batch, where it is",
		"icon": "scan-search",
		"section": "Stock",
		"check": "rx_ui.api.stock.can_lookup",
	},
	{
		"key": "count",
		"label": "Stock count",
		"description": "Count the shelves for an open count",
		"icon": "clipboard-check",
		"section": "Stock",
		"check": "rx_ui.api.stock.can_count",
		"badge": "rx_ui.api.boot.count_badge",
		"tone": "blue",
	},
	{
		"key": "stock-health",
		"label": "Stock health",
		"description": "Running low, expiring and not moving, at your branch",
		"icon": "heart-pulse",
		"section": "Stock",
		"check": "rx_ui.api.health.can_use",
		"badge": "rx_ui.api.health.badge",
		"tone": "red",
		"home": {"key": "stock_health", "section": "Stock", "label": "Stock health", "order": 41, "badge": "rx_ui.api.health.home_badge"},
	},
	{
		"key": "adjust",
		"label": "Adjust stock",
		"description": "Correct a few items, or load opening stock: a manager posts it",
		"icon": "sliders-horizontal",
		"section": "Stock",
		"check": "rx_ui.api.adjustments.can_use",
		"badge": "rx_ui.api.adjustments.badge",
		"tone": "orange",
	},
	{
		"key": "write-off",
		"label": "Write off",
		"description": "Expired or damaged stock off the shelves",
		"icon": "archive-x",
		"section": "Stock",
		"check": "rx_ui.api.stock.can_write_off",
		"badge": "rx_ui.api.boot.expired_badge",
		"tone": "red",
	},
]


# Rx Home tiles shown here too, as links (they open where Rx Home opens them). Rx Home
# decides who sees each (roles, apps, Rx Setup Settings), so this list only picks which.
# Add a tile's key to bring it over; a description and section here are optional.
LINKS = {
	"pos": {"description": "Sell at the till (opens in a new tab)"},
	"rxlabel": {"description": "Print dispensing labels (opens in a new tab)"},
}


def _href(t: dict) -> str | None:
	"""Where an Rx Home tile goes, by its kind."""
	from urllib.parse import quote

	kind, target = t.get("kind"), t.get("target") or ""
	slug = lambda dt: quote(frappe.scrub(dt).replace("_", "-"))  # noqa: E731
	if kind == "url":
		return target
	if kind == "route":
		return f"/app/{target}"
	if kind == "new":
		return f"/app/{slug(target)}/new"
	if kind == "list":
		return f"/app/{slug(target)}"
	if kind == "report":
		return f"/app/query-report/{quote(target)}"
	return None


def links(user: str | None = None) -> list[dict]:
	"""LINKS that Rx Home shows this person, in Rx Home's order."""
	if "rx_setup" not in frappe.get_installed_apps():
		return []
	try:
		from rx_setup.ui_api.home_page import visible

		tiles = visible(user or frappe.session.user)
	except Exception:  # noqa: BLE001 -- links are extras, never stop the app loading
		frappe.log_error(title="RxPharm Plus: Rx Home links")
		return []
	out = []
	for t in tiles:
		extra = LINKS.get(t["key"])
		href = _href(t) if extra is not None else None
		if not href:
			continue
		out.append(
			{
				"key": f"link/{t['key']}",
				"label": _(t["label"]),
				"description": _(extra.get("description") or ""),
				"icon": t.get("icon"),
				"section": extra.get("section") or t["section"],
				"url": href,
				"new_tab": bool(t.get("new_tab")),
			}
		)
	return out


def show_disabled() -> bool:
	return bool(frappe.conf.get("rx_ui_show_disabled"))


def disabled() -> set[str]:
	"""The keys of the screens switched off (nothing when the site shows them all)."""
	from rx_ui.forms import REGISTRY

	if show_disabled():
		return set()
	return {a["key"] for a in ACTIONS if a.get("disabled")} | {f"f/{d.key}" for d in REGISTRY.values() if getattr(d, "disabled", False)}


def _allowed(action: dict, user: str | None = None) -> bool:
	if action.get("disabled") and not show_disabled():
		return False
	try:
		return bool(frappe.get_attr(action["check"])(user))
	except Exception:  # noqa: BLE001 -- one broken check hides its screen, never the app
		frappe.log_error(title=f"RxPharm Plus: check for {action['key']}")
		return False


def actions(user: str | None = None) -> list[dict]:
	"""The hand-built screens, then the simple forms (rx_ui.forms), each if allowed."""
	from rx_ui.forms import REGISTRY

	out = links(user) + [
		{k: a[k] for k in ("key", "icon", "section")}
		| {"label": _(a["label"]), "description": _(a["description"]), "tone": a.get("tone")}
		for a in ACTIONS
		if _allowed(a, user)
	]
	for d in REGISTRY.values():
		if not d.listed or (d.disabled and not show_disabled()):
			continue
		try:
			ok = d.can_use(user)
		except Exception:  # noqa: BLE001
			frappe.log_error(title=f"RxPharm Plus: check for form {d.key}")
			ok = False
		if ok:
			out.append({"key": f"f/{d.key}", "icon": d.icon, "section": d.section, "label": _(d.label), "description": _(d.description)})
	try:  # each report a screen of the Reports workspace
		from rx_ui.api.reports import actions as report_actions

		out += report_actions(user)
	except Exception:  # noqa: BLE001 -- reports are extras, never stop the app loading
		frappe.log_error(title="RxPharm Plus: reports")
	for a in out:
		if a["key"] in NOT_IN_SIDEBAR:
			a["sidebar"] = False
	return out


def _hidden_forms(user: str) -> list[str]:
	"""Simple forms with no action of their own (another screen leads to them) this person
	may open."""
	from rx_ui.forms import REGISTRY

	out = []
	for d in REGISTRY.values():
		if d.listed or (d.disabled and not show_disabled()):
			continue
		try:
			if d.can_use(user):
				out.append(d.key)
		except Exception:  # noqa: BLE001
			frappe.log_error(title=f"RxPharm Plus: check for form {d.key}")
	return out


def build_id() -> str:
	"""What the open page was built from: the built page (rx.html changes with every build)
	and the installed apps' versions (an update without a new build). Cheap: file times and
	module attributes, no database."""
	import hashlib
	import os

	page = os.path.join(frappe.get_app_path("rx_ui"), "www", "rx.html")
	try:
		st = os.stat(page)
		built = f"{st.st_mtime_ns}:{st.st_size}"
	except OSError:
		built = "-"
	versions = []
	for app in frappe.get_installed_apps():
		try:
			versions.append(f"{app}={frappe.get_attr(app + '.__version__')}")
		except Exception:  # noqa: BLE001 -- an app without a version
			versions.append(app)
	return hashlib.sha1(f"{built}|{'|'.join(versions)}".encode()).hexdigest()[:12]


@frappe.whitelist()
def version() -> dict:
	"""For the open page to notice an update (a new build, a migrate) and offer to refresh."""
	return {"build": build_id()}


def boot() -> dict:
	"""For www/rx.py: the signed-in person and the screens they may use."""
	from rx_ui import workspaces as ws

	user = frappe.session.user
	acts = actions(user)
	for a in acts:
		a["spaces"] = ws.spaces_of(a)
	spaces = ws.available(acts)
	return {
		"user": user,
		"build": build_id(),
		"full_name": frappe.utils.get_fullname(user),
		"user_image": frappe.db.get_value("User", user, "user_image"),
		"company": frappe.defaults.get_user_default("Company")
		or frappe.db.get_single_value("Global Defaults", "default_company"),
		"currency": frappe.defaults.get_user_default("Currency")
		or frappe.db.get_single_value("Global Defaults", "default_currency"),
		"theme": theme(),
		"date_format": (frappe.db.get_default("date_format") or "dd-mm-yyyy").upper(),  # dayjs's tokens
		"week_start": (frappe.db.get_single_value("System Settings", "first_day_of_the_week") or "Sunday").lower(),
		"actions": acts,
		"workspaces": spaces,
		"workspace": ws.current(user, [w["key"] for w in spaces]),
		"forms": _hidden_forms(user),
		"sections": ["Sell", "Care", "Buy", "Stock", "Items", "Accounts", "Reports", "Manage"],  # Rx Home's order
		"branch": _branch(),
		"branches": _branch_choices(),
		"pins": _pins(user, acts),
		"todo": _todo_count(),
		"chat": _chat(user),
		"drafts": _drafts(),
		"badges": badges(user),
		"desk": _desk_link(user),
		"compat": _compat(user),
		"can": {
			"customer": bool(frappe.has_permission("Customer", "create")),
			"supplier": bool(frappe.has_permission("Supplier", "create")),
			"mediscope_ask": _mediscope_ask(),
		},
		"home": "/app/rx-home" if "rx_setup" in frappe.get_installed_apps() else "/app",
	}


def _mediscope_ask() -> bool:
	from rx_ui.api.rxpharmily import can_ask

	return can_ask()


def _compat(user: str) -> list[str] | None:
	# System Managers only: apps out of step with this Rx UI (rx_ui.compat); never stops the boot
	try:
		from rx_ui.compat import for_boot

		return for_boot(user)
	except Exception:
		return None


def _desk_link(user: str) -> str | None:
	if frappe.get_cached_value("User", user, "user_type") != "System User":
		return None
	from rx_ui.landing import desk_link

	return desk_link(user)


# the desk's theme (User → Desk Theme) and frappe-ui's names for the same three choices
THEMES = {"Light": "light", "Dark": "dark", "Automatic": "system"}


def theme(user: str | None = None) -> str:
	"""light, dark or system: the person's desk theme, so /rx, the desk and the POS
	(rx_setup.pos_ui.user_theme) look the same."""
	value = frappe.db.get_value("User", user or frappe.session.user, "desk_theme")
	return THEMES.get(value, "light")


@frappe.whitelist(methods=["POST"])
def set_theme(theme: str) -> str:
	"""Save the theme chosen in /rx as the desk theme (light / dark / system)."""
	desk = {v: k for k, v in THEMES.items()}.get(theme)
	if not desk:
		frappe.throw(frappe._("Unknown theme: {0}").format(theme))
	from frappe.core.doctype.user.user import switch_theme

	switch_theme(desk)
	return theme


def transfer_badge(user: str | None = None) -> int:
	from rx_ui.api.transfers import counts

	c = counts()
	return int(c.get("to_send", 0)) + int(c.get("to_approve", 0)) + int(c.get("arriving", 0))


def count_badge(user: str | None = None) -> int:
	from rx_ui.api.stock import open_counts

	return open_counts()


def expired_badge(user: str | None = None) -> int:
	from rx_ui.api.stock import expired_count

	return expired_count()


def approvals_badge(user: str | None = None) -> int:
	from rx_ui.api.approvals import count

	return count(user)


def badges(user: str | None = None) -> dict:
	"""A count beside a screen in the sidebar: what's waiting there for the person."""
	out = {}
	for a in ACTIONS:
		if a.get("badge") and _allowed(a, user):
			try:
				n = frappe.get_attr(a["badge"])(user)
			except Exception:  # noqa: BLE001
				frappe.log_error(title=f"RxPharm Plus: badge for {a['key']}")
				n = 0
			if n:
				out[a["key"]] = n
	for key, host in BADGE_HOST.items():
		if out.get(key):
			out[host] = out.get(host, 0) + out[key]
	return out


def _branch() -> str | None:
	from rx_ui.scope import my_branch

	return my_branch()


def _branch_choices() -> list[str]:
	from rx_ui.api.nav import branch_choices

	return branch_choices()


def _pins(user: str, acts: list[dict]) -> list[str]:
	from rx_ui.api.nav import pins

	return pins([a["key"] for a in acts], user)


def _chat(user: str) -> str | None:
	"""Rx Home's Chat button (rx_setup.home.page.chat_url): Raven, at the person's branch
	channel, when Raven is installed, Chat is on in Rx Setup Settings and they may use it."""
	if "rx_setup" not in frappe.get_installed_apps():
		return None
	try:
		from rx_setup.ui_api.home_page import chat_url

		return chat_url(user)
	except Exception:  # noqa: BLE001 -- the button is an extra
		frappe.log_error(title="RxPharm Plus: chat link")
		return None


def _todo_count() -> int:
	try:
		from rx_ui.api.nav import todo

		return todo()["count"]
	except Exception:  # noqa: BLE001 -- the count never stops the app loading
		frappe.log_error(title="RxPharm Plus: To do count")
		return 0


def _drafts() -> int:
	try:
		from rx_ui.api.drafts import count

		return count()
	except Exception:  # noqa: BLE001 -- the count never stops the app loading
		frappe.log_error(title="RxPharm Plus: drafts count")
		return 0


@frappe.whitelist()
def get_boot() -> dict:
	return boot()
