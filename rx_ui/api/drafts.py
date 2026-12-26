"""The person's own drafts across the screens of /rx: the simple forms (opened in /rx)
and deliveries saved as drafts by Receive (opened in Receive again, to check and receive).
Newest first."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import cint

LIMIT = 50


def _sources() -> list[dict]:
	"""(doctype, form key or None, label, title field) the person may use."""
	from rx_ui.forms import REGISTRY

	out = []
	for d in REGISTRY.values():
		try:
			if d.can_use():
				out.append({"doctype": d.doctype, "key": d.key, "label": _(d.label), "title_field": d.title_field, "filters": d.list_filters()})
		except Exception:  # noqa: BLE001 -- one broken form never hides the others
			frappe.log_error(title=f"RxPharm Plus drafts: {d.key}")
	from rx_ui.api import receive

	if receive.can_use():
		dt = receive.doctype()
		if dt not in [s["doctype"] for s in out]:
			out.append({"doctype": dt, "key": None, "label": _("Delivery received"), "title_field": "supplier_name", "filters": []})
	return out


def _filters(src: dict) -> list:
	return [*src["filters"], ["docstatus", "=", 0], ["owner", "=", frappe.session.user]]


@frappe.whitelist()
def drafts() -> list[dict]:
	rows = []
	for src in _sources():
		meta = frappe.get_meta(src["doctype"])
		tf = src["title_field"] if src["title_field"] and meta.has_field(src["title_field"]) else None
		fields = ["name", "modified"] + ([tf] if tf else [])
		seen = set()
		for r in frappe.get_list(src["doctype"], filters=_filters(src), fields=fields, order_by="modified desc", limit_page_length=LIMIT):
			if r.name in seen:  # a child-table filter can return a document twice
				continue
			seen.add(r.name)
			slug = frappe.scrub(src["doctype"]).replace("_", "-")
			rows.append(
				{
					"name": r.name,
					"title": (r.get(tf) if tf else None) or r.name,
					"form": src["label"],
					"key": src["key"],
					"modified": str(r.modified),
					# a simple form opens in /rx; a delivery in Receive, to check and receive
					"route": f"/f/{src['key']}/{r.name}" if src["key"] else f"/receive?draft={frappe.utils.quote(r.name)}",
					"desk_url": f"/app/{slug}/{r.name}",
				}
			)
	rows.sort(key=lambda r: r["modified"], reverse=True)
	return rows[:LIMIT]


def count() -> int:
	"""For the boot: how many drafts (capped at LIMIT)."""
	n = 0
	for src in _sources():
		try:
			n += len(set(frappe.get_list(src["doctype"], filters=_filters(src), pluck="name", limit_page_length=LIMIT)))
		except frappe.PermissionError:
			continue
	return min(n, LIMIT)


@frappe.whitelist()
def drafts_count() -> int:
	return cint(count())
