"""Reports (rx_ui.api.reports): the definitions, the filters held to the person's own, a run.
bench --site <test-site> run-tests --module rx_ui.tests.test_reports
"""

import json
import unittest

import frappe

from rx_ui.api import reports as R

KEYS = {"key", "report", "label", "section"}


class TestReports(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_definitions(self):
		reg = R.registry()
		self.assertIn("stock-balance", reg)
		self.assertIn("sales-and-expenses", reg)  # rx_setup's own
		for d in reg.values():
			self.assertTrue(KEYS <= set(d), d.get("key"))
			self.assertIn(d["section"], R.SECTIONS, d["key"])
			self.assertTrue(frappe.db.exists("Report", d["report"]), d["report"])
			p = d.get("period")
			if p:
				self.assertIn(p.get("default"), R.PERIODS, d["key"])
			for f in d.get("filters") or []:
				self.assertIn(f["type"], ("link", "select", "check", "data", "date", "int"), f["fieldname"])

	def test_workspace_and_actions(self):
		from rx_ui import workspaces as W

		self.assertEqual(W.spaces_of({"key": "report/stock-balance", "section": "Reports"}), ["reports"])
		self.assertEqual(W.spaces_of({"key": "dashboard", "section": "Reports"}), ["reports"])
		keys = [a["key"] for a in R.actions()]
		self.assertIn("report/stock-balance", keys)

	def test_periods(self):
		for p in R.PERIODS:
			a, b = R._period(p)
			self.assertLessEqual(a, b, p)

	def test_warehouses_held(self):
		d = R.registry()["stock-balance"]
		f = R.resolve(d, {})
		mine = [c["value"] for c in R._scope_choices("warehouse")]
		self.assertEqual(sorted(f["warehouse"]), sorted(mine))
		with self.assertRaises(frappe.PermissionError):
			R.resolve(d, {"warehouse": ["Not Mine - X"]})
		with self.assertRaises(frappe.ValidationError):
			R.resolve(d, {"from_date": "2026-12-10", "to_date": "2026-12-01"})

	def test_run_and_cache(self):
		got = R.run("stock-balance", json.dumps({}), fresh=1)
		self.assertFalse(got["cached"])
		self.assertEqual([c["fieldname"] for c in got["columns"]][:2], ["item_name", "item_group"])
		self.assertAlmostEqual(got["totals"]["bal_val"], sum(r.get("bal_val") or 0 for r in got["rows"]), places=2)
		self.assertTrue(any(c["label"] == "Stock value" for c in got["cards"]))
		if got["rows"]:
			self.assertTrue(got["rows"][0]["_links"]["item_name"]["to"].startswith("/lookup?item="))
		again = R.run("stock-balance", json.dumps({}))
		self.assertTrue(again["cached"])
		s = R.run("sales-and-expenses", json.dumps({"group_by": "Day"}), fresh=1)
		self.assertEqual(s["mobile"][0], "period")
		self.assertTrue(s["cards"])

	def test_phase_one(self):
		reg = R.registry()
		for k in ("sales-analytics", "gross-profit", "debtors", "customer-sales", "sales-by-atc-group", "insurance-claims", "customer-statement"):
			self.assertIn(k, reg)
		self.assertEqual(R.run("customer-statement", "{}")["needs"], ["Customer"])  # not run until chosen
		gp = R.run("gross-profit", json.dumps({}), fresh=1)
		self.assertNotIn("currency", [c["fieldname"] for c in gp["columns"]])
		m = next(c for c in gp["cards"] if c.get("percent"))
		sales = sum(r["selling_amount"] for r in gp["rows"])
		if sales:
			self.assertAlmostEqual(m["value"], round(100 * sum(r["gross_profit"] for r in gp["rows"]) / sales, 1), places=1)
		d = R.run("debtors", json.dumps({}), fresh=1)
		self.assertEqual(d["chart"]["series"], ["Amount"])
		self.assertEqual(len(d["chart"]["rows"]), 5)  # one bar per age

	def test_phase_two(self):
		reg = R.registry()
		for k in ("expired-and-damaged", "stock-cover", "demand-forecast", "stock-usage", "count-variance", "stock-by-area", "items-by-location", "debt-write-offs"):
			self.assertIn(k, reg)
		self.assertEqual(reg["stock-cover"]["app"], "rx_stock")  # from rx_stock.ui_api.report_definitions
		d = reg["expired-and-damaged"]
		at_risk = R.resolve(d, {"view": "At risk"})
		self.assertNotIn("from_date", at_risk)  # the period is only for the other views
		self.assertEqual(at_risk["window"], 90)
		self.assertNotIn("window", R.resolve(d, {"view": "Written off"}))
		self.assertEqual(R.run("stock-by-area", "{}")["needs"], ["Warehouse"])
		self.assertNotIn("warehouse", R.resolve(reg["stock-usage"], {}))  # one warehouse: none means the report's own limit
		c = R.run("stock-cover", json.dumps({"view": "All"}), fresh=1)
		pts = [r["Days of Cover"] for r in (c["chart"] or {}).get("rows", [])]
		self.assertEqual(pts, sorted(pts))  # the shortest first
		for k in ("expired-and-damaged", "demand-forecast", "stock-usage", "count-variance"):
			self.assertIn("rows", R.run(k, "{}", fresh=1), k)

	def test_phase_three(self):
		reg = R.registry()
		for k in ("purchase-analytics", "purchase-register", "creditors", "supplier-price-comparison", "supplier-invoice-imports"):
			self.assertIn(k, reg)
			self.assertIn("rows", R.run(k, "{}", fresh=1), k)
		pr = R.run("purchase-register", "{}", fresh=1)
		names = [c["fieldname"] for c in pr["columns"]]
		self.assertNotIn("payable_account", names)
		self.assertFalse(any(str(r.get("voucher_type")) == "Total" or r.get("voucher_no") in (None, "") for r in pr["rows"]))  # its Total row is the screen's
		total = next(c for c in pr["cards"] if c["label"] == "Total")
		self.assertAlmostEqual(total["value"], sum(r.get("grand_total") or 0 for r in pr["rows"]), places=2)
		cr = R.run("creditors", "{}", fresh=1)
		self.assertEqual(len(cr["chart"]["rows"]), 5)
		self.assertTrue(cr["rows"][0]["_links"]["party"]["to"].startswith("/suppliers/") if cr["rows"] else True)

	def test_phase_four(self):
		reg = R.registry()
		for k in ("controlled-drug-register", "controlled-daily-consumption", "controlled-stock", "adr-register", "patient-vitals", "refills-due", "substitutions", "staff-access", "offline-batch-changes"):
			self.assertIn(k, reg)
			self.assertIn("rows", R.run(k, "{}", fresh=1), k)
		self.assertEqual(reg["adr-register"]["app"], "rx_care")
		adr = R.run("adr-register", "{}", fresh=1)
		if adr["rows"]:
			self.assertTrue(adr["rows"][0]["_links"]["report"]["to"].startswith("/adr/"))
		# a controlled drug's picker offers controlled drugs only
		for x in R.search("controlled-stock", "item_code", ""):
			self.assertTrue(frappe.db.get_value("Item", x["value"], "rx_controlled"))
		ob = R.resolve(reg["offline-batch-changes"], {})
		self.assertEqual(ob["status"], "Open")
		self.assertNotIn("status", R.resolve(reg["offline-batch-changes"], {"status": ""}))  # All

	def test_phase_five(self):
		reg = R.registry()
		keys = ["services-sold", "customer-requests", "pings", "forecast-accuracy"]
		if "rx_delivery" in frappe.get_installed_apps():
			keys += ["deliveries", "courier-performance", "pay-on-delivery-reconciliation"]
			self.assertEqual(reg["deliveries"]["app"], "rx_delivery")
			self.assertEqual(reg["deliveries"]["section"], "Delivery")
		for k in keys:
			self.assertIn(k, reg)
			self.assertIn("rows", R.run(k, "{}", fresh=1), k)
		# a service picker offers non-stock items only
		for x in R.search("services-sold", "item_code", ""):
			self.assertFalse(frappe.db.get_value("Item", x["value"], "is_stock_item"))
		# forecast accuracy by item: the group column opens the item ("@link")
		fa = R.run("forecast-accuracy", '{"group_by": "Item"}', fresh=1)
		for r in fa["rows"][:3]:
			if r.get("group"):
				self.assertTrue(r["_links"]["group"]["to"].startswith("/lookup?item="))
		cr = R.run("customer-requests", "{}", fresh=1)
		for r in cr["rows"][:3]:
			self.assertTrue(r["_links"]["name"]["to"].startswith("/requests/"))

	def test_tree_totals_count_the_top(self):
		rows = [{"indent": 0, "v": 10}, {"indent": 1, "v": 4}, {"indent": 1, "v": 6}]
		self.assertEqual(R.leaves(rows), [rows[0]])
		self.assertEqual(R.leaves([{"v": 1}, {"v": 2}]), [{"v": 1}, {"v": 2}])

	def test_sales_analytics_managers_only(self):
		from unittest.mock import patch

		d = R.registry()["sales-analytics"]
		with patch.object(R.scope, "my_branches", return_value=["Adenta"]):
			self.assertFalse(R._permitted(d))

	def test_cost_centres_held(self):
		from unittest.mock import patch

		d = R.registry()["gross-profit"]
		with patch.object(R.scope, "my_branches", return_value=["Adenta"]), patch.object(R.scope, "branch_cost_center", return_value="Adenta - RTL"):
			self.assertEqual(R.resolve(d, {})["cost_center"], ["Adenta - RTL"])
			with self.assertRaises(frappe.PermissionError):
				R.resolve(d, {"cost_center": ["Main - RTL"]})

	def test_unknown_and_refused(self):
		with self.assertRaises(frappe.PermissionError):
			R.get("no-such-report")
		clerk = "rxui-reports-clerk@example.com"
		if not frappe.db.exists("User", clerk):
			frappe.get_doc({"doctype": "User", "email": clerk, "first_name": "Clerk", "send_welcome_email": 0}).insert(ignore_permissions=True)
		frappe.set_user(clerk)
		self.assertFalse(R.can_use())
