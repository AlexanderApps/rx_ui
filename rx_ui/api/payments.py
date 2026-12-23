"""Money in and out: a customer pays what they owe (/rx/pay-in), a supplier is paid
(/rx/pay-out). Each is one Payment Entry on the branch's cost center, set against the
party's open invoices oldest first (or only those chosen); anything over stays on the
account as an advance (customer) or prepayment (supplier).

The ways to pay are the branch's own: the payment methods of its tills (its cash, MoMo,
card) with an account in the company, so Adenta's cash can't be booked into Kumasi's.
Who may: those with the accounts roles Rx Home gives its money tiles to, who may also
create payment entries. Insurer customers are settled in the desk (claims, deductions).
"""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import cint, date_diff, flt, getdate, nowdate

from rx_ui import scope

PE = "Payment Entry"
DEFAULT_ROLES = ("System Manager", "Accounts Manager", "Accounts User")
KINDS = {
	"in": {"party_type": "Customer", "doctype": "Sales Invoice", "payment_type": "Receive", "account_field": "paid_to"},
	"out": {"party_type": "Supplier", "doctype": "Purchase Invoice", "payment_type": "Pay", "account_field": "paid_from"},
}


def _roles() -> tuple[str, ...]:
	try:
		from rx_setup.ui_api.tiles import ACCOUNTS_ROLES

		return tuple(ACCOUNTS_ROLES)
	except ImportError:
		return DEFAULT_ROLES


def can_use(user: str | None = None) -> bool:
	user = user or frappe.session.user
	if not frappe.has_permission(PE, "create", user=user):
		return False
	return bool(set(_roles()) & set(frappe.get_roles(user)))


def _need():
	if not can_use():
		frappe.throw(_("You can't record payments."), frappe.PermissionError)


def _kind(kind: str) -> dict:
	if kind not in KINDS:
		frappe.throw(_("Unknown payment: {0}").format(kind))
	return KINDS[kind]


# ---- branches and their ways to pay ------------------------------------------------------------
def _branches() -> list[dict]:
	"""The person's branches that have a cost center, with its company."""
	mine = scope.my_branches()
	if frappe.db.exists("DocType", "Rx Branch"):
		f = {"name": ("in", mine)} if mine is not None else {}
		names = frappe.get_all("Rx Branch", f, pluck="name", order_by="name")
	else:
		names = []
	out = []
	for b in names:
		cc = scope.branch_cost_center(b)
		if cc:
			out.append({"name": b, "cost_center": cc, "company": frappe.get_cached_value("Cost Center", cc, "company")})
	if not out and mine is None:  # no branches set up: the company itself
		co = scope.default_company()
		out.append({"name": None, "cost_center": frappe.get_cached_value("Company", co, "cost_center"), "company": co})
	return out


def _account_of(mode: str, company: str) -> str | None:
	return frappe.db.get_value("Mode of Payment Account", {"parent": mode, "company": company}, "default_account")


def modes(branch: dict) -> list[dict]:
	"""The branch's ways to pay: its tills' payment methods (not 'General' ones such as Pay on
	Delivery), each with its account in the branch's company. Without tills: every enabled
	method with an account."""
	profiles = frappe.get_all("POS Profile", {"cost_center": branch["cost_center"], "disabled": 0}, pluck="name")
	others: set[str] = set()  # other branches' till cash
	if not profiles:
		others = set(
			frappe.get_all(
				"POS Payment Method",
				{"parent": ("in", frappe.get_all("POS Profile", {"cost_center": ("!=", branch["cost_center"])}, pluck="name") or [""])},
				pluck="mode_of_payment",
			)
		)
	if profiles:
		names = []
		rows = frappe.get_all("POS Payment Method", {"parent": ("in", profiles)}, ["mode_of_payment", "default"], order_by="idx asc")
		for m in sorted(rows, key=lambda m: not m.default):  # the tills' default (their cash) first
			if m.mode_of_payment not in names:
				names.append(m.mode_of_payment)
	else:
		names = frappe.get_all("Mode of Payment", {"enabled": 1}, pluck="name", order_by="name")
	out = []
	for n in names:
		mtype = frappe.get_cached_value("Mode of Payment", n, "type")
		if mtype == "General" or not frappe.get_cached_value("Mode of Payment", n, "enabled") or (mtype == "Cash" and n in others):
			continue
		acct = _account_of(n, branch["company"])
		if not acct:
			continue
		out.append({"mode": n, "type": mtype, "account": acct, "needs_ref": frappe.get_cached_value("Account", acct, "account_type") == "Bank"})
	out.sort(key=lambda m: m["type"] != "Cash")  # cash first (stable: the tills' order otherwise)
	# cheques (Rx Setup → Take Cheques): not on the tills; received into Cheques in Hand, banked
	# from the Cheques screen (rx_setup.ui_api.cheques)
	cheque = _cheque_way(branch["company"])
	if cheque:
		out = [m for m in out if m["mode"] != cheque["mode"]] + [cheque]
	return out


