"""Suppliers (/rx/suppliers): find a supplier; their card has what we owe them (overdue
first), what we bought from them in the last 12 months, open orders and recent deliveries at
the person's branches, and the prices of what we buy from them most: the last price, the one
before, and the change. From the card: New order, Receive, Pay.
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import add_months, cint, date_diff, flt, getdate, nowdate

from rx_ui import scope

PO, PR, PI = "Purchase Order", "Purchase Receipt", "Purchase Invoice"
TOP = 8
RECENT = 8


def can_use(user: str | None = None) -> bool:
	user = user or frappe.session.user
	return bool(frappe.has_permission("Supplier", "read", user=user) and (
		frappe.has_permission(PO, "read", user=user) or frappe.has_permission(PI, "read", user=user)
	))


def _need():
	if not can_use():
		frappe.throw(_("You can't look up suppliers."), frappe.PermissionError)


def _owed(names: list[str]) -> dict[str, dict]:
	out = {n: {"owed": 0.0, "overdue": 0.0} for n in names}
	if not names or not frappe.has_permission(PI, "read"):
		return out
	for r in frappe.db.sql(
		"""select supplier, sum(outstanding_amount) owed,
			sum(case when due_date < %(today)s then outstanding_amount else 0 end) overdue
		from `tabPurchase Invoice` where docstatus = 1 and outstanding_amount > 0 and supplier in %(s)s group by supplier""",
		{"s": names, "today": nowdate()},
		as_dict=True,
	):
		out[r.supplier] = {"owed": flt(r.owed, 2), "overdue": flt(r.overdue, 2)}
	return out


@frappe.whitelist()
def search(txt: str = "", start: int = 0, limit: int = 20) -> list[dict]:
	"""Suppliers by name or ID, a page at a time from start; before anything is typed, the 20
	we deal with most lately."""
	_need()
	txt = (txt or "").strip()
	fields = ["name", "supplier_name", "supplier_group", "mobile_no", "on_hold"]
	if txt:
		like = f"%{txt}%"
		rows = frappe.get_list(
			"Supplier", filters={"disabled": 0}, or_filters=[["supplier_name", "like", like], ["name", "like", like], ["mobile_no", "like", like]],
			fields=fields, order_by="supplier_name asc", limit_start=max(cint(start), 0), limit_page_length=min(max(cint(limit), 1), 50),
		)
	else:
		recent = [r[0] for r in frappe.db.sql(
			"""select supplier from `tabPurchase Order` where docstatus < 2 and transaction_date >= %(since)s
			group by supplier order by max(modified) desc limit 20""",
			{"since": add_months(nowdate(), -6)},
		)]
		rows = frappe.get_list("Supplier", filters={"disabled": 0, "name": ("in", recent or [""])}, fields=fields, limit_page_length=20)
		rows.sort(key=lambda r: recent.index(r.name))
		if len(rows) < 20:
			rows += frappe.get_list(
				"Supplier", filters={"disabled": 0, "name": ("not in", recent or [""])}, fields=fields, order_by="modified desc", limit_page_length=20 - len(rows)
			)
	owed = _owed([r.name for r in rows])
	for r in rows:
		r.update(owed.get(r.name) or {})
	return rows


def _mine() -> list[str]:
	return [w["name"] for w in scope.my_warehouses()]


def _orders(name: str, whs: list[str]) -> list[dict]:
	if not frappe.has_permission(PO, "read") or not whs:
		return []
	from rx_ui.api.purchasing import _orders as orders

	labels = {w["name"]: w["label"] for w in scope.my_warehouses()}
	return [o for o in orders(whs, labels) if o["supplier"] == name]


def _deliveries(name: str, whs: list[str]) -> list[dict]:
	if not frappe.has_permission(PR, "read") or not whs:
		return []
	rows = frappe.get_list(
		PR,
		filters={"supplier": name, "docstatus": 1, "set_warehouse": ("in", whs)},
		fields=["name", "posting_date", "grand_total", "currency", "is_return", "per_billed", "supplier_delivery_note", "set_warehouse"],
		order_by="posting_date desc, creation desc",
		limit_page_length=RECENT,
	)
	rows = [r for r in rows if frappe.has_permission(PR, "read", doc=r.name)]  # the lines' cost centre too
	labels = {w["name"]: w["label"] for w in scope.my_warehouses()}
	return [
		{
			"name": r.name, "date": str(r.posting_date), "total": flt(r.grand_total), "currency": r.currency, "return": bool(r.is_return),
			"billed": flt(r.per_billed), "note": r.supplier_delivery_note, "warehouse": labels.get(r.set_warehouse, r.set_warehouse),
		}
		for r in rows
	]


def _invoices(name: str) -> list[dict]:
	if not frappe.has_permission(PI, "read"):
		return []
	today = nowdate()
	rows = frappe.get_list(
		PI,
		filters={"supplier": name, "docstatus": 1, "outstanding_amount": (">", 0)},
		fields=["name", "posting_date", "due_date", "grand_total", "outstanding_amount", "currency", "bill_no"],
		order_by="due_date asc, posting_date asc",
		limit_page_length=20,
	)
	return [
		{
			"name": r.name, "date": str(r.posting_date), "due": str(r.due_date) if r.due_date else None,
			"overdue": max(date_diff(today, r.due_date), 0) if r.due_date else 0, "total": flt(r.grand_total),
			"left": flt(r.outstanding_amount), "currency": r.currency, "bill_no": r.bill_no,
		}
		for r in rows
	]


def _prices(name: str) -> list[dict]:
	"""What we buy from them most (12 months, by amount on orders): the last price per stock
	unit, the different one before it and the change."""
	if not frappe.has_permission(PO, "read"):
		return []
	since = add_months(nowdate(), -12)
	top = frappe.db.sql(
		"""select i.item_code, max(i.item_name) item_name, max(i.stock_uom) uom, sum(i.base_net_amount) amount, sum(i.stock_qty) qty
		from `tabPurchase Order Item` i join `tabPurchase Order` o on o.name = i.parent
		where o.docstatus = 1 and o.supplier = %(s)s and o.transaction_date >= %(since)s
		group by i.item_code order by amount desc limit %(n)s""",
		{"s": name, "since": since, "n": TOP},
		as_dict=True,
	)
	out = []
	for t in top:
		hist = frappe.db.sql(
			"""select o.transaction_date d, i.base_net_rate / ifnull(nullif(i.conversion_factor, 0), 1) rate
			from `tabPurchase Order Item` i join `tabPurchase Order` o on o.name = i.parent
			where o.docstatus = 1 and o.supplier = %(s)s and i.item_code = %(i)s
			order by o.transaction_date desc, o.creation desc limit 12""",
			{"s": name, "i": t.item_code},
			as_dict=True,
		)
		r4 = lambda v: round(flt(v), 4)  # noqa: E731
		last = r4(hist[0].rate) if hist else 0
		before = next((r4(h.rate) for h in hist[1:] if abs(r4(h.rate) - last) > 0.0001), None)
		out.append({
			"item_code": t.item_code, "item_name": t.item_name, "uom": t.uom, "amount": flt(t.amount), "qty": flt(t.qty),
			"last": last, "last_date": str(hist[0].d) if hist else None, "before": before,
			"change": round((last - before) / before * 100, 1) if before else None,
			"history": [r4(h.rate) for h in reversed(hist)],
		})
	return out


@frappe.whitelist()
def card(name: str) -> dict:
	_need()
	s = frappe.get_doc("Supplier", name)
	s.check_permission("read")
	whs = _mine()
	owed = _owed([name])[name]
	bought = 0.0
	if frappe.has_permission(PO, "read"):
		bought = flt(frappe.db.sql(
			"""select sum(base_net_total) from `tabPurchase Order` where docstatus = 1 and supplier = %(s)s and transaction_date >= %(since)s""",
			{"s": name, "since": add_months(nowdate(), -12)},
		)[0][0])
	from rx_ui.api import payments, purchasing, receive, supplier_returns

	terms = s.payment_terms
	return {
		"name": s.name,
		"supplier_name": s.supplier_name,
		"group": s.supplier_group,
		"mobile_no": s.mobile_no,
		"email_id": s.email_id,
		"tax_id": s.tax_id,
		"terms": terms,
		"on_hold": bool(cint(s.on_hold)),
		"hold_type": s.hold_type,
		"owed": owed["owed"],
		"overdue": owed["overdue"],
		"bought": bought,
		"orders": _orders(name, whs),
		"deliveries": _deliveries(name, whs),
		"invoices": _invoices(name),
		"prices": _prices(name),
		"can_order": purchasing.can_use(),
		"can_receive": receive.can_use(),
		"can_return": supplier_returns.can_use(),
		"can_pay": payments.can_use(),
	}


# ---- a new supplier ------------------------------------------------------------------------------
def can_create(user: str | None = None) -> bool:
	return bool(frappe.has_permission("Supplier", "create", user=user or frappe.session.user))


def _default_group() -> str | None:
	g = frappe.db.get_single_value("Buying Settings", "supplier_group")
	if g and not frappe.db.get_value("Supplier Group", g, "is_group"):
		return g
	for name in ("Pharmaceutical", "Distributor", "Local"):
		if frappe.db.exists("Supplier Group", {"name": name, "is_group": 0}):
			return name
	return frappe.db.get_value("Supplier Group", {"is_group": 0}, "name", order_by="name")


@frappe.whitelist()
def new_supplier_context() -> dict:
	if not can_create():
		frappe.throw(_("You can't add suppliers."), frappe.PermissionError)
	return {"groups": frappe.get_all("Supplier Group", {"is_group": 0}, pluck="name", order_by="name"), "group": _default_group()}


@frappe.whitelist(methods=["POST"])
def create_supplier(values, allow_same_name: int = 0) -> dict:
	"""A new supplier (company or individual): its phone and email as the primary contact
	(ERPNext makes it), group, tax ID (TIN). A name like one already there asks first."""
	if not can_create():
		frappe.throw(_("You can't add suppliers."), frappe.PermissionError)
	v = frappe._dict(frappe.parse_json(values) if isinstance(values, str) else values)
	name = (v.supplier_name or "").strip()
	if not name:
		frappe.throw(_("Give the supplier's name."))
	if not frappe.utils.cint(allow_same_name):
		same = frappe.get_all("Supplier", {"supplier_name": ("like", f"%{name}%")}, ["name", "supplier_name"], limit=3)
		if same:
			return {"same_name": same}
	doc = frappe.new_doc("Supplier")
	doc.update(
		{
			"supplier_name": name[:140],
			"supplier_type": v.supplier_type if v.supplier_type in ("Company", "Individual") else "Company",
			"supplier_group": v.supplier_group or _default_group(),
			"country": frappe.db.get_default("country") or None,
			"tax_id": (v.tax_id or "").strip().upper() or None,
			"mobile_no": (v.mobile_no or "").strip() or None,
			"email_id": (v.email_id or "").strip() or None,
		}
	)
	doc.insert()
	return {"name": doc.name, "supplier_name": doc.supplier_name}
