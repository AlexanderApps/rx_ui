"""What this Rx UI needs from the apps it shows.

Rx UI is a thin screen over the domain apps and reaches them only through each app's ui_api
(tests/test_boundaries.py). A ui_api carries CONTRACT: it goes up when a name rx_ui relies on is
removed or changes shape. So for each app this Rx UI states the oldest version it works with and
the contract it was written against.

- `bench migrate` stops before it changes anything when an app is too old or speaks another
  contract (hooks: before_migrate), with a message saying what to update. In an emergency
  RX_UI_SKIP_COMPAT=1 in the environment lets the migrate through.
- System Managers see the same lines in a bar at the top of /rx (boot["compat"]), in case the
  code was updated without a migrate.

Optional apps (rx_care, rx_delivery, rx_pharmily) are checked only when installed on the site.
"""

import importlib
import os

import frappe
from packaging.version import InvalidVersion, Version

# app: (oldest version, ui_api CONTRACT)
REQUIRED = {
	"rx_setup": ("1.202.0", 1),
	"rx_stock": ("0.57.0", 1),
}
OPTIONAL = {
	"rx_care": ("0.29.0", 1),  # 0.29.0: WeCare: the queue by kind, the follow-up, courses (wecare_*)
	"rx_delivery": ("0.15.1", 1),
	"rx_pharmily": ("0.16.0", 1),  # 0.16.0: its settings in Settings (settings_connection)
}
TITLES = {"rx_setup": "RxPharm Setup", "rx_stock": "Rx Stock", "rx_care": "Rx Care", "rx_delivery": "Rx Delivery", "rx_pharmily": "RxPharmily"}


def _version(app: str) -> str | None:
	try:
		return importlib.import_module(app).__version__
	except Exception:
		return None


def _contract(app: str) -> int | None:
	try:
		return importlib.import_module(f"{app}.ui_api").CONTRACT
	except Exception:
		return None


def _older(have: str, need: str) -> bool:
	try:
		return Version(have) < Version(need)
	except InvalidVersion:
		return True


def problems(installed: list[str] | None = None) -> list[str]:
	"""One plain sentence per app that does not fit this Rx UI; empty when all is well."""
	installed = installed if installed is not None else frappe.get_installed_apps()
	ours = _version("rx_ui")
	out = []
	for app, (need, contract) in {**REQUIRED, **OPTIONAL}.items():
		title = TITLES[app]
		if app not in installed:
			if app in REQUIRED:
				out.append(f"{title} ({app}) is not installed on this site; RxPharm Plus needs it.")
			continue
		have = _version(app)
		if have is None:
			out.append(f"{title} ({app}) is installed on the site but its code is missing from the bench.")
			continue
		if _older(have, need):
			out.append(f"{title} is {have}; RxPharm Plus {ours} needs {need} or newer. Update {app}.")
			continue
		got = _contract(app)
		if got != contract:
			fix = "Update rx_ui." if (got or 0) > contract else f"Update {app}."
			out.append(f"{title}'s ui_api is contract {got}; RxPharm Plus {ours} expects {contract}. {fix}")
	return out


def before_migrate():
	if os.environ.get("RX_UI_SKIP_COMPAT") == "1":
		return
	found = problems()
	if found:
		frappe.throw(
			"RxPharm Plus (rx_ui) cannot be migrated with these apps:\n"
			+ "\n".join(f"  - {p}" for p in found)
			+ "\nUpdate them, then run bench migrate again (RX_UI_SKIP_COMPAT=1 skips this check).",
			title="RxPharm Plus: apps out of step",
		)


def for_boot(user: str) -> list[str] | None:
	"""The lines for the admin bar: System Managers only, nothing for everyone else."""
	if "System Manager" not in frappe.get_roles(user):
		return None
	return problems() or None