def _cheque_way(company: str) -> dict | None:
	try:
		from rx_setup.ui_api import cheques
	except ImportError:
		return None
	if not cheques.enabled():
		return None
	acct = cheques.account(company)
	return {"mode": cheques.MODE, "type": "Bank", "account": acct, "needs_ref": True, "cheque": True} if acct else None


@frappe.whitelist()
def context() -> dict:
	_need()
	bs = _branches()
	mine = scope.my_branch()
	return {
		"branches": [{"name": b["name"], "company": b["company"], "modes": modes(b), "currency": frappe.get_cached_value("Company", b["company"], "default_currency")} for b in bs],
		"default": mine if any(b["name"] == mine for b in bs) else (bs[0]["name"] if bs else None),
	}


# ---- parties with something open ---------------------------------------------------------------------
def _insurers() -> set[str]:
	if not frappe.db.exists("DocType", "Rx Insurer"):
		return set()
	return set(frappe.get_all("Rx Insurer", {"customer": ("is", "set")}, pluck="customer"))


def _excluded(kind: str) -> set[str]:
	if kind != "in":
		return set()
	from rx_ui.api.customers import walk_in

	return _insurers() | {walk_in()}


@frappe.whitelist()
def parties(kind: str, txt: str = "") -> list[dict]:
	"""Customers who owe / suppliers who are owed, most owed first (the person's companies)."""
	_need()
	k = _kind(kind)
	party = k["party_type"].lower()
	companies = list({b["company"] for b in _branches()})
	cond = ""
	params = {"co": companies or [""], "txt": f"%{(txt or '').strip()}%"}
	if (txt or "").strip():
		cond = f"and ({party} like %(txt)s or {party}_name like %(txt)s)"
	rows = frappe.db.sql(
		f"""select {party} party, max({party}_name) party_name, sum(outstanding_amount) owed, count(*) invoices,
			min(due_date) oldest_due
		from `tab{k['doctype']}` where docstatus = 1 and outstanding_amount > 0 and company in %(co)s {cond}
		group by {party} order by owed desc limit 40""",
		params,
		as_dict=True,
	)
	skip = _excluded(kind)
	today = getdate(nowdate())
	out = []
	for r in rows:
		if r.party in skip:
			continue
		r.owed = flt(r.owed, 2)
		r.overdue = bool(r.oldest_due and getdate(r.oldest_due) < today)
		r.oldest_due = str(r.oldest_due) if r.oldest_due else None
		out.append(r)
	return out


def _open(kind: str, party: str, company: str) -> list[dict]:
	k = _kind(kind)
	fields = ["name", "posting_date", "due_date", "grand_total", "outstanding_amount"]
	if kind == "out":
		fields.append("bill_no")
	rows = frappe.get_all(
		k["doctype"],
		{k["party_type"].lower(): party, "company": company, "docstatus": 1, "outstanding_amount": (">", 0)},
		fields,
		order_by="due_date asc, posting_date asc, name asc",
	)
	today = nowdate()
	for r in rows:
		r.days_overdue = max(date_diff(today, r.due_date), 0) if r.due_date else 0
		r.posting_date = str(r.posting_date)
		r.due_date = str(r.due_date) if r.due_date else None
	return rows


@frappe.whitelist()
def party(kind: str, name: str, branch: str | None = None) -> dict:
	"""The party's open invoices in the branch's company, oldest due first."""
	_need()
	k = _kind(kind)
	if name in _excluded(kind):
		frappe.throw(_("{0}'s payments are recorded in the desk.").format(name))
	frappe.get_doc(k["party_type"], name).check_permission("read")
	b = _branch(branch)
	return {
		"name": name,
		"party_name": frappe.db.get_value(k["party_type"], name, f"{k['party_type'].lower()}_name"),
		"invoices": _open(kind, name, b["company"]),
		"company": b["company"],
	}


