"""Overview (/rx/dashboard): the business at a glance, drawn with frappe-ui's charts.

The cards are Rx Home's dashboard (rx_setup.home.dashboard): the same figures, the same
who-sees-what (their own, their branches', every branch) and its 60-second cache; Rx Setup
Settings → Rx Home → Dashboard switches cards on and off for both. Added here: the busy
hours heatmap (rx_setup.home.widgets.busy_hours, at the Sales card's scope).
"""

from __future__ import annotations

import frappe


def can_use(user: str | None = None) -> bool:
	"""Boot check: rx_setup's dashboard is on and the person has a card on it."""
	try:
		from rx_setup.ui_api.dashboard import has_any
	except ImportError:
		return False
	return has_any(user)


@frappe.whitelist()
def get(period: str | None = None, fresh: int = 0) -> dict:
	if not can_use():
		frappe.throw(frappe._("Not permitted"), frappe.PermissionError)
	from rx_setup.ui_api import dashboard as D
	from rx_setup.ui_api import widgets as W

	out = D.get_dashboard(period, fresh)
	if not out.get("enabled"):
		return out
	# the busy hours, where the person sees sales: at the Sales card's scope
	sales = next((w for s in out["sections"] for w in s["widgets"] if w["key"] == "sales"), None)
	out["busy_hours"] = None
	if sales:
		try:
			ctx = D.context(frappe.session.user, sales["scope"], out["period"], {})
			out["busy_hours"] = W.busy_hours(ctx)
		except Exception:  # noqa: BLE001 -- one chart missing, never the page
			frappe.log_error(title="RxPharm Plus: dashboard busy hours")
	out["period_labels"] = D.PERIOD_LABELS
	return out
