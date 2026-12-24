"""RxPharmily (/rx/rxpharmily), on rx_pharmily: the pharmacy marketplace.

Shown only when rx_pharmily is installed, switched on in Rx Setup Settings → Features
(rx_setup.ui_api.features) and connected (RxPharmily Settings, on the desk), to those
rx_pharmily lets do something there (rx_pharmily.ui_api.state: answer MediScope requests,
ask, RxRFQs). The page calls rx_pharmily.ui_api's endpoints; they check again. Asking is
also offered from Asked for and a Customer Request (boot's can.mediscope_ask).
"""

from __future__ import annotations

import frappe
from frappe.utils import cint

APP = "rx_pharmily"


def switched_on() -> bool:
	if APP not in frappe.get_installed_apps():
		return False
	from rx_setup.ui_api.features import enabled

	return bool(enabled(APP))


def _state() -> dict | None:
	if not switched_on():
		return None
	try:
		from rx_pharmily.ui_api import state

		return state()
	except Exception:  # noqa: BLE001 -- RxPharmily's settings unreadable: hide the screen, never break boot
		frappe.log_error(title="RxPharm Plus: RxPharmily state")
		return None


def can_use(user: str | None = None) -> bool:
	s = _state()
	return bool(s and s.get("show"))


def can_ask(user: str | None = None) -> bool:
	"""Ask on MediScope from Asked for and a Customer Request."""
	s = _state()
	return bool(s and s.get("ask"))


def badge(user: str | None = None) -> int:
	"""MediScope requests you have stock for and haven't answered (as of rx_pharmily's last
	hourly look), and your own open requests with answers to look at."""
	s = _state()
	if not s or not s.get("show"):
		return 0
	return cint(s.get("fillable")) + cint(s.get("answered"))
