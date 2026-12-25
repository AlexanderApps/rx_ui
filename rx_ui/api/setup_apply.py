"""Preview & Apply (the settings dialog's Advanced group): what Rx Setup would change on the site
for the whole setup, and running it. Rx Setup does the work (rx_setup.ui_api.api): who may (the
RxPharm administrator and the owner: Rx Setup Manager), the plan, the background job, the run
record. This page polls state() while it runs: it has no realtime.

New users' passwords are never fetched here: the page only says how many wait, and they're shown
once in Rx Setup in the desk.

can_apply  whether this person may preview and apply the whole setup
preview    the plan: counts, problems (which stop Apply), steps and their actions
apply      start the apply (a background job)
state      how a running apply is going (its steps as they finish), how the last one ended,
           and how many new users' passwords wait in the desk
"""

from __future__ import annotations

import frappe
from frappe import _

DESK = "/app/rx-setup-settings"


def can_apply() -> bool:
	if "rx_setup" not in frappe.get_installed_apps():
		return False
	from rx_setup.ui_api.api import can_apply as allowed

	return bool(allowed())


def _need() -> None:
	if not can_apply():
		frappe.throw(_("Preview & Apply is for the owner and the RxPharm administrator."), frappe.PermissionError)


@frappe.whitelist()
def preview() -> dict:
	_need()
	from rx_setup.ui_api.api import preview as plan

	r = plan()
	return {
		"ok": r.get("ok"),
		"summary": r.get("summary") or "",
		"counts": r.get("counts") or {},
		"problems": r.get("problems") or [],
		"error": r.get("error") or "",
		# per step: its changes and warnings first, then what's already right (drawn on request)
		"steps": [
			{
				"step": g["step"],
				"title": g.get("title") or g["step"],
				"actions": [{"op": a["op"], "text": a["text"]} for a in g["actions"]],
			}
			for g in r.get("groups") or []
		],
	}


@frappe.whitelist(methods=["POST"])
def apply() -> dict:
	_need()
	from rx_setup.ui_api.api import apply as start

	return start()


@frappe.whitelist()
def state() -> dict:
	_need()
	from rx_setup.ui_api.api import credentials_waiting, last_run_result, status

	st = status()
	last = last_run_result()
	return {
		"running": bool(st.get("running")),
		"stalled": bool(st.get("stalled")),  # queued, no background worker to run it
		"no_worker": bool(st.get("no_worker")),
		"setup_status": st.get("setup_status") or "",
		"company": st.get("company") or "",
		"progress": [
			{"step": e.get("step"), "title": e.get("title") or e.get("step"), "index": e.get("index"), "total": e.get("total"), "state": e.get("state"), "changes": e.get("changes")}
			for e in st.get("progress") or []
		],
		"last": last and {k: last.get(k) for k in ("run", "mode", "ok", "status", "summary", "error", "finished_at", "run_by")},
		"last_url": f"/app/rx-setup-run/{last['run']}" if last else None,
		"passwords_waiting": credentials_waiting(),
		"desk_url": DESK,
	}
