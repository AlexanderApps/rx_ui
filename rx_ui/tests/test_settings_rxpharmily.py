"""Settings → RxPharmily (rx_ui.api.settings, rxp:… keys): shown when rx_pharmily is installed and
switched on; a Connection card (status only; connecting stays on the desk); Prices and MediScope
once connected, saved through RxPharmily Settings' own checks and permission. The token and the
facility id are never sent. Rolled back.
bench --site <test-site> run-tests --module rx_ui.tests.test_settings_rxpharmily
"""

import json
import unittest
from unittest.mock import patch

import frappe

from rx_ui.api import settings as S

D = "RxPharmily Settings"


def _group():
	return next((g for g in S.index()["groups"] if g["label"] == "RxPharmily"), None)


class TestSettingsRxPharmily(unittest.TestCase):
	def setUp(self):
		if "rx_pharmily" not in frappe.get_installed_apps():
			self.skipTest("rx_pharmily isn't installed")
		frappe.set_user("Administrator")
		self.on = patch("rx_pharmily.config.switched_on", return_value=True)
		self.on.start()
		patch("rx_pharmily.ui_api.switched_on", return_value=True).start()

	def tearDown(self):
		patch.stopall()
		frappe.set_user("Administrator")
		frappe.db.rollback()
		frappe.clear_document_cache(D, D)

	def _connect(self):
		frappe.db.set_single_value(D, {"status": "Connected", "facility_name": "QA Facility", "connection_email": "erp@qa.test", "facility_id": "secret-facility-id"})
		frappe.clear_document_cache(D, D)

	def test_not_connected_shows_the_connection_only(self):
		frappe.db.set_single_value(D, {"status": "Not connected"})
		frappe.clear_document_cache(D, D)
		g = _group()
		self.assertEqual([s["key"] for s in g["sections"]], ["rxp:connection"])
		card = g["sections"][0]
		self.assertTrue(card["info"])
		self.assertFalse(card["editable"])
		self.assertEqual(card["in_desk"][0]["url"], "/app/rxpharmily-settings")
		self.assertEqual(g["desk_url"], "/app/rxpharmily-settings")

	def test_connected_shows_prices_and_mediscope(self):
		self._connect()
		g = _group()
		self.assertEqual([s["key"] for s in g["sections"]], ["rxp:connection", "rxp:sb_prices", "rxp:sb_mediscope"])
		self.assertIn("QA Facility", g["sections"][0]["description"])
		prices = S.section("rxp:sb_prices")
		self.assertEqual({f["fieldname"] for f in prices["fields"]}, {"enabled", "price_list"})  # read-only times aren't drawn
		self.assertEqual({f["fieldname"] for f in S.section("rxp:sb_mediscope")["fields"]}, {"mediscope_enabled", "mediscope_roles", "mediscope_ask_roles"})

	def test_switched_off_hides_the_group(self):
		self._connect()
		patch.stopall()
		with patch("rx_pharmily.ui_api.switched_on", return_value=False):
			self.assertIsNone(_group())
			with self.assertRaises(frappe.ValidationError):  # not one of the sections shown
				S.section("rxp:sb_prices")

	def test_never_the_token_or_facility_id(self):
		self._connect()
		frappe.db.set_single_value(D, "refresh_token", "x")  # stored encrypted; never read here
		blob = json.dumps([S.index(), S.section("rxp:connection"), S.section("rxp:sb_prices"), S.section("rxp:sb_mediscope")], default=str)
		self.assertNotIn("secret-facility-id", blob)
		self.assertNotIn("refresh_token", blob)
		self.assertNotIn("facility_id", blob)

	def test_saved_through_its_own_checks(self):
		self._connect()
		pl = frappe.get_all("Price List", {"selling": 1, "enabled": 1}, pluck="name", limit=1)[0]
		r = S.save("rxp:sb_prices", json.dumps({"enabled": 1, "price_list": pl}))
		self.assertEqual(r["values"]["price_list"], pl)
		buying = frappe.get_all("Price List", {"selling": 0, "buying": 1}, pluck="name", limit=1)
		if buying:
			with self.assertRaises(frappe.ValidationError):  # RxPharmily Settings: a selling list only
				S.save("rxp:sb_prices", json.dumps({"price_list": buying[0]}))
		self.assertTrue(all(r["value"] in frappe.get_all("Price List", {"selling": 1}, pluck="name") for r in S.search_link("rxp:sb_prices", "price_list")))

	def test_connection_card_never_saves(self):
		self._connect()
		with self.assertRaises(frappe.PermissionError):
			S.save("rxp:connection", "{}")

	def test_write_permission_needed(self):
		self._connect()
		with patch("frappe.has_permission", side_effect=lambda dt=None, ptype="read", *a, **k: ptype == "read"):
			self.assertFalse(S.section("rxp:sb_prices")["editable"])
			with self.assertRaises(frappe.PermissionError):
				S.save("rxp:sb_prices", json.dumps({"enabled": 0}))
