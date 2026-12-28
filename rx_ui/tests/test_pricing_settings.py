"""Pricing (rx_ui.api.pricing) and Settings (rx_ui.api.settings), both on rx_setup.
bench --site <test-site> run-tests --module rx_ui.tests.test_pricing_settings
"""

import json
import unittest
from unittest.mock import patch

import frappe

from rx_ui.api import pricing as P
from rx_ui.api import settings as S


class TestSettings(unittest.TestCase):
	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_groups_name_real_sections(self):
		have = S._sections()
		for _label, keys in S.GROUPS:
			for k in keys:
				if k.startswith(S.RXP):
					continue  # shown when rx_pharmily is on and connected (test_settings_rxpharmily)
				self.assertIn(k, have, k)
		self.assertTrue(S.AFTER_APPLY <= set(have))

	def test_every_field_has_a_type(self):
		for s in S._sections().values():
			for df in s["fields"]:
				self.assertIn(df.fieldtype, S.TYPES, df.fieldname)

	def test_index_lists_fields_without_values(self):
		idx = S.index()
		sec = idx["groups"][0]["sections"][0]
		self.assertTrue(sec["fields"])
		self.assertNotIn("values", sec)

	def test_save_only_touches_its_section(self):
		before = frappe.db.get_single_value(S.SETTINGS, "pricing_price_list")
		out = S.save("sb_printing_receipts", json.dumps({"receipt_footer": "Thanks", "pricing_price_list": "Nope"}))
		self.assertEqual(out["values"]["receipt_footer"], "Thanks")
		self.assertEqual(frappe.db.get_single_value(S.SETTINGS, "pricing_price_list"), before)

	def test_refused_without_a_level(self):
		with patch.object(S, "can_use", return_value=False):
			with self.assertRaises(frappe.PermissionError):
				S.section("sb_pos_screen")

	def test_refused_outside_the_sections_level(self):
		with patch.object(S, "_levels", return_value={"accounts"}):
			with self.assertRaises(frappe.PermissionError):
				S.save("sb_printing_receipts", json.dumps({"receipt_footer": "x"}))


class TestCompanyDetails(unittest.TestCase):
	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		frappe.clear_document_cache(S.SETTINGS, S.SETTINGS)

	def test_logo_in_business_section(self):
		if not frappe.get_meta(S.SETTINGS).has_field("company_logo"):
			self.skipTest("rx_setup without the company logo")
		sec = S.section("sb_company_details")
		logo = next(f for f in sec["fields"] if f["fieldname"] == "company_logo")
		self.assertEqual(logo["type"], "image")
		got = S.save("sb_company_details", json.dumps({"company_logo": "/files/co-logo.png"}))
		self.assertEqual(got["values"]["company_logo"], "/files/co-logo.png")
		with self.assertRaises(frappe.ValidationError):  # private files don't print
			S.save("sb_company_details", json.dumps({"company_logo": "/private/files/x.png"}))
		self.assertIsNone(S.save("sb_company_details", json.dumps({"company_logo": None}))["values"]["company_logo"])


class TestPricing(unittest.TestCase):
	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_rule_add_change_remove(self):
		n = len(P.overview()["rules"])
		pl = frappe.get_all("Price List", filters={"selling": 1}, pluck="name", limit=1)[0]
		rules = P.save_rule(json.dumps({"price_list": pl, "markup": 1.2}))["rules"]
		self.assertEqual(len(rules), n + 1)
		idx = rules[-1]["idx"]
		rules = P.save_rule(json.dumps({"price_list": pl, "markup": 1.5}), idx)["rules"]
		self.assertEqual(rules[-1]["markup"], 1.5)
		self.assertEqual(len(P.remove_rule(idx)["rules"]), n)

	def test_bad_markup_refused_by_rx_setup(self):
		pl = frappe.get_all("Price List", filters={"selling": 1}, pluck="name", limit=1)[0]
		with self.assertRaises(frappe.ValidationError):
			P.save_rule(json.dumps({"price_list": pl, "markup": 0.5}))

	def test_rules_need_the_business_level(self):
		with patch.object(P, "can_rules", return_value=False):
			with self.assertRaises(frappe.PermissionError):
				P.remove_rule(1)

	def test_price_list_on_off(self):
		P.new_price_list("_RxUI Test List", 1, 0)
		names = {l["name"]: l for l in P.price_lists()}
		self.assertTrue(names["_RxUI Test List"]["enabled"])
		P.set_price_list_enabled("_RxUI Test List", 0)
		self.assertFalse({l["name"]: l for l in P.price_lists()}["_RxUI Test List"]["enabled"])


class TestMarkups(unittest.TestCase):
	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def _group(self):
		return frappe.get_all("Item Group", {"is_group": 0}, pluck="name", limit=1)[0]

	def test_rows_for_one_price_list_shown_and_saved(self):
		g = self._group()
		pl = frappe.get_all("Price List", filters={"selling": 1}, pluck="name", limit=1)[0]
		out = P.save_markups(1.4, json.dumps([{"item_group": g, "price_list": pl, "markup": 1.2}, {"item_group": g, "price_list": "", "markup": 1.5}]), "max")
		self.assertIn({"item_group": g, "price_list": pl, "markup": 1.2}, out["rows"])
		self.assertIn({"item_group": g, "price_list": "", "markup": 1.5}, out["rows"])
		gp = {(r.item_group, r.price_list or ""): r.gross_profit for r in frappe.get_single("Rx Setup Settings").pricing_groups}
		self.assertAlmostEqual(gp[(g, pl)], 16.67, places=1)

	def test_same_group_twice_for_a_list_refused(self):
		g = self._group()
		with self.assertRaises(frappe.ValidationError):
			P.save_markups(1.4, json.dumps([{"item_group": g, "price_list": "", "markup": 1.2}] * 2))
