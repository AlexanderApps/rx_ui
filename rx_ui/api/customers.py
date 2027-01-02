"""Customers (/rx/customers): find a customer by name or phone; their card has what they
owe or have in credit, their credit limit, recent sales and returns, and (with Rx Care) their
medication and refills due. From a sale: a return to their account (rx_ui.api.returns).
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, nowdate

from rx_ui import scope

SI = "Sales Invoice"


def _has(app: str) -> bool:
	return app in frappe.get_installed_apps()


def can_customers(user: str | None = None) -> bool:
	user = user or frappe.session.user
	return bool(frappe.has_permission("Customer", "read", user=user) and frappe.has_permission(SI, "read", user=user))


def _need():
	if not can_customers():
		frappe.throw(_("You can't look up customers."), frappe.PermissionError)


def walk_in() -> str | None:
	if not frappe.db.exists("DocType", "Rx Setup Settings"):
		return None
	return frappe.get_cached_doc("Rx Setup Settings").get("walk_in_customer") or None


def _balances(names: list[str]) -> dict[str, dict]:
	"""{customer: {owing, credit}} from submitted invoices' outstanding amounts (a return or a
	paid-up invoice credited past zero leaves a negative amount: credit on account)."""
	out = {n: {"owing": 0.0, "credit": 0.0} for n in names}
	if not names:
		return out
	for r in frappe.db.sql(
		"""select customer,
			sum(case when outstanding_amount > 0 then outstanding_amount else 0 end) owing,
			sum(case when outstanding_amount < 0 then -outstanding_amount else 0 end) credit
		from `tabSales Invoice` where docstatus = 1 and customer in %(c)s group by customer""",
		{"c": names},
		as_dict=True,
	):
		out[r.customer] = {"owing": flt(r.owing, 2), "credit": flt(r.credit, 2)}
	# payments not yet set against an invoice: credit too
	for party, amt in frappe.db.sql(
		"""select party, sum(unallocated_amount) from `tabPayment Entry` where docstatus = 1 and payment_type = 'Receive'
		and party_type = 'Customer' and party in %(c)s and unallocated_amount > 0 group by party""",
		{"c": names},
	):
		out[party]["credit"] = flt(out[party]["credit"] + flt(amt), 2)
	return out


@frappe.whitelist()
def search(txt: str = "", start: int = 0, limit: int = 20) -> list[dict]:
	"""Customers by name, ID or phone (digits typed match the phone wherever they are); a page
	at a time from start (the customer list asks one more than it shows, to know if there's
	more). Nothing typed: the 20 changed last."""
	_need()
	txt = (txt or "").strip()
	fields = ["name", "customer_name", "mobile_no", "customer_group"]
	if not txt:
		rows = frappe.get_list("Customer", {"disabled": 0}, fields, order_by="modified desc", limit_page_length=20)
	else:
		like = f"%{txt}%"
		or_filters = [["customer_name", "like", like], ["name", "like", like], ["mobile_no", "like", like]]
		digits = "".join(c for c in txt if c.isdigit())
		if len(digits) >= 4:  # the phone as digits, however it was typed or stored (spaces, +233, 0…)
			names = by_phone(digits)
			if names:
				or_filters.append(["name", "in", names])
		rows = frappe.get_list(
			"Customer", filters={"disabled": 0}, or_filters=or_filters, fields=fields, order_by="customer_name asc",
			limit_start=max(cint(start), 0), limit_page_length=min(max(cint(limit), 1), 50),
		)
	bal = _balances([r.name for r in rows])
	w = walk_in()
	for r in rows:
		r.update(bal.get(r.name) or {})
		r.walk_in = r.name == w
	return rows


@frappe.whitelist()
def overview() -> dict:
	"""Beside the search when no customer is open (a computer): who owes the most, and who was
	served last (not the walk-in customer). Sales the person may see (their permissions)."""
	_need()
	w = walk_in()
	owing: dict[str, dict] = {}
	for r in frappe.get_list(
		SI,
		filters={"docstatus": 1, "outstanding_amount": [">", 0]},
		fields=["customer", "customer_name", "outstanding_amount", "due_date"],
		order_by="outstanding_amount desc",
		limit_page_length=500,
	):
		if r.customer == w:
			continue
		e = owing.setdefault(r.customer, {"name": r.customer, "customer_name": r.customer_name, "owing": 0.0, "overdue": False})
		e["owing"] = flt(e["owing"] + flt(r.outstanding_amount), 2)
		e["overdue"] = e["overdue"] or bool(r.due_date and getdate(r.due_date) < getdate(nowdate()))
	recent, seen = [], set()
	for r in frappe.get_list(
		SI,
		filters={"docstatus": 1, "is_return": 0},
		fields=["customer", "customer_name", "grand_total", "posting_date", "posting_time"],
		order_by="posting_date desc, posting_time desc",
		limit_page_length=60,
	):
		if r.customer == w or r.customer in seen:
			continue
		seen.add(r.customer)
		recent.append({"name": r.customer, "customer_name": r.customer_name, "total": flt(r.grand_total, 2), "on": str(r.posting_date)})
		if len(recent) == 6:
			break
	return {
		"owing": sorted(owing.values(), key=lambda e: -e["owing"])[:6],
		"recent": recent,
		"currency": frappe.get_cached_value("Company", scope.default_company(), "default_currency"),
	}


def _credit_limit(customer: str) -> float | None:
	company = scope.default_company()
	v = frappe.db.get_value("Customer Credit Limit", {"parent": customer, "parenttype": "Customer", "company": company}, "credit_limit")
	return flt(v) if v else None


def _insurer(customer: str) -> str | None:
	if not frappe.db.exists("DocType", "Rx Insurer"):
		return None
	return frappe.db.get_value("Rx Insurer", {"customer": customer, "enabled": 1}, "name")


def _approved(customer: str) -> bool | None:
	if not _has("rx_setup"):
		return None
	from rx_setup.ui_api.credit import is_approved

	return bool(is_approved(customer))


def sales(customer: str, limit: int = 15) -> list[dict]:
	"""The customer's latest submitted invoices and returns, with how much of each sale has been
	returned and whether this user can return it to the account here."""
	from rx_ui.api import returns

	rows = frappe.get_list(
		SI,
		{"customer": customer, "docstatus": 1},
		["name", "posting_date", "grand_total", "rounded_total", "outstanding_amount", "is_return", "return_against", "status", "pos_profile", "set_warehouse", "is_pos"],
		order_by="posting_date desc, creation desc",
		limit_page_length=cint(limit) or 15,
	)
	names = [r.name for r in rows if not r.is_return]
	lines = dict(
		frappe.db.sql("select parent, count(*) from `tabSales Invoice Item` where parent in %(p)s group by parent", {"p": names or [""]})
	)
	returned = returns.returned_totals(names)
	left = returns.qty_left(names)
	# a return shows on its sale ("returned"), on its own only when its sale isn't listed
	rows = [r for r in rows if not (r.is_return and r.return_against in names)]
	for r in rows:
		r.items = cint(lines.get(r.name))
		r.returned = flt(returned.get(r.name), 2)
		r.all_back = not r.is_return and left.get(r.name, 0) <= 1e-9
		r.posting_date = str(r.posting_date)
		r.total = flt(r.rounded_total or r.grand_total)
	return rows


def care(customer: str) -> dict | None:
	"""With Rx Care, for those who may read it: active medication (refills due first) and the
	latest health check."""
	if not _has("rx_care") or not frappe.has_permission("Rx Chronic Medication", "read"):
		return None
	from rx_care.ui_api import medication_for

	meds = []
	today = getdate(nowdate())
	for m in medication_for(customer):
		meds.append(
			{
				"name": m.name,
				"medicine": m.generic or m.item_name,
				"condition": m.condition,
				"dose": " ".join(x for x in (m.dose, m.frequency) if x) or None,
				"next_due": str(m.next_due) if m.next_due else None,
				"days": (getdate(m.next_due) - today).days if m.next_due else None,
			}
		)
	meds.sort(key=lambda m: (m["days"] is None, m["days"] if m["days"] is not None else 0))
	check = None
	if frappe.has_permission("Rx Health Check", "read"):
		from rx_care.ui_api import recent_readings

		last = recent_readings(customer, limit=1)
		if last:
			c = last[0]
			check = {
				"name": c.name,
				"date": str(c.check_date),
				"bp": f"{c.bp_systolic}/{c.bp_diastolic}" if c.bp_systolic else None,
				"bp_flag": c.bp_flag,
				"tests": [{"test": t.test, "result": t.result or (f"{t.value} {t.unit or ''}".strip() if t.value else None), "flag": t.flag} for t in c.tests][:4],
			}
	return {"medications": meds, "check": check}


def _care_links() -> dict:
	"""Record vitals (Rx Care) and Sell at the till (the till opens with the customer)."""
	from rx_ui.api import care, care_more

	try:
		return {
			"vitals": care.can_vitals(),
			"till": care._till(),
			"can_medication": care_more.can_medication(),
			"can_refer": care_more.can_refer(),
		}
	except Exception:  # noqa: BLE001 -- extras on the card
		frappe.log_error(title="RxPharm Plus: customer card links")
		return {"vitals": False, "till": False}


def _wecare(customer: str) -> dict | None:
	"""WeCare on the card (Rx Care, pharmacists): where they stand, or Enrol / Start a course."""
	if not _has("rx_care") or customer == walk_in():
		return None
	from rx_ui.api import wecare

	try:
		return wecare.card(customer)
	except Exception:  # noqa: BLE001 -- extras on the card
		frappe.log_error(title="RxPharm Plus: customer card WeCare")
		return None


def _record(customer: str) -> dict:
	from rx_ui.api import care_more

	return {"record_url": care_more.record_url(customer) if care_more.can_record() else None}


def _can_pay() -> bool:
	from rx_ui.api import payments

	return payments.can_use()


@frappe.whitelist()
def card(customer: str) -> dict:
	_need()
	c = frappe.get_doc("Customer", customer)
	c.check_permission("read")
	bal = _balances([customer])[customer]
	from rx_ui.api import returns

	return {
		"name": c.name,
		"customer_name": c.customer_name,
		"mobile_no": c.get("mobile_no"),
		"email_id": c.get("email_id"),
		"customer_group": c.customer_group,
		"walk_in": c.name == walk_in(),
		"insurer": _insurer(c.name),
		"approved": _approved(c.name),
		"credit_limit": _credit_limit(c.name),
		**bal,
		"sales": sales(c.name),
		"care": care(c.name),
		"wecare": _wecare(c.name),
		"can_return": returns.can_return(),
		"can_pay": _can_pay(),
		**_care_links(),
		**_record(customer),
		"can_credit": can_manage_credit(),
		"statement": _has("rx_setup") and frappe.has_permission(SI, "report"),
	}


# ---- credit: who may buy on account (rx_setup's Rx Credit Customer) ------------------------------
CREDIT = "Rx Credit Customer"


def can_manage_credit(user: str | None = None) -> bool:
	return _has("rx_setup") and frappe.db.exists("DocType", CREDIT) and bool(frappe.has_permission(CREDIT, "write", user=user))


def _credit_record(customer: str) -> str | None:
	return frappe.db.get_value(CREDIT, {"customer": customer}, "name")


@frappe.whitelist()
def credit_context(customer: str) -> dict:
	if not can_manage_credit():
		frappe.throw(_("You can't change who buys on account."), frappe.PermissionError)
	from rx_setup.ui_api.credit import approved_only

	name = _credit_record(customer)
	r = frappe.db.get_value(CREDIT, name, ["allow_credit", "credit_limit", "payment_days", "enabled"], as_dict=True) if name else None
	return {
		"record": name,
		"allow": bool(r and r.allow_credit and r.enabled),
		"credit_limit": flt(r.credit_limit) if r else _credit_limit(customer),
		"payment_days": cint(r.payment_days) if r else None,
		"approved_only": approved_only(),
		"currency": frappe.get_cached_value("Company", scope.default_company(), "default_currency"),
	}


@frappe.whitelist(methods=["POST"])
def set_credit(customer: str, allow: int, credit_limit: float | None = None, payment_days: int | None = None) -> dict:
	"""Approve (or stop) buying on account. Who may buy on account takes effect at once (the
	sale checks Rx Credit Customer); the limit and days to pay reach the Customer through
	rx_setup's apply for this one credit customer, in the background."""
	if not can_manage_credit():
		frappe.throw(_("You can't change who buys on account."), frappe.PermissionError)
	c = frappe.db.get_value("Customer", customer, ["customer_name", "customer_type"], as_dict=True)
	if not c:
		frappe.throw(_("No customer {0}").format(customer))
	if flt(credit_limit) < 0 or cint(payment_days) < 0:
		frappe.throw(_("The limit and the days can't be below zero."))
	name = _credit_record(customer)
	doc = frappe.get_doc(CREDIT, name) if name else frappe.get_doc({"doctype": CREDIT, "customer_name": c.customer_name, "customer": customer, "customer_type": c.customer_type or "Individual"})
	doc.allow_credit = cint(allow)
	doc.enabled = 1
	if cint(allow):  # stopping credit keeps the terms, for when it's approved again
		doc.credit_limit = flt(credit_limit) or 0
		doc.payment_days = cint(payment_days) or 0
	doc.save()
	applying = False
	try:
		from rx_setup.ui_api import api as setup_api

		setup_api.apply(credit_customer=doc.name)
		applying = True
	except Exception:  # noqa: BLE001 -- approval stands; terms follow at the next apply
		frappe.clear_messages()
		frappe.log_error(title="RxPharm Plus: apply credit terms")
	return {"record": doc.name, "allow": bool(doc.allow_credit), "applying": applying}


