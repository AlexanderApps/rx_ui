"""Branches (/rx/branches), on rx_setup's Rx Branch: each branch and its tills.

List        every branch the person works with: shop or central store, open or closed,
            tills, staff, phone; a branch manager sees their own branches, read only
A branch    its details (code, phone, email, licence number, address, the store that
            supplies it) and its tills (numbered: how many; or named), changed by the owner;
            on save, rx_setup's apply for that branch brings the site in line (a new till gets
            its POS profile, a till no longer listed has its profile turned off), in the
            background
Its tills   each till's POS profile as rx_setup made it: warehouse, price list, ways to pay
            (the default first), who may use it, open now or not; plus the Manager POS. Read
            only here: rx_setup keeps them in line with the setup (the desk has the rest)
Close / reopen  rx_setup's set_branch_status, then apply: its tills, warehouses without stock
            and per-branch payment methods are turned off and its staff lose access;
            nothing is deleted
New branch  name, code, tills, or a central store, for whoever may create branches (the
            RxPharm administrator); rx_setup's apply makes its warehouses, cost center, tills
            and payment methods
"""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import cint

BRANCH = "Rx Branch"
FIELDS = ("code", "phone", "email", "licence_no", "address_line1", "address_line2", "city", "region", "postal_code", "supplied_by", "till_naming", "till_count")
NEW_ONLY = ("central_store", "sells_by_order")


def _on() -> bool:
	return "rx_setup" in frappe.get_installed_apps() and bool(frappe.db.exists("DocType", BRANCH))


def can_use(user: str | None = None) -> bool:
	if not _on():
		return False
	from rx_setup.ui_api.setup_user import is_setup_user

	return is_setup_user(user)


def can_edit(user: str | None = None) -> bool:
	from rx_setup.ui_api.setup_user import is_manager

	return _on() and is_manager(user)


def _need(edit: bool = False) -> None:
	if not can_use():
		frappe.throw(_("Branches are for the owner and branch managers."), frappe.PermissionError)
	if edit and not can_edit():
		frappe.throw(_("Only the owner changes branches."), frappe.PermissionError)


def _mine() -> set[str] | None:
	"""The branches this person sees: None = all."""
	from rx_setup.ui_api.setup_user import is_manager, my_branches

	return None if is_manager() else (my_branches() or set())


def _check_branch(name: str) -> None:
	mine = _mine()
	if mine is not None and name not in mine:
		frappe.throw(_("That isn't one of your branches."), frappe.PermissionError)


@frappe.whitelist()
def overview() -> dict:
	_need()
	rows = frappe.get_all(BRANCH, fields=["name", "code", "status", "central_store", "sells_by_order", "till_naming", "till_count", "phone", "city", "supplied_by"], order_by="status asc, central_store asc, name asc")
	mine = _mine()
	if mine is not None:
		rows = [r for r in rows if r.name in mine]
	named = {}
	for p, n in frappe.db.sql("select parent, count(*) from `tabRx Branch Till` where parenttype = %s group by parent", BRANCH):
		named[p] = n
	staff = {}
	for b, n in frappe.db.sql(
		"""select sb.branch, count(*) from `tabRx Staff Branch` sb join `tabRx Staff` s on s.name = sb.parent
		where sb.parenttype = 'Rx Staff' and s.enabled = 1 group by sb.branch"""
	):
		staff[b] = n
	everywhere = frappe.db.count("Rx Staff", {"enabled": 1, "all_branches": 1})
	for r in rows:
		r.central_store, r.sells_by_order = cint(r.central_store), cint(r.sells_by_order)
		r.tills = 0 if r.central_store else (cint(named.get(r.name)) if r.till_naming == "Named" else max(cint(r.till_count), 1))
		r.staff = cint(staff.get(r.name)) + everywhere
	return {"rows": rows, "can_edit": can_edit(), "can_add": can_edit() and bool(frappe.has_permission(BRANCH, "create")), "stores": [r.name for r in rows if r.central_store and r.status == "Active"]}


def _profile(name: str | None, open_shifts: dict) -> dict | None:
	if not name or not frappe.db.exists("POS Profile", name):
		return None
	p = frappe.get_doc("POS Profile", name)
	users = [u.user for u in p.get("applicable_for_users") or []]
	names = dict(frappe.get_all("User", {"name": ("in", users)}, ["name", "full_name"], as_list=True)) if users else {}
	pays = sorted(p.get("payments") or [], key=lambda x: -cint(x.default))
	return {
		"name": p.name,
		"disabled": cint(p.disabled),
		"warehouse": p.warehouse,
		"price_list": p.selling_price_list,
		"payments": [x.mode_of_payment for x in pays],
		"users": [names.get(u) or u for u in users],
		"open": open_shifts.get(p.name),
		"desk_url": f"/app/pos-profile/{p.name}",
	}


