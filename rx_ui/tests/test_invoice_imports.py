"""Import a supplier invoice (rx_ui.api.invoice_imports) through to Receive purchase opening
its draft delivery (rx_ui.api.receive.draft) and receiving it in place. Rolled back.
bench --site <test-site> run-tests --module rx_ui.tests.test_invoice_imports
"""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from rx_ui.api import drafts
from rx_ui.api import invoice_imports as ii
from rx_ui.api import receive as rc

ITEM = "_RXUI-II-AMLO"


class TestInvoiceImports(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		if "rx_stock" not in frappe.get_installed_apps():
			self.skipTest("needs rx_stock")
		# an order, then a receipt (the import makes the order from the invoice)
		frappe.db.set_single_value("Buying Settings", {"po_required": "Yes", "pr_required": "Yes", "maintain_same_rate": 0})
		if not frappe.db.exists("Item", ITEM):
			frappe.get_doc(
				{
					"doctype": "Item",
					"item_code": ITEM,
					"item_name": "Amlodipine 10mg Tablet",
					"item_group": frappe.get_all("Item Group", {"is_group": 0}, pluck="name", limit=1)[0],
					"stock_uom": "Nos",
					"is_stock_item": 1,
					"is_purchase_item": 1,
					"has_batch_no": 1,
					"has_expiry_date": 1,
				}
			).insert()
		self.supplier = frappe.get_all("Supplier", {"disabled": 0}, pluck="name", limit=1)[0]
		self.exp = add_days(today(), 400)

	def tearDown(self):
		frappe.db.rollback()

	def upload(self):
		body = "\n".join(["Description,Qty,Unit Price,Batch,Expiry", f"Amlodipine 10mg Tablet,3,5,B-UI-1,{self.exp}", f"Something unknown,1,2,B-UI-2,{self.exp}"])
		return frappe.get_doc({"doctype": "File", "file_name": "inv.csv", "content": body, "is_private": 1}).insert().file_url

	def test_import_review_approve_then_receive_the_draft(self):
		self.assertTrue(ii.can_use())
		v = ii.start(self.upload(), supplier=self.supplier)
		self.assertEqual((v["status"], len(v["lines"])), ("Needs Review", 2))
		one, two = v["lines"]
		self.assertEqual(one["item_code"], ITEM)
		self.assertTrue(any(c["blocking"] for c in two["checks"]))  # no item: stops approving
		self.assertTrue(v["editable"] and v["flow"]["order"])
		self.assertIn(v["name"], [r.name for r in ii.listing()["waiting"]])

		# the unknown line left out, the invoice number typed in
		v = ii.save(v["name"], {"invoice_no": "INV-UI-1"}, [{"name": two["name"], "remove": 1}])
		self.assertEqual((v["invoice_no"], len(v["lines"])), ("INV-UI-1", 1))

		v = ii.approve(v["name"], create_order=1)
		self.assertEqual(v["status"], "Approved")
		made = v["made"]
		self.assertEqual(made["doctype"], "Purchase Receipt")
		self.assertTrue(made["receive"])
		self.assertEqual(made["to"], f"/receive?draft={made['name']}")

		# Receive purchase opens the draft: the order, the line, its batch and expiry
		dr = rc.draft(made["name"])
		self.assertEqual((dr["name"], dr["supplier"], dr["invoice_import"]), (made["name"], self.supplier, v["name"]))
		self.assertTrue(dr["order"])
		line = dr["lines"][0]
		self.assertEqual((line["item_code"], line["qty"], line["batch_no"], line["expiry_date"]), (ITEM, 3, "B-UI-1", self.exp))

		# 2 of the 3 came: received in place (same document), the invoice's price kept
		got = rc.receive(
			{
				"name": dr["name"],
				"supplier": dr["supplier"],
				"purchase_order": dr["order"]["name"],
				"warehouse": dr["warehouse"],
				"submit": 1,
				"lines": [{**{k: line[k] for k in ("po_detail", "item_code", "uom", "batch_no", "expiry_date", "rate")}, "qty": 2}],
			}
		)
		self.assertEqual((got["name"], got["docstatus"]), (made["name"], 1))
		pr = frappe.get_doc("Purchase Receipt", made["name"])
		self.assertEqual((len(pr.items), pr.items[0].qty, pr.items[0].rate, pr.items[0].batch_no), (1, 2, 5, "B-UI-1"))
		with self.assertRaises(frappe.ValidationError):
			rc.draft(made["name"])  # received: no longer a draft

	def test_started_from_an_order(self):
		po = frappe.get_doc(
			{
				"doctype": "Purchase Order",
				"supplier": self.supplier,
				"schedule_date": today(),
				"items": [{"item_code": ITEM, "qty": 10, "rate": 5, "schedule_date": today(), "warehouse": frappe.get_all("Warehouse", {"is_group": 0, "company": frappe.defaults.get_global_default("company"), "warehouse_type": ("!=", "Transit")}, pluck="name", limit=1)[0]}],
			}
		).insert()
		po.submit()
		v = ii.start(self.upload(), purchase_order=po.name)
		self.assertEqual((v["supplier"], v["purchase_order"]), (self.supplier, po.name))
		self.assertEqual(v["flow"]["orders"][0]["name"], po.name)  # offered first

	def test_receive_drafts_reopen_in_receive(self):
		pr = frappe.new_doc("Purchase Receipt")
		pr.supplier = self.supplier
		wh = frappe.get_all("Warehouse", {"is_group": 0, "company": frappe.defaults.get_global_default("company")}, pluck="name", limit=1)[0]
		pr.append("items", {"item_code": ITEM, "qty": 1, "rate": 4, "warehouse": wh})
		frappe.db.set_single_value("Buying Settings", {"po_required": "No", "pr_required": "No"})
		pr.insert()
		if rc.doctype() == "Purchase Receipt":
			row = next((r for r in drafts.drafts() if r["name"] == pr.name), None)
			self.assertEqual(row["route"], f"/receive?draft={pr.name}")
		dr = rc.draft(pr.name)
		self.assertIsNone(dr["order"])
		self.assertEqual((dr["lines"][0]["qty"], dr["lines"][0]["rate"]), (1, 4))
