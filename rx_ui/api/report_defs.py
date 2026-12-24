"""ERPNext's own reports in RxPharm Plus. The domain apps' reports are defined in their own
ui_api (rx_setup.ui_api.reports, rx_stock.ui_api…); rx_ui may use ERPNext directly, so its
reports are defined here. The keys are rx_ui.api.reports' contract.
"""

from __future__ import annotations

from frappe import _


def definitions() -> list[dict]:
	return [
		{
			"report": "Stock Balance",
			"key": "stock-balance",
			"label": _("Stock balance"),
			"description": _("What's in stock and what it's worth, with what came in and went out over the period"),
			"section": "Stock",
			"period": {"from": "from_date", "to": "to_date", "default": "last_30"},
			"filters": [
				{"fieldname": "warehouse", "label": _("Warehouse"), "type": "link", "options": "Warehouse", "scope": "warehouse", "multi": True},
				{"fieldname": "item_group", "label": _("Item group"), "type": "link", "options": "Item Group"},
				{"fieldname": "item_code", "label": _("Item"), "type": "link", "options": "Item", "multi": True},
			],
			"fixed": {"company": "@company", "valuation_field_type": "Currency"},
			"columns": ["item_name", "item_group", "warehouse", "bal_qty", "bal_val", "in_qty", "in_val", "out_qty", "out_val", "val_rate"],
			"chart": {"type": "bar", "x": "item_group", "y": "bal_val", "label": _("Stock value by item group"), "top": 10, "horizontal": True},
			"cards": [
				{"label": _("Stock value"), "column": "bal_val", "agg": "sum"},
				{"label": _("Items in stock"), "column": "item_code", "agg": "count", "where": "bal_qty"},
				{"label": _("Came in (value)"), "column": "in_val", "agg": "sum"},
				{"label": _("Went out (value)"), "column": "out_val", "agg": "sum"},
			],
			"totals": ["bal_val", "in_val", "out_val"],
			"links": {"item_name": ["Item", "item_code"]},
			"mobile": ["item_name", "bal_qty", "bal_val"],
			"money": ["in_val", "out_val"],
		},
		{
			"report": "Sales Analytics",
			"key": "sales-analytics",
			"label": _("Sales analytics"),
			"description": _("Sales value week by week, month by month, by item group, item, customer or customer group"),
			"section": "Sales",
			"unrestricted_only": True,  # it has no branch filter: managers of the whole business only
			"period": {"from": "from_date", "to": "to_date", "default": "this_year"},
			"filters": [
				{"fieldname": "range", "label": _("Each"), "type": "select", "default": "Monthly", "tabs": True, "options": [
					{"value": "Weekly", "label": _("Week")},
					{"value": "Monthly", "label": _("Month")},
					{"value": "Quarterly", "label": _("Quarter")},
					{"value": "Yearly", "label": _("Year")},
				]},
				{"fieldname": "tree_type", "label": _("By"), "type": "select", "default": "Item Group", "options": [
					{"value": "Item Group", "label": _("Item group")},
					{"value": "Item", "label": _("Item")},
					{"value": "Customer", "label": _("Customer")},
					{"value": "Customer Group", "label": _("Customer group")},
				]},
			],
			"fixed": {"company": "@company", "doc_type": "Sales Invoice", "value_quantity": "Value"},
			"chart": "report",
			"cards": [
				{"label": _("Sales"), "column": "total", "agg": "sum"},
			],
			"totals": True,
			"links": {"entity": "@tree_type"},
			"money": ["@numbers"],
			"mobile": ["entity", "total"],
		},
		{
			"report": "Gross Profit",
			"key": "gross-profit",
			"label": _("Gross profit"),
			"description": _("What sold, what it cost and the margin, by item group, item, customer or month"),
			"section": "Sales",
			"period": {"from": "from_date", "to": "to_date", "default": "this_month"},
			"filters": [
				{"fieldname": "group_by", "label": _("By"), "type": "select", "default": "Item Group", "tabs": True, "options": [
					{"value": "Item Group", "label": _("Item group")},
					{"value": "Item Code", "label": _("Item")},
					{"value": "Customer", "label": _("Customer")},
					{"value": "Monthly", "label": _("Month")},
				]},
				{"fieldname": "cost_center", "label": _("Branch"), "type": "link", "options": "Cost Center", "scope": "cost_center", "multi": True},
				{"fieldname": "item_group", "label": _("Item group"), "type": "link", "options": "Item Group"},
				{"fieldname": "include_returned_invoices", "label": _("Net of returns"), "type": "check", "default": 1},
			],
			"fixed": {"company": "@company"},
			"hide": ["currency"],
			"chart": {"type": "bar", "x": "@first", "y": "gross_profit", "label": _("Gross profit"), "top": 10, "horizontal": True},
			"cards": [
				{"label": _("Sales"), "column": "selling_amount", "agg": "sum"},
				{"label": _("Cost"), "column": "buying_amount", "agg": "sum"},
				{"label": _("Gross profit"), "column": "gross_profit", "agg": "sum"},
				{"label": _("Margin"), "agg": "ratio", "num": "gross_profit", "den": "selling_amount"},
			],
			"totals": ["qty", "selling_amount", "buying_amount", "gross_profit"],
			"links": {"item_code": "Item", "customer": "Customer"},
			"mobile": ["@first", "selling_amount", "gross_profit"],
		},
		{
			"report": "Accounts Receivable Summary",
			"key": "debtors",
			"label": _("Debtors"),
			"description": _("Who owes what, and for how long: each customer's balance by age"),
			"section": "Money",
			"filters": [
				{"fieldname": "report_date", "label": _("As on"), "type": "date", "default": "@today"},
				{"fieldname": "cost_center", "label": _("Branch"), "type": "link", "options": "Cost Center", "scope": "cost_center", "multi": True},
				{"fieldname": "customer_group", "label": _("Customer group"), "type": "link", "options": "Customer Group"},
			],
			"fixed": {"company": "@company", "party_type": "Customer", "ageing_based_on": "Due Date", "range": "30, 60, 90, 120"},
			"columns": ["party", "invoiced", "paid", "credit_note", "outstanding", "range1", "range2", "range3", "range4", "range5", "customer_group"],
			"chart": {"type": "bar", "columns": ["range1", "range2", "range3", "range4", "range5"], "label": _("Owed, by age")},
			"cards": [
				{"label": _("Owed"), "column": "outstanding", "agg": "sum"},
				{"label": _("Customers owing"), "column": "party", "agg": "count", "where": "outstanding"},
				{"label": _("91–120 days"), "column": "range4", "agg": "sum"},
				{"label": _("Over 120 days"), "column": "range5", "agg": "sum"},
			],
			"totals": ["invoiced", "paid", "credit_note", "outstanding", "range1", "range2", "range3", "range4", "range5"],
			"links": {"party": "Customer"},
			"mobile": ["party", "outstanding", "range4"],
		},
	]