# ---- a new customer ------------------------------------------------------------------------------
def can_create(user: str | None = None) -> bool:
	return bool(frappe.has_permission("Customer", "create", user=user or frappe.session.user))


def _default_group() -> str | None:
	g = frappe.db.get_single_value("Selling Settings", "customer_group")
	if g and not frappe.db.get_value("Customer Group", g, "is_group"):
		return g
	for name in ("Individual", "Commercial"):
		if frappe.db.exists("Customer Group", {"name": name, "is_group": 0}):
			return name
	return frappe.db.get_value("Customer Group", {"is_group": 0}, "name", order_by="name")


@frappe.whitelist()
def new_customer_context() -> dict:
	if not can_create():
		frappe.throw(_("You can't add customers."), frappe.PermissionError)
	meta = frappe.get_meta("Customer")
	return {
		"groups": frappe.get_all("Customer Group", {"is_group": 0}, pluck="name", order_by="name"),
		"group": _default_group(),
		"has": {f: meta.has_field(f) for f in ("rx_date_of_birth", "rx_allergies", "gender")},
		"genders": frappe.get_all("Gender", pluck="name", order_by="name") if meta.has_field("gender") else [],
	}


def _country() -> str | None:
	"""A new address's country: the company's, else the system's."""
	company = scope.default_company()
	return (company and frappe.get_cached_value("Company", company, "country")) or frappe.db.get_single_value("System Settings", "country")


