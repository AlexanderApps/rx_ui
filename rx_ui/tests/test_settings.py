"""Settings (rx_ui.api.settings): every Rx Setup Settings section but the platform ones is here
(or on its own screen: price rules, markups, credit groups); tables edited row by row (rows added
and taken out, a fixed list's ticks only, required columns); a flow fills its ticks, also those
kept in another section. Rolled back.
bench --site <test-site> run-tests --module rx_ui.tests.test_settings
"""

import json
import unittest

import frappe

from rx_ui.api import settings as S

ELSEWHERE = {"sb_pricing_rules", "sb_pricing_groups", "sb_credit_customers_tables", "sb_printing_tables"}


class TestSettings(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.db.rollback()

	def test_every_section_but_platform(self):
		from rx_setup.ui_api.levels import section_levels

		levels = section_levels()
		shown = {k for _g, ks in S.GROUPS for k in ks}
		sections, cur = {}, None
		for df in frappe.get_meta("Rx Setup Settings").fields:
			if df.fieldtype == "Section Break":
				cur = df.fieldname
				sections[cur] = 0
			elif cur and df.fieldtype in S.TYPES and not df.hidden:
				sections[cur] += 1  # sections with options only
		for k, n in sections.items():
			if n and k not in ELSEWHERE and levels.get(k, "business") not in ("platform", "status"):
				self.assertIn(k, shown, f"{k} isn't in Settings")

	def test_table_rows_added_and_taken_out(self):
		rows = S.section("sb_stock_tables")["values"]["item_groups"]
		out = S.save("sb_stock_tables", json.dumps({"item_groups": rows[1:] + [{"item_group_name": "QA Group"}, {"item_group_name": ""}]}))
		self.assertEqual([r["item_group_name"] for r in out["values"]["item_groups"]], [r["item_group_name"] for r in rows[1:]] + ["QA Group"])

	def test_fixed_list_ticks_only(self):
		u = S.section("sb_uom_units")["values"]["uom_units"]
		if not u:
			self.skipTest("no units")
		first = {**u[0], "enabled": 0 if u[0]["enabled"] else 1, "uom": "Changed"}
		v = S.save("sb_uom_units", json.dumps({"uom_units": [first]}))["values"]["uom_units"]
		self.assertEqual(len(v), len(u))
		self.assertEqual((v[0]["uom"], v[0]["enabled"]), (u[0]["uom"], first["enabled"]))

	def test_required_column(self):
		rules = S.section("sb_printing")["values"]["print_rules"]
		with self.assertRaises(frappe.ValidationError):
			S.save("sb_printing", json.dumps({"print_rules": rules + [{"letterhead": "Full", "heading": "x"}]}))

	def test_flow_fills_ticks_in_other_sections(self):
		f = next(f for f in S.section("sb_purchasing")["fields"] if f["fieldname"] == "purchase_flow")
		self.assertIn("Direct invoice", f["fills"])
		S.save("sb_purchasing", json.dumps({"purchase_flow": "Direct invoice"}))
		self.assertEqual(frappe.db.get_single_value("Rx Setup Settings", "buy_approval"), f["fills"]["Direct invoice"]["buy_approval"])
