"""Transfers: requests to approve, my branches' own requests, approval before sending
(rx_ui.api.transfers on rx_setup.transfer_requests). Needs the test site's branches and staff.
bench --site <test-site> run-tests --module rx_ui.tests.test_transfer_requests
"""

import unittest
from unittest.mock import patch

import frappe
from frappe.utils import add_days, nowdate

from rx_ui.api import transfers as UT

ASKER, APPROVER, SENDER = "pa@rxtest.com", "bm@rxtest.com", "pk@rxtest.com"
TO, FROM = "Adenta Retail - RTL", "Kumasi Retail - RTL"


def _item() -> str:
	"""An item the sending branch stocks (any first item may be another company's test item,
	which the asker can't read)."""
	held = frappe.get_all("Bin", {"warehouse": FROM, "actual_qty": (">", 0)}, pluck="item_code", limit=20)
	for code in held:
		if frappe.db.get_value("Item", code, ["disabled", "has_variants"]) == (0, 0):
			return code
	return frappe.get_all("Item", {"disabled": 0, "is_stock_item": 1, "has_variants": 0, "name": ("not like", "\\_Test%")}, pluck="name", limit=1)[0]


class TestRequests(unittest.TestCase):
	def setUp(self):
		if not UT._tr() or not all(frappe.db.exists("User", u) for u in (ASKER, APPROVER, SENDER)) or not frappe.db.exists("Warehouse", FROM):
			self.skipTest("needs rx_setup's transfer requests and the test site's branches")
		frappe.db.set_single_value("Rx Setup Settings", "transfer_approval", 1)
		item = _item()
		frappe.set_user(ASKER)
		d = frappe.get_doc(
			{
				"doctype": "Material Request",
				"material_request_type": "Material Transfer",
				"company": frappe.db.get_value("Warehouse", TO, "company"),
				"schedule_date": add_days(nowdate(), 2),
				"set_warehouse": TO,
				"set_from_warehouse": FROM,
				"items": [{"item_code": item, "qty": 1, "warehouse": TO, "from_warehouse": FROM, "schedule_date": add_days(nowdate(), 2)}],
			}
		)
		d.insert()
		d.submit()
		self.name = d.name

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_waits_for_the_sending_branchs_manager(self):
		frappe.set_user(ASKER)
		asked = {r["name"]: r for r in UT.overview()["asked"]}
		self.assertEqual(asked[self.name]["state"], "Waiting for Approval")
		self.assertTrue(asked[self.name]["can_stop"])
		frappe.set_user(SENDER)
		o = UT.overview()
		self.assertNotIn(self.name, [r["name"] for r in o["to_send"]])
		waiting = {r["name"]: r for r in o["to_approve"]}
		self.assertFalse(waiting[self.name]["can_decide"])
		r = UT.request(self.name)
		self.assertFalse(r["can_send"])
		frappe.set_user(APPROVER)
		self.assertTrue({r["name"]: r for r in UT.overview()["to_approve"]}[self.name]["can_decide"])
		self.assertGreaterEqual(UT.counts()["to_approve"], 1)

	def test_approved_then_to_send_declined_then_listed_with_why(self):
		from rx_setup import transfer_requests as TR

		frappe.set_user(APPROVER)
		TR.approve(self.name)
		frappe.set_user(SENDER)
		self.assertIn(self.name, [r["name"] for r in UT.overview()["to_send"]])
		self.assertTrue(UT.request(self.name)["can_send"])
		frappe.set_user(APPROVER)
		TR.decline(self.name, "Short ourselves")
		frappe.set_user(ASKER)
		r = {x["name"]: x for x in UT.overview()["asked"]}[self.name]
		self.assertEqual((r["state"], r["reason"], r["can_reopen"]), ("Declined", "Short ourselves", False))
		# the request's own page (Request stock) says so too
		from rx_ui.forms import REGISTRY

		note = REGISTRY["material_request"].note(frappe.get_doc("Material Request", self.name))
		self.assertEqual(note["tone"], "red")
		self.assertIn("Short ourselves", note["text"])

	def test_waiting_note_on_the_request(self):
		from rx_ui.forms import REGISTRY

		note = REGISTRY["material_request"].note(frappe.get_doc("Material Request", self.name))
		self.assertEqual(note["tone"], "amber")


class TestFromAStoreWithoutABranch(TestRequests):
	"""A request to a store that belongs to no branch (the company's Main Stores)."""

	def _no_branch(self):
		from rx_setup import transfer_requests as TR
		from rx_setup import transfers as T
		from rx_setup.ui_api import transfers as UI_T  # imported before patching: it must keep the real one

		real = T.branch_of
		fake = lambda w: None if w == FROM else real(w)  # noqa: E731
		# rx_ui asks through rx_setup.ui_api; rx_setup's own rules through transfer_requests
		return patch.object(UI_T, "branch_of", side_effect=fake), patch.object(TR, "branch_of", side_effect=fake)

	def test_listed_and_stopped_by_the_asker(self):
		from rx_setup import transfer_requests as TR

		a, b = self._no_branch()
		with a, b:
			frappe.set_user(ASKER)
			r = {x["name"]: x for x in UT.overview()["asked"]}.get(self.name)
			self.assertIsNotNone(r)
			self.assertTrue(r["from_label"])
			self.assertTrue(r["can_stop"])
			self.assertEqual(TR.stop(self.name), "Stopped")
			self.assertNotEqual(TR.reopen(self.name), "Stopped")

	# the tests above are about requests between branches
	test_waits_for_the_sending_branchs_manager = None
	test_approved_then_to_send_declined_then_listed_with_why = None
	test_waiting_note_on_the_request = None

	def test_pick_list_then_confirm_picked_and_send(self):
		"""Request → pick list (it decides what's sent) → confirm picked & send → recall takes it back."""
		from rx_setup import transfer_requests as TR

		frappe.set_user(APPROVER)
		TR.approve(self.name)
		frappe.set_user(SENDER)
		if not frappe.has_permission("Pick List", "create"):
			self.skipTest("the sender can't make pick lists")
		self.assertEqual([a["key"] for a in UT.next_step("request", self.name)["actions"]], ["send", "make_pick"])
		l = UT.request(self.name)["lines"][0]
		line = {"mr_item": l["mr_item"], "qty": 1, "batch_no": l["batches"][0]["batch_no"] if l["has_batch_no"] else None}
		pick = UT.pick_list(self.name, [line])
		step = UT.next_step("request", self.name)
		self.assertEqual((step["state"], step["actions"][0]["key"]), ("Picking", "send_picked"))
		self.assertIn("Picked", [p["label"] for p in step["progress"]])
		with self.assertRaises(frappe.ValidationError):  # while it's open, only the pick list sends
			UT.send(self.name, [line])
		out = UT.send_picked(pick)
		self.assertEqual(out["pick_list"], pick)
		self.assertEqual(frappe.db.get_value("Pick List", pick, "status"), "Completed")
		after = UT.next_step("transfer", out["name"])
		self.assertEqual([d["label"] for d in after["docs"]][:2], ["Request", "Pick list"])
		self.assertEqual([p["label"] for p in after["progress"]][:3], ["Request", "Picked", "Sent"])
		frappe.set_user("Administrator")
		TR.recall(out["name"], "test")
		self.assertEqual(frappe.db.get_value("Pick List", pick, "docstatus"), 2)  # it goes with its transfer
