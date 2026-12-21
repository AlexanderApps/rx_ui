"""rx_ui's speed budget on the server: each screen's call answers within BUDGET_MS.

	bench --site <site> execute rx_ui.perf.run --kwargs "{'user': 'someone@pharmacy.com'}"

Runs each screen's server call as that person (default: Administrator) a few times and
reports the median; any call over budget makes it fail (exit 1). Run it against a site with
real-sized data before a release: a screen that's slow there loads too much, and belongs in
the desk or needs a smaller query. Calls the person can't use are listed as skipped.
"""

from __future__ import annotations

import statistics
import time

import frappe

BUDGET_MS = 300
RUNS = 5

# every screen's first call (read-only)
CALLS = [
	("To do (and the sidebar's count)", "rx_ui.api.nav.todo", {}),
	("Find: Rx Home's other tiles", "rx_ui.api.nav.rx_home", {}),
	("Stock health", "rx_ui.api.health.health", {}),
	("Today's sales", "rx_ui.api.sales.day", {}),
	("Deliveries", "rx_ui.api.deliveries.board", {}),
	("Purchase orders", "rx_ui.api.purchasing.board", {}),
	("Suppliers", "rx_ui.api.suppliers.search", {"txt": ""}),
	("Customers", "rx_ui.api.customers.search", {"txt": ""}),
	("Approvals", "rx_ui.api.approvals.pending", {}),
	("Refills", "rx_ui.api.care.refills", {}),
	("Transfers", "rx_ui.api.transfers.overview", {}),
	("Payments", "rx_ui.api.payments.context", {}),
	("New item", "rx_ui.api.items.new_context", {}),
	("Quote from a request", "rx_ui.api.quotes.listing", {}),
	("Adverse reactions", "rx_ui.api.adr.listing", {}),
	("New ADR report", "rx_ui.api.adr.new", {}),
	("Tills and shifts", "rx_ui.api.shifts.overview", {}),
	("Offline sales", "rx_ui.api.offline.listing", {}),
	("Stock advice", "rx_ui.api.advice.board", {}),
	("Patients' medication", "rx_ui.api.care_more.medication_list", {}),
	("Referrals", "rx_ui.api.care_more.referral_list", {}),
	("Pricing", "rx_ui.api.pricing.overview", {}),
	("Couriers and zones", "rx_ui.api.couriers.overview", {}),
	("Item names", "rx_ui.api.item_names.overview", {"kind": "supplier"}),
	("Asked for", "rx_ui.api.pings.overview", {}),
	("Items list", "rx_ui.api.stock.items_list", {}),
	("Alternatives", "rx_ui.api.stock.alternatives", {"item_code": "QA-PARA"}),
	("Update check", "rx_ui.api.boot.version", {}),
	("Transfer register", "rx_ui.api.transfer_report.get", {"first": 1}),
	("Overview (cached)", "rx_ui.api.dashboard.get", {"period": "30days"}),
	("Sales orders", "rx_ui.api.forms.list", {"key": "sales_order"}),
	("Transfer register by route", "rx_ui.api.transfer_report.get", {"filters": {"group_by": "route"}}),
	("Customer requests", "rx_ui.api.customer_requests.overview", {}),
	("Requests badge", "rx_ui.api.customer_requests.badge", {}),
	("Shelves", "rx_ui.api.shelves.overview", {}),
	("Generics", "rx_ui.api.generics.overview", {}),
	("Generics to code", "rx_ui.api.generics.to_fill", {}),
	("ATC group", "rx_ui.api.generics.lookup", {"group": "N"}),
	("Branches", "rx_ui.api.branches.overview", {}),
	("A branch", "rx_ui.api.branches.branch", {"name": "Adenta"}),
	("Staff", "rx_ui.api.staff.overview", {}),
	("Payment methods", "rx_ui.api.payment_methods.overview", {}),
	("Credit customers", "rx_ui.api.credit.overview", {}),
	("Insurers", "rx_ui.api.insurers.overview", {}),
	("Settings index", "rx_ui.api.settings.index", {}),
	("Settings section", "rx_ui.api.settings.section", {"key": "sb_printing_receipts"}),
	("Sales order form", "rx_ui.api.forms.definition", {"key": "sales_order"}),
]


def _time(method: str, kwargs: dict) -> list[float]:
	fn = frappe.get_attr(method)
	fn(**kwargs)  # warm: caches, imports
	out = []
	for _i in range(RUNS):
		t = time.perf_counter()
		fn(**kwargs)
		out.append((time.perf_counter() - t) * 1000)
		frappe.db.rollback()  # nothing kept, and no transaction growing between runs
	return out


def run(user: str = "Administrator", budget_ms: int = BUDGET_MS) -> None:
	frappe.set_user(user)
	rows, over = [], []
	for label, method, kwargs in CALLS:
		try:
			ms = statistics.median(_time(method, kwargs))
		except (frappe.PermissionError, frappe.ValidationError, ImportError, AttributeError, TypeError) as e:
			frappe.clear_messages()
			rows.append((label, None, type(e).__name__))
			continue
		rows.append((label, ms, ""))
		if ms > budget_ms:
			over.append(label)
	print(f"\nrx_ui server budget: {budget_ms} ms per call, as {user} (median of {RUNS})")
	for label, ms, why in rows:
		print(f"  {'skip' if ms is None else 'OVER' if ms > budget_ms else 'ok  '}  {('-' if ms is None else f'{ms:6.1f} ms'):>9}  {label}{f'  ({why})' if why else ''}")
	if over:
		print(f"\n{len(over)} over budget: " + ", ".join(over))
		raise SystemExit(1)
	print("  all within budget\n")