def by_phone(digits: str, limit: int = 20) -> list[str]:
	"""Customers whose phone holds these digits, spaces, dashes and + ignored; a leading 0
	(024…) also matches the number stored with the country code (+233 24…)."""
	tail = digits[1:] if digits.startswith("0") and len(digits) > 4 else digits
	return frappe.db.sql_list(
		"""select name from `tabCustomer` where disabled = 0 and ifnull(mobile_no, '') != ''
		and replace(replace(replace(replace(replace(mobile_no, ' ', ''), '-', ''), '+', ''), '(', ''), ')', '') like %s
		limit %s""",
		(f"%{tail}%", limit),
	)


@frappe.whitelist(methods=["POST"])
def create_customer(values, allow_same_phone: int = 0) -> dict:
	"""A new customer (Individual or Company) with their phone and email as the primary
	contact and their address (street or landmark, town) as the primary address (ERPNext
	makes both), date of birth and allergies with Rx Care. A phone another
	customer already has is refused unless confirmed (people come back under a new name)."""
	if not can_create():
		frappe.throw(_("You can't add customers."), frappe.PermissionError)
	v = frappe._dict(frappe.parse_json(values) if isinstance(values, str) else values)
	name = (v.customer_name or "").strip()
	if not name:
		frappe.throw(_("Give the customer's name."))
	phone = (v.mobile_no or "").strip()
	if phone and not cint(allow_same_phone):
		digits = "".join(c for c in phone if c.isdigit())
		if len(digits) >= 7:
			names = by_phone(digits[-9:], 3)  # the last nine: 024 123 4567 = +233 24 123 4567
			if names:
				same = frappe.get_all("Customer", {"name": ("in", names)}, ["name", "customer_name"])
				return {"same_phone": [{"name": x.name, "customer_name": x.customer_name} for x in same]}
	doc = frappe.new_doc("Customer")
	doc.update(
		{
			"customer_name": name[:140],
			"customer_type": v.customer_type if v.customer_type in ("Individual", "Company") else "Individual",
			"customer_group": v.customer_group or _default_group(),
			"territory": frappe.db.get_single_value("Selling Settings", "territory") or None,
			"mobile_no": phone or None,
			"email_id": (v.email_id or "").strip() or None,
		}
	)
	meta = doc.meta
	if v.gender and meta.has_field("gender"):
		doc.gender = v.gender
	if v.rx_date_of_birth and meta.has_field("rx_date_of_birth"):
		if getdate(v.rx_date_of_birth) > getdate(nowdate()):
			frappe.throw(_("The date of birth can't be in the future."))
		doc.rx_date_of_birth = v.rx_date_of_birth
	if (v.rx_allergies or "").strip() and meta.has_field("rx_allergies"):
		doc.rx_allergies = v.rx_allergies.strip()
	# an address: ERPNext makes it the customer's primary (and shipping) address on insert
	line = (v.address_line1 or "").strip()
	city = (v.city or "").strip()
	if line or city:
		if not (line and city):
			frappe.throw(_("For the address, give both the street or landmark and the town or city."))
		doc.update({"address_line1": line[:240], "city": city[:140], "country": _country()})
	doc.insert()
	return {"name": doc.name, "customer_name": doc.customer_name}
