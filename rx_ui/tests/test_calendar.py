"""The Calendar (rx_ui.api.calendar): open requests and refills on their days, and events
people make, move and delete — their own only, a System Manager's any.

bench --site <test-site> run-tests --module rx_ui.tests.test_calendar
"""

import unittest

import frappe
from frappe.utils import add_days, nowdate

from rx_ui.api import calendar as C

TAG = "rxui-cal-test"


class TestCalendar(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def tearDown(self):
		frappe.set_user("Administrator")
		for n in frappe.get_all("Event", {"subject": ("like", f"{TAG}%")}, pluck="name"):
			frappe.delete_doc("Event", n, force=1, ignore_permissions=True)
		frappe.db.commit()

	def test_range_and_kinds(self):
		got = C.get(add_days(nowdate(), -10), add_days(nowdate(), 30))
		self.assertIn("event", got["kinds"])
		for x in got["items"]:
			self.assertIn(x["kind"], ("request", "refill", "event"))
			if x["kind"] == "request":
				self.assertTrue(x["to"].startswith("/requests/"))
				self.assertIn(x["status"], ("Open", "Ready", "Partly Fulfilled"))
			if x["kind"] == "refill":
				self.assertTrue(x["to"].startswith("/medication/"))
		with self.assertRaises(frappe.ValidationError):
			C.get(nowdate(), add_days(nowdate(), 200))

	def test_make_move_delete(self):
		day = add_days(nowdate(), 3)
		n = C.save_event({"subject": f"{TAG} visit", "date": day, "from_time": "10:00", "to_time": "11:30", "everyone": 0, "colour": "green"})["name"]
		e = frappe.get_doc("Event", n)
		self.assertEqual(e.event_type, "Private")
		self.assertEqual(C._colour(e.color), "green")
		mine = [x for x in C.get(nowdate(), add_days(nowdate(), 7))["items"] if x["name"] == n]
		self.assertEqual(len(mine), 1)
		self.assertEqual((mine[0]["from_time"], mine[0]["to_time"]), ("10:00", "11:30"))
		# a drag to another day keeps its times
		C.move_event(n, add_days(day, 2))
		e.reload()
		self.assertEqual(str(e.starts_on), f"{add_days(day, 2)} 10:00:00")
		# all day, over two days
		C.save_event({"name": n, "subject": f"{TAG} count", "date": day, "to_date": add_days(day, 1), "all_day": 1, "everyone": 1})
		e.reload()
		self.assertEqual((e.event_type, e.all_day, str(e.ends_on)), ("Public", 1, f"{add_days(day, 1)} 23:59:59"))
		with self.assertRaises(frappe.ValidationError):
			C.save_event({"name": n, "subject": f"{TAG} x", "date": day, "from_time": "11:00", "to_time": "10:00"})
		C.delete_event(n)
		self.assertFalse(frappe.db.exists("Event", n))

	def test_only_the_maker_changes_it(self):
		n = C.save_event({"subject": f"{TAG} public", "date": nowdate(), "all_day": 1, "everyone": 1})["name"]
		frappe.db.commit()
		other = "rxui-cal-other@example.com"
		if not frappe.db.exists("User", other):
			frappe.get_doc({"doctype": "User", "email": other, "first_name": "Cal", "send_welcome_email": 0, "roles": [{"role": "Desk User"}]}).insert(ignore_permissions=True)
		frappe.set_user(other)
		seen = [x for x in C.get(nowdate(), nowdate())["items"] if x["name"] == n]
		self.assertEqual(len(seen), 1)
		self.assertFalse(seen[0]["can_edit"])
		with self.assertRaises(frappe.PermissionError):
			C.move_event(n, add_days(nowdate(), 1))
		with self.assertRaises(frappe.PermissionError):
			C.delete_event(n)