@frappe.whitelist()
def branch(name: str) -> dict:
	"""One branch: its details and its tills' profiles."""
	_need()
	_check_branch(name)
	b = frappe.get_doc(BRANCH, name)
	opens = {}
	if frappe.db.exists("DocType", "POS Opening Shift"):
		for r in frappe.get_all("POS Opening Shift", {"status": "Open", "docstatus": 1}, ["pos_profile", "user"]):
			opens[r.pos_profile] = frappe.db.get_value("User", r.user, "full_name") or r.user
	tills = [{"till": t.till, **(_profile(t.pos_profile, opens) or {"name": t.pos_profile, "missing": True})} for t in b.get("till_profiles") or []]
	if not tills and b.pos_profile and not b.central_store:
		tills = [{"till": _("Till"), **(_profile(b.pos_profile, opens) or {})}]
	return {
		"name": b.name,
		"status": b.status,
		"central_store": cint(b.central_store),
		"sells_by_order": cint(b.sells_by_order),
		**{f: b.get(f) for f in FIELDS},
		"till_count": cint(b.till_count) or 1,
		"till_names": [t.till_name for t in b.get("till_names") or []],
		"tills": tills,
		"manager_pos": _profile(b.credit_pos_profile, opens),
		"warehouses": [{"type": w.warehouse_type, "warehouse": w.warehouse} for w in b.get("warehouses") or []],
		"applied": bool(b.cost_center),
		"can_edit": can_edit(),
		"stores": frappe.get_all(BRANCH, {"central_store": 1, "status": "Active", "name": ("!=", b.name)}, pluck="name", order_by="name"),
	}


def _set(doc, v: dict) -> None:
	for f in FIELDS:
		if f not in v:
			continue
		if f == "till_count":
			doc.till_count = max(cint(v[f]), 1)
		elif f == "till_naming":
			doc.till_naming = "Named" if v[f] == "Named" else "Numbered"
		elif f == "code":
			doc.code = (v[f] or "").strip().upper() or None
		else:
			doc.set(f, (v[f] or "").strip() or None)
	if "till_names" in v:
		doc.set("till_names", [{"till_name": n.strip()} for n in dict.fromkeys(v["till_names"] or []) if (n or "").strip()])
	if doc.central_store:
		doc.supplied_by = None


@frappe.whitelist(methods=["POST"])
def save(values, name: str | None = None) -> dict:
	"""Change a branch, or add one; rx_setup checks it, then applies that branch."""
	_need(edit=True)
	v = json.loads(values) if isinstance(values, str) else (values or {})
	if name:
		doc = frappe.get_doc(BRANCH, name)
	else:
		if not frappe.has_permission(BRANCH, "create"):
			frappe.throw(_("Only your RxPharm administrator adds branches."), frappe.PermissionError)
		label = (v.get("branch_name") or "").strip()
		if not label:
			frappe.throw(_("Give the branch a name."))
		if frappe.db.exists(BRANCH, label):
			frappe.throw(_("{0} is already a branch.").format(label))
		doc = frappe.new_doc(BRANCH)
		doc.branch_name = label
		doc.status = "Active"
		for f in NEW_ONLY:
			doc.set(f, cint(v.get(f)))
	_set(doc, v)
	if doc.supplied_by == doc.name:
		frappe.throw(_("A branch can't supply itself."))
	doc.save()
	return {"name": doc.name, "applying": _apply(doc.name)}


def _apply(name: str) -> bool:
	try:
		from rx_setup.ui_api import api as setup_api

		setup_api.apply(branch=name)
		return True
	except Exception:  # noqa: BLE001 -- saved; the site follows at the next apply
		frappe.clear_messages()
		frappe.log_error(title="RxPharm Plus: apply branch")
		return False


@frappe.whitelist(methods=["POST"])
def set_status(name: str, status: str) -> dict:
	"""Close a branch (its tills and warehouses without stock turned off, staff lose access;
	nothing deleted) or reopen it. rx_setup refuses while staff work only there."""
	_need(edit=True)
	from rx_setup.ui_api import api as setup_api

	setup_api.set_branch_status(name, "Closed" if status == "Closed" else "Active")
	return {"name": name, "status": status, "applying": _apply(name)}
