"""Send stock to a chosen warehouse (rx_ui.api.transfers.push with to_warehouse): within a
branch, its store to its shop, straight, no transit; or another branch's store, through its
transit, received there. Rolled back after each test.

bench --site <test-site> run-tests --module rx_ui.tests.test_push_within
"""

import json
import unittest
from unittest.mock import patch

import frappe
from frappe.utils import flt

from rx_ui.api import transfers

ITEM = "_RXT-PUSHW"


def _rx():
	return transfers._rx()


class TestPushWithin(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		if not frappe.db.exists("DocType", "Rx Branch"):
			self.skipTest("no rx_setup")
		T = _rx()
		self.branch = None
		for b in frappe.get_all("Rx Branch", pluck="name"):
			sale = [r.warehouse for r in T.branch_rows(b) if r.warehouse and not T.is_transit(r.warehouse) and not T.not_for_sale(r.warehouse)]
			if len(sale) >= 2:
				self.branch, self.shop, self.store = b, T.shelf_of(b), next(w for w in sale if w != T.shelf_of(b))
				self.damaged, self.transit = T.damaged_of(b), T.transit_of(b)
				break
		if not self.branch:
			self.skipTest("no branch with two warehouses for sale")
		self.other = next((T.shelf_of(b) for b in frappe.get_all("Rx Branch", pluck="name") if b != self.branch and T.shelf_of(b)), None)
		if not frappe.db.exists("Item", ITEM):
			if not frappe.db.exists("UOM", "Box"):
				frappe.get_doc({"doctype": "UOM", "uom_name": "Box"}).insert()
			frappe.get_doc(
				{"doctype": "Item", "item_code": ITEM, "item_name": "Push within test", "item_group": "All Item Groups", "stock_uom": "Nos", "is_stock_item": 1,
				 "uoms": [{"uom": "Nos", "conversion_factor": 1}, {"uom": "Box", "conversion_factor": 5}]}
			).insert()
		item = frappe.get_doc("Item", ITEM)
		if not any(u.uom == "Box" for u in item.uoms):
			item.append("uoms", {"uom": "Box", "conversion_factor": 5})
			item.save()
		# rx_setup batch-tracks new medicines: this test is about where stock goes, not batches
		frappe.db.set_value("Item", ITEM, {"has_batch_no": 0, "has_expiry_date": 0, "create_new_batch": 0})
		company = frappe.db.get_value("Warehouse", self.store, "company")
		se = frappe.get_doc({"doctype": "Stock Entry", "stock_entry_type": "Material Receipt", "purpose": "Material Receipt", "company": company, "items": [{"item_code": ITEM, "qty": 10, "t_warehouse": self.store, "basic_rate": 5}]})
		se.insert()
		se.submit()

	def tearDown(self):
		frappe.db.rollback()

	def send(self, to_warehouse, qty=4, **kw):
		return transfers.push(self.store, lines=json.dumps([{"item_code": ITEM, "qty": qty}]), to_warehouse=to_warehouse, **kw)

	def test_context_lists_the_branchs_warehouses(self):
		ctx = transfers.push_context()
		self.assertEqual(ctx["can_pick"], bool(frappe.has_permission("Pick List", "create")))  # Make pick list
		within = ctx["within"].get(self.branch) or []
		names = {w["name"] for w in within}
		self.assertIn(self.shop, names)
		self.assertIn(self.store, names)
		self.assertNotIn(self.damaged, names)
		self.assertNotIn(self.transit, names)

	def test_store_to_shop(self):
		got = self.send(self.shop, rider=1)
		se = frappe.get_doc("Stock Entry", got["name"])
		self.assertEqual(se.docstatus, 1)
		self.assertFalse(se.add_to_transit)
		self.assertFalse(got["through_transit"])
		self.assertIsNone(got["delivery"])  # nothing leaves the branch: no rider
		self.assertEqual([(r.s_warehouse, r.t_warehouse, flt(r.qty)) for r in se.items], [(self.store, self.shop, 4)])
		self.assertEqual(flt(frappe.db.get_value("Bin", {"item_code": ITEM, "warehouse": self.shop}, "actual_qty")), 4)

	def test_refused(self):
		for bad in (self.store, self.damaged, self.transit, "Nowhere - X"):
			if not bad:
				continue
			with self.assertRaises(frappe.ValidationError, msg=bad):
				self.send(bad)
		# to the branch itself (not a warehouse of it): still refused, saying what to do
		with self.assertRaises(frappe.ValidationError) as e:
			transfers.push(self.store, to_branch=self.branch, lines=json.dumps([{"item_code": ITEM, "qty": 1}]))
		self.assertIn("warehouses", str(e.exception))

	def test_another_branchs_store(self):
		"""Into another branch's store: through its transit, still headed for that store."""
		T = _rx()
		dest = None
		for b in frappe.get_all("Rx Branch", pluck="name"):
			if b == self.branch or not T.transit_of(b):
				continue
			stores = [w for w in transfers._for_sale(T, b)[1:]]  # not its shelf
			if stores:
				dest, branch = stores[0]["name"], b
				break
		if not dest:
			self.skipTest("no other branch with a store")
		ctx = next(t for t in transfers.push_context()["to"] if t["value"] == branch)
		self.assertEqual(ctx["warehouses"][0]["name"], T.shelf_of(branch))  # its shelf first
		self.assertIn(dest, [w["name"] for w in ctx["warehouses"]])
		got = self.send(dest, through_transit=1)
		se = frappe.get_doc("Stock Entry", got["name"])
		self.assertTrue(se.add_to_transit)
		self.assertEqual([(r.t_warehouse, r.rx_final_warehouse) for r in se.items], [(T.transit_of(branch), dest)])
		# not a warehouse for sale there: refused
		with self.assertRaises(frappe.ValidationError):
			self.send(T.damaged_of(branch))

	def test_draft_then_send(self):
		"""A draft moves nothing and tells nobody; it opens again, and is sent under its name."""
		with patch("rx_setup.chat.post") as chat:
			got = self.send(self.shop, qty=2, draft=1)
			chat.assert_not_called()
		name = got["name"]
		self.assertTrue(got["draft"])
		self.assertEqual(frappe.db.get_value("Stock Entry", name, "docstatus"), 0)
		self.assertFalse(frappe.db.get_value("Bin", {"item_code": ITEM, "warehouse": self.shop}, "actual_qty"))
		self.assertIn(name, [d["name"] for d in transfers.overview()["drafts"]])
		d = transfers.push_draft(name)
		self.assertEqual((d["from_warehouse"], d["to_warehouse"], d["lines"][0]["qty"], d["lines"][0]["uom"]), (self.store, self.shop, 2, "Nos"))
		self.assertEqual([u["uom"] for u in d["lines"][0]["uoms"]], ["Nos", "Box"])
		# saved again with another line count, then sent: the same transfer
		again = transfers.push(self.store, lines=json.dumps([{"item_code": ITEM, "qty": 3}]), to_warehouse=self.shop, name=name, draft=1)
		self.assertEqual(again["name"], name)
		sent = transfers.push(self.store, lines=json.dumps([{"item_code": ITEM, "qty": 3}]), to_warehouse=self.shop, name=name)
		self.assertEqual(sent["name"], name)
		self.assertEqual(frappe.db.get_value("Stock Entry", name, "docstatus"), 1)
		self.assertNotIn(name, [d["name"] for d in transfers.overview()["drafts"]])
		with self.assertRaises(frappe.ValidationError):
			transfers.push_draft(name)  # sent: no longer a draft

	def test_discard(self):
		name = self.send(self.shop, qty=1, draft=1)["name"]
		transfers.discard_push(name)
		self.assertFalse(frappe.db.exists("Stock Entry", name))

	def test_in_boxes(self):
		got = transfers.push(self.store, lines=json.dumps([{"item_code": ITEM, "qty": 1, "uom": "Box"}]), to_warehouse=self.shop)
		row = frappe.get_doc("Stock Entry", got["name"]).items[0]
		self.assertEqual((row.uom, flt(row.conversion_factor), flt(row.qty), flt(row.transfer_qty)), ("Box", 5, 1, 5))
		self.assertEqual(flt(frappe.db.get_value("Bin", {"item_code": ITEM, "warehouse": self.shop}, "actual_qty")), 5)
		with self.assertRaises(frappe.ValidationError):
			transfers.push(self.store, lines=json.dumps([{"item_code": ITEM, "qty": 1, "uom": "Kg"}]), to_warehouse=self.shop)
		items = transfers.push_items(self.store, ITEM)
		self.assertEqual([u["uom"] for u in items[0]["uoms"]], ["Nos", "Box"])



class TestTransferStates(TestPushWithin):
	"""Where a transfer stands (rx_setup.transfer_status) on the Sent list and its page."""

	# the sending tests above run once, in TestPushWithin
	test_context_lists_the_branchs_warehouses = test_store_to_shop = test_refused = None
	test_another_branchs_store = test_draft_then_send = test_discard = test_in_boxes = None

	def sent_row(self, name):
		return next((r for r in transfers.overview()["sent"] if r["name"] == name), None)

	def test_moved_straight(self):
		name = self.send(self.shop)["name"]
		row = self.sent_row(name)
		self.assertEqual((row["state"], row["theme"], row["open"], row["transit"]), ("Moved", "green", False, False))
		self.assertEqual(row["to_label"], transfers._wh_label(self.shop))
		a = transfers.arrival(name)
		self.assertEqual(a["status"]["state"], "Moved")
		self.assertEqual([(s["label"], s["done"]) for s in a["status"]["steps"]], [("Moved", True)])
		self.assertEqual([(l["item_code"], l["qty"], l["uom"]) for l in a["sent"]], [(ITEM, 4, "Nos")])
		self.assertFalse(a["lines"] or a["can_receive"] or a["can_recall"] or a["can_refuse"])

	def test_through_transit_then_received_in_two(self):
		if not self.other:
			self.skipTest("no other branch")
		T = _rx()
		name = self.send(self.other, through_transit=1)["name"]
		row = self.sent_row(name)
		self.assertEqual((row["state"], row["open"], row["transit"]), ("Sent", True, True))
		self.assertEqual(transfers.arrival(name)["status"]["steps"][-1], {"label": "Received", "done": False, "on": None, "by": None, "note": None, "bad": False})
		line = T.in_transit(name)["lines"][0]
		with patch("rx_setup.chat._on", return_value=True), patch("rx_setup.chat.post") as chat:
			T.receive(name, [{"ste_detail": line["ste_detail"], "received": 1, "damaged": 0}])
		self.assertIn("received part of", chat.call_args.args[1])
		st = T.status(name)
		self.assertEqual(st["state"], "Partly received")
		self.assertTrue(st["open"])
		self.assertEqual(st["steps"][-1]["label"], "Partly received")
		T.receive(name, [{"ste_detail": line["ste_detail"], "received": 3, "damaged": 0}])
		self.assertEqual(T.statuses([name])[name], {"state": "Received", "theme": "green", "open": False})
		self.assertTrue(all(s["done"] for s in T.status(name)["steps"]))
		self.assertEqual(self.sent_row(name)["state"], "Received")  # still listed, finished
		self.assertTrue(transfers.arrival(name)["sent"])

	def test_recalled(self):
		if not self.other:
			self.skipTest("no other branch")
		name = self.send(self.other, through_transit=1)["name"]
		from rx_setup.ui_api.transfer_requests import recall

		recall(name)
		row = self.sent_row(name)
		self.assertEqual((row["state"], row["open"]), ("Recalled", False))
		self.assertEqual([s["label"] for s in transfers.arrival(name)["status"]["steps"]], ["Sent", "Recalled"])


class TestTransferPrints(TestPushWithin):
	"""The Rx Transfer Note and Rx Transfer Pick Sheet prints (rx_setup) for a transfer."""

	test_context_lists_the_branchs_warehouses = test_store_to_shop = test_refused = None
	test_another_branchs_store = test_draft_then_send = test_discard = test_in_boxes = None

	def setUp(self):
		super().setUp()
		for f in ("rx_transfer_note", "rx_transfer_pick_sheet"):  # in place after a migrate
			frappe.reload_doc("rx_setup", "print_format", f)

	def test_note_for_a_straight_move(self):
		name = self.send(self.shop)["name"]
		html = frappe.get_print("Stock Entry", name, "Rx Transfer Note", no_letterhead=1)
		self.assertIn("Transfer Note", html)
		self.assertIn(name, html)
		self.assertIn(frappe.db.get_value("Warehouse", self.shop, "warehouse_name"), html)
		self.assertIn("Straight in", html)
		self.assertIn("Issued by", html)
		self.assertNotIn("Carried by", html)  # nobody carries a straight move

	def test_note_and_pick_sheet_for_a_draft(self):
		if not self.other:
			self.skipTest("no other branch")
		name = transfers.push(self.store, lines=[{"item_code": ITEM, "qty": 2, "uom": "Box"}], through_transit=1, to_warehouse=self.other, draft=1)["name"]
		note = frappe.get_print("Stock Entry", name, "Rx Transfer Note", no_letterhead=1)
		self.assertIn("DRAFT", note)
		self.assertIn("Carried by", note)
		self.assertIn("= 10 Nos", note)  # 2 Box of 5
		sheet = frappe.get_print("Stock Entry", name, "Rx Transfer Pick Sheet", no_letterhead=1)
		self.assertIn("Pick Sheet", sheet)
		self.assertIn("Box", sheet)
		self.assertIn("Through transit", sheet)


class TestTransferPickLists(TestPushWithin):
	"""A draft sent without a request: pick list made, locks the lines, sent exactly as picked."""

	test_context_lists_the_branchs_warehouses = test_store_to_shop = test_refused = None
	test_another_branchs_store = test_draft_then_send = test_discard = test_in_boxes = None

	def draft(self, qty=4):
		if not self.other:
			self.skipTest("no other branch")
		return transfers.push(self.store, lines=[{"item_code": ITEM, "qty": qty}], through_transit=1, to_warehouse=self.other, draft=1)["name"]

	def test_next_step_of_a_draft(self):
		name = self.draft()
		step = transfers.next_step("draft", name)
		self.assertEqual((step["state"], [a["key"] for a in step["actions"]]), ("Draft", ["send", "make_pick"]))
		self.assertEqual([p["label"] for p in step["progress"]], ["Draft", "Sent", "Received"])

	def test_pick_list_decides_what_is_sent(self):
		name = self.draft()
		pick = transfers.pick_draft(name)
		self.assertEqual(frappe.db.get_value("Pick List", pick, "rx_transfer"), name)
		self.assertEqual(transfers.push_draft(name)["pick_list"], pick)
		self.assertEqual(transfers.next_step("draft", name)["actions"][0]["key"], "send_picked")
		with self.assertRaises(frappe.ValidationError):  # the lines can't change while it's open
			transfers.push(self.store, lines=[{"item_code": ITEM, "qty": 1}], through_transit=1, to_warehouse=self.other, name=name, draft=1)
		pl = frappe.get_doc("Pick List", pick)
		pl.locations[0].picked_qty = 3  # found 3 of 4
		pl.save()
		out = transfers.send_picked(pick)
		self.assertEqual(out["name"], name)
		self.assertEqual([(r.qty, r.pick_list_item) for r in frappe.get_doc("Stock Entry", name).items], [(3, pl.locations[0].name)])
		self.assertEqual(frappe.db.get_value("Pick List", pick, ["docstatus", "status"]), (1, "Completed"))
		self.assertIn("Picked", [p["label"] for p in transfers.next_step("transfer", name)["progress"]])

	def test_discarding_the_draft_takes_its_pick_list(self):
		name = self.draft()
		pick = transfers.pick_draft(name)
		transfers.discard_push(name)
		self.assertFalse(frappe.db.exists("Pick List", pick))

	def test_changed_from_suggested(self):
		from types import SimpleNamespace

		se = SimpleNamespace(items=[frappe._dict(item_code="X", s_warehouse="W", batch_no="B2", transfer_qty=2)])
		with patch.object(transfers, "batches", return_value=[{"batch_no": "B1", "qty": 5}, {"batch_no": "B2", "qty": 5}]), patch.object(transfers, "_area_field", return_value="area"):
			self.assertTrue(transfers._changed(se))  # B1 expires first and holds it all
			se.items[0].batch_no = "B1"
			self.assertFalse(transfers._changed(se))
			se.items[0].transfer_qty = 7
			se.items.append(frappe._dict(item_code="X", s_warehouse="W", batch_no="B2", transfer_qty=0))
			self.assertFalse(transfers._changed(se))  # 7 needs both
			se.items[0].area = "Shelf 2"
			self.assertTrue(transfers._changed(se))  # an area chosen

	def test_assign_rider(self):
		courier = frappe.db.get_value("Rx Courier", {"disabled": 0}, "name") if frappe.db.exists("DocType", "Rx Courier") else None
		if not courier:
			self.skipTest("no rider")
		name = self.send(self.other, through_transit=1)["name"]
		step = transfers.next_step("transfer", name)
		rider = next((a for a in step["actions"] if a["key"] == "rider"), None)
		if not rider:  # the tester can receive it too: receiving comes first then
			self.assertEqual(step["actions"][0]["key"], "receive")
		got = transfers.assign_rider(name, courier)
		self.assertTrue(got["delivery"])
		labels = [p["label"] for p in transfers.next_step("transfer", name)["progress"]]
		self.assertEqual(labels[-3:], ["Out for delivery", "Delivered", "Received"])
		with self.assertRaises(frappe.ValidationError):
			transfers.assign_rider(name, courier)  # it has one

	def test_auto_areas_filled_on_save_make_no_pick_list(self):
		"""Saving fills an area on Auto lines (rx_setup.logistic_areas.assign_areas): that's no
		choice, so neither a draft nor a send gets a pick list for it."""

		def fill(doc, method=None):
			for r in doc.items:
				r.set("rx_test_area", "Shelf 1")

		with patch.object(transfers, "_area_field", return_value="rx_test_area"), patch("rx_setup.logistic_areas.assign_areas", side_effect=fill) as hook:
			name = self.draft()
			self.assertTrue(hook.called)  # saving ran it
			self.assertIsNone(transfers.push_draft(name)["pick_list"])
			out = transfers.push(self.store, lines=[{"item_code": ITEM, "qty": 4}], through_transit=1, to_warehouse=self.other, name=name)
			self.assertIsNone(out["pick_list"])
			self.assertIsNone(self.send(self.other, through_transit=1)["pick_list"])
