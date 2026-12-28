"""Settings (rx_ui.api.settings): every Rx Setup Settings section is here (or on its own screen:
price rules, markups, credit groups), the platform ones under Advanced for the administrator only,
with no password or licence key ever drawn; tables edited row by row (rows added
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

	def test_every_section_has_a_place(self):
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
			if n and k not in ELSEWHERE and k not in S.CONTINUES and levels.get(k, "business") != "status":
				self.assertIn(k, shown, f"{k} isn't in Settings")

	def test_platform_for_the_administrator_only(self):
		got = S.index()
		adv = [g for g in got["groups"] if g["advanced"]]
		self.assertEqual(len(adv), 1)
		keys = {s["key"] for s in adv[0]["sections"]}
		self.assertTrue({"sb_company", "sb_features", "sb_email", "sb_backups"} <= keys)
		self.assertTrue(all(s["editable"] for s in adv[0]["sections"]))
		owner = "rxui-settings-owner@example.com"
		if not frappe.db.exists("User", owner):
			frappe.get_doc({"doctype": "User", "email": owner, "first_name": "Owner", "send_welcome_email": 0}).insert(ignore_permissions=True)
		u = frappe.get_doc("User", owner)
		u.set("roles", [{"role": "Rx Setup Manager"}])
		u.save(ignore_permissions=True)
		frappe.set_user(owner)
		self.assertFalse([g for g in S.index()["groups"] if g["advanced"]])
		with self.assertRaises(frappe.PermissionError):
			S.section("sb_email")
		with self.assertRaises(frappe.PermissionError):
			S.save("sb_features", json.dumps({"feature_chat": 0}))
		self.assertTrue(S.section("sb_pricing")["editable"])  # their own still opens

	def test_no_password_or_licence_key(self):
		for key in ("sb_email", "sb_rxlabel"):
			got = S.section(key)
			names = {f["fieldname"] for f in got["fields"]}
			self.assertFalse(names & {"email_password", "rxlabel_license_key"})
			self.assertFalse(set(got["values"]) & {"email_password", "rxlabel_license_key"})
		email = next(s for g in S.index()["groups"] for s in g["sections"] if s["key"] == "sb_email")
		self.assertIn("never shown here", email["description"])

	def test_endpoints_callable_from_the_page(self):
		for fn in (S.index, S.section, S.save, S.search_link):
			self.assertIn(fn, frappe.whitelisted, f"{fn.__name__} isn't callable from the page")
		self.assertNotIn(S._may_see, frappe.whitelisted)

	def test_platform_tables_open(self):
		got = S.section("sb_warehouses")
		self.assertIn("warehouse_types", {f["fieldname"] for f in got["fields"]})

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

	def test_desk_only_options_linked(self):
		"""What the page can't draw is linked to the desk form at the option; never a password."""
		got = {s["key"]: s["in_desk"] for g in S.index()["groups"] for s in g["sections"]}
		names = {k: {d["fieldname"] for d in v} for k, v in got.items()}
		self.assertIn("pos_next_settings", names["sb_pos"])
		self.assertTrue({"form_views", "use_edition_preset"} <= names["sb_item_form"])
		self.assertIn("home_tiles", names["sb_home_tiles"])
		self.assertIn("home_widgets", names["sb_home_dashboard"])
		self.assertIn("last_drift_check", names["sb_drift"])
		every = [d for k, v in got.items() if not k.startswith(S.RXP) for d in v]  # RxPharmily's: its own form (test_settings_rxpharmily)
		self.assertTrue(all(d["url"] == f"{S.DESK}#{d['fieldname']}" for d in every))
		self.assertFalse({d["fieldname"] for d in every} & {"email_password", "rxlabel_license_key", "backup_status", "purchase_flow_custom"})
		form_views = next(d for d in got["sb_item_form"] if d["fieldname"] == "form_views")
		self.assertIn("Fields", form_views["label"])

	def test_every_option_drawn_or_linked(self):
		"""Each visible option of a section shown here is drawn, or linked to the desk, or left out
		on purpose (passwords, the desk's own drawings)."""
		shown = {k for _g, ks in S.GROUPS for k in ks}
		secs = S._sections()
		cur = None
		for df in frappe.get_meta("Rx Setup Settings").fields:
			if df.fieldtype == "Section Break":
				cur = df.fieldname if df.fieldname in shown else S.CONTINUES.get(df.fieldname) if S.CONTINUES.get(df.fieldname) in shown else None
				continue
			if not cur or df.hidden or df.fieldtype in S.NOT_LINKED:
				continue
			placed = {f.fieldname for f in secs[cur]["fields"]} | {d["fieldname"] for d in secs[cur]["in_desk"]}
			self.assertIn(df.fieldname, placed, f"{cur}/{df.fieldname} is neither drawn nor linked")
