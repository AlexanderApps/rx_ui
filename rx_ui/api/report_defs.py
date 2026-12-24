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
	]