def _branch(name: str | None) -> dict:
	for b in _branches():
		if b["name"] == name or (not name and b["name"] is None):
			return b
	frappe.throw(_("Not your branch: {0}.").format(name or "-"), frappe.PermissionError)


def allocate(amount: float, invoices: list[dict]) -> list[tuple[str, float]]:
	"""Spread the amount over the invoices in order: [(invoice, allocated)]."""
	left = flt(amount, 2)
	out = []
	for inv in invoices:
		if left <= 0:
			break
		a = min(left, flt(inv["outstanding_amount"], 2))
		if a > 0:
			out.append((inv["name"], a))
			left = flt(left - a, 2)
	return out


@frappe.whitelist()
def record(kind: str, party: str, branch: str | None, mode: str, amount, invoices=None, reference_no: str | None = None, reference_date: str | None = None, note: str | None = None) -> dict:
	"""One payment entry: the amount set against the chosen invoices (all open ones when none
	are chosen) oldest due first; what's left stays on the account."""
	_need()
	k = _kind(kind)
	amount = flt(amount, 2)
	if amount <= 0:
		frappe.throw(_("The amount must be more than 0."))
	if party in _excluded(kind):
		frappe.throw(_("{0}'s payments are recorded in the desk.").format(party))
	frappe.get_doc(k["party_type"], party).check_permission("read")
	b = _branch(branch)
	way = next((m for m in modes(b) if m["mode"] == mode), None)
	if not way:
		frappe.throw(_("{0} isn't a way to pay at {1}.").format(mode, b["name"] or b["company"]))
	if way.get("cheque") and kind != "in":
		frappe.throw(_("Pay suppliers from a bank account: Cheque here is for cheques customers give you."))
	if way["needs_ref"] and not (reference_no or "").strip():
		frappe.throw(_("{0} needs the transaction reference.").format(mode))

	# None: all the open invoices; a list (even empty): only those
	chosen = json.loads(invoices) if isinstance(invoices, str) else invoices
	open_ = _open(kind, party, b["company"])
	if chosen is not None:
		by = {i.name: i for i in open_}
		missing = [c for c in chosen if c not in by]
		if missing:
			frappe.throw(_("Not open for {0}: {1}").format(party, ", ".join(missing)))
		open_ = [i for i in open_ if i.name in chosen]  # still oldest due first

	pe = frappe.new_doc(PE)
	pe.payment_type = k["payment_type"]
	pe.company = b["company"]
	pe.posting_date = nowdate()
	pe.party_type = k["party_type"]
	pe.party = party
	pe.mode_of_payment = mode
	pe.set(k["account_field"], way["account"])
	pe.paid_amount = pe.received_amount = amount
	pe.cost_center = b["cost_center"]
	pe.reference_no = (reference_no or "").strip() or None
	pe.reference_date = reference_date or (nowdate() if pe.reference_no else None)
	pe.remarks = (note or "").strip() or None
	for name, a in allocate(amount, open_):
		pe.append("references", {"reference_doctype": k["doctype"], "reference_name": name, "allocated_amount": a})
	pe.setup_party_account_field()
	pe.set_missing_values()
	cur = frappe.get_cached_value("Company", b["company"], "default_currency")
	if {pe.paid_from_account_currency, pe.paid_to_account_currency} != {cur}:
		frappe.throw(_("Payments in another currency are recorded in the desk."))
	pe.source_exchange_rate = pe.target_exchange_rate = 1
	if hasattr(pe, "set_missing_ref_details"):
		pe.set_missing_ref_details(force=True)
	pe.set_amounts()
	pe.insert()
	submitted = False
	if frappe.has_permission(PE, "submit", doc=pe):
		pe.submit()
		submitted = True
	allocated = sum(flt(r.allocated_amount) for r in pe.references)
	return {
		"name": pe.name,
		"submitted": submitted,
		"amount": amount,
		"allocated": flt(allocated, 2),
		"on_account": flt(amount - allocated, 2),
		"invoices": [r.reference_name for r in pe.references],
	}
