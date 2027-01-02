"""WeCare (rx_ui.api.wecare), with Rx Care, on a real site (rolled back after each test):
bench --site <test-site> run-tests --module rx_ui.tests.test_wecare
"""

import unittest
from unittest.mock import patch

import frappe
from frappe.utils import add_days, today

from rx_ui.api import wecare as W


@unittest.skipUnless("rx_care" in frappe.get_installed_apps(), "needs Rx Care")
class TestWeCare(unittest.TestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		for dt in ("Rx WeCare Course", "Rx WeCare Follow-up", "Rx WeCare Enrolment"):
			frappe.db.delete(dt)
		group = frappe.db.get_value("Customer Group", {"is_group": 0})
		self.patient = frappe.get_doc({"doctype": "Customer", "customer_name": "RXUI WeCare Patient", "customer_type": "Individual",
			"customer_group": group, "mobile_no": "0244111222"}).insert(ignore_permissions=True).name
		self.scope = patch.object(W.scope, "my_branch", return_value=None)
		self.scope.start()

	def tearDown(self):
		self.scope.stop()
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def enrol(self, **kw):
		return frappe.get_doc({"doctype": "Rx WeCare Enrolment", "patient": self.patient, "consent": 1, "consent_type": "Verbal",
			"conditions": [{"condition": "Hypertension"}], **kw}).insert()

	def test_due_and_upcoming(self):
		e = self.enrol()
		q = W.queue()
		self.assertEqual([(r["name"], r["days"], r["for"], r["kind"], r["phone"]) for r in q["rows"]], [(e.name, 0, "Regular review", "Long-term", "0244111222")])
		self.assertEqual((q["counts"]["Due"], q["overdue"]), (1, 0))
		self.assertEqual(W.queue("Upcoming")["rows"], [])
		self.assertEqual(W.queue(kind="Courses")["rows"], [])
		self.assertEqual(W.badge(), 1)

	def test_a_course_check(self):
		e = self.enrol(conditions=[])
		frappe.get_doc({"doctype": "Rx WeCare Course", "enrolment": e.name, "condition": "Malaria", "start_date": add_days(today(), -1),
			"medicines": [{"medicine": "Artemether/Lumefantrine", "days": 3}]}).insert()
		rows = W.queue()["rows"]
		self.assertEqual([(r["for"], r["kind"]) for r in rows], [("Malaria course: first check", "Courses")])

	def test_pharmacists_only(self):
		frappe.set_user("Guest")
		self.assertFalse(W.can_use())
		with self.assertRaises(frappe.PermissionError):
			W.queue()

	def test_on_the_sidebar(self):
		from rx_ui.api.boot import ACTIONS

		a = next(a for a in ACTIONS if a["key"] == "wecare")
		self.assertEqual((a["section"], a["home"]["key"]), ("Care", "wecare"))

	# ---- a patient's WeCare, enrolling -----------------------------------------------------------

	def test_enrol_and_the_page(self):
		ctx = W.enrol_context(patient=self.patient)
		self.assertIn("Hypertension", ctx["conditions"])
		frappe.db.set_value("Rx Condition", "Asthma", "kind", None)  # not yet given a kind: long-term
		self.assertIn("Asthma", W.enrol_context(patient=self.patient)["conditions"])
		self.assertNotIn("Malaria", ctx["conditions"])  # short-term: a course
		self.assertIsNone(ctx["enrolled"])
		e = W.enrol({"conditions": ["Hypertension", "Diabetes"], "follow_up_every": 28, "consent": 1, "consent_type": "Written"}, patient=self.patient)
		self.assertEqual((e["status"], e["conditions"], e["follow_up_every"], e["consent_type"], e["phone"]), ("Active", ["Hypertension", "Diabetes"], 28, "Written", "0244111222"))
		self.assertEqual(e["days"], 0)
		self.assertEqual(W.enrol_context(patient=self.patient)["enrolled"], e["name"])
		frappe.get_doc({"doctype": "Rx WeCare Course", "enrolment": e["name"], "condition": "Malaria",
			"medicines": [{"medicine": "Artemether/Lumefantrine", "dose": "4 tabs", "frequency": "twice daily", "days": 3}]}).insert()
		page = W.enrolment(e["name"])
		c = page["courses"][0]
		self.assertEqual((c["condition"], c["open"], c["medicines"][0]["detail"]), ("Malaria", True, "4 tabs · twice daily · 3 days"))
		self.assertEqual(page["follow_ups"], [])
		edited = W.enrol({"conditions": ["Hypertension"], "note": "Lives alone"}, name=e["name"])
		self.assertEqual((edited["conditions"], edited["note"]), (["Hypertension"], "Lives alone"))

	def test_pause_end_restart(self):
		e = self.enrol()
		self.assertEqual(W.set_status(e.name, "Paused")["status"], "Paused")
		self.assertEqual(W.queue()["rows"], [])
		with self.assertRaises(frappe.ValidationError):
			W.set_status(e.name, "Ended")  # why?
		ended = W.set_status(e.name, "Ended", reason="Moved to Kumasi")
		self.assertEqual((ended["status"], ended["end_reason"]), ("Ended", "Moved to Kumasi"))
		self.assertEqual(W.set_status(e.name, "Active")["end_reason"], None)

	def test_the_follow_ups_listed(self):
		e = self.enrol()
		from rx_care import wecare

		doc = frappe.get_doc(wecare.new_follow_up(e.name))
		doc.append("problems", {"category": "Not taking it", "medicine": "Amlodipine"})
		doc.insert()
		page = W.enrolment(e.name)
		self.assertEqual(page["draft"], doc.name)
		self.assertEqual([(f["draft"], f["problems"]) for f in page["follow_ups"]], [(True, ["Not taking it"])])
		doc.submit()
		page = W.enrolment(e.name)
		self.assertIsNone(page["draft"])
		self.assertIn("WeCare%20-%20My%20Medication%20Plan", page["print"]["plan"])

	# ---- a follow-up ----------------------------------------------------------------------------

	def test_follow_up_filled_saved_submitted(self):
		e = self.enrol()
		c = frappe.get_doc({"doctype": "Rx WeCare Course", "enrolment": e.name, "condition": "Malaria",
			"medicines": [{"medicine": "Artemether/Lumefantrine", "days": 3}]}).insert()
		f = W.follow_up(enrolment=e.name)
		self.assertIsNone(f["name"])
		self.assertEqual(f["values"]["channel"], "Phone")  # by default
		self.assertEqual([r["course"] for r in f["courses"]], [c.name])
		self.assertIn("Course", [m["source"] for m in f["medications"]])
		self.assertIn("Not taking it", f["options"]["categories"])
		data = {"values": {**f["values"], "missed_doses": 0}, "medications": f["medications"], "courses": [{**f["courses"][0], "finished": "Yes", "symptoms": "Same"}],
			"problems": [], "interventions": [{"intervention": "Counselled the patient", "addressed_to": "Patient", "detail": "Take it with food", "outcome": "Accepted"}]}
		draft = W.save_follow_up(data, enrolment=e.name)
		self.assertEqual((draft["docstatus"], draft["courses"][0]["outcome"]), (0, "Not better: refer"))
		self.assertEqual([p["category"] for p in draft["problems"]], ["Drug not working"])  # added, to refer
		self.assertEqual(W.follow_up(enrolment=e.name)["name"], draft["name"])  # the draft comes back
		done = W.save_follow_up({"values": draft["values"]}, name=draft["name"], submit=1)
		self.assertEqual(done["docstatus"], 1)
		self.assertTrue(done["print"]["plan"])
		referred = W.refer(done["name"], "Ridge Hospital", "Urgent")
		self.assertTrue(referred["referral"])
		self.assertEqual(frappe.db.get_value("Rx WeCare Course", c.name, "status"), "Referred")
		self.assertEqual(W.suggestion(None, 0, '[{"finished": "Stopped early", "doses_missed": 0}]', 1), "Poor")

	def test_report_adr_from_a_follow_up(self):
		e = self.enrol()
		f = W.follow_up(enrolment=e.name)
		done = W.save_follow_up({"values": f["values"], "problems": [{"category": "Adverse reaction", "medicine": "Amlodipine", "details": "Ankle swelling"}]}, enrolment=e.name, submit=1)
		r = W.report_adr(done["name"], done["problems"][0]["name"])
		self.assertEqual(frappe.db.get_value("Rx ADR Report", r["name"], "wecare_follow_up"), done["name"])
		self.assertEqual(W.follow_up(done["name"])["problems"][0]["adr_report"], r["name"])

	# ---- a course, the customer card ------------------------------------------------------------

	def test_course_added_and_lost(self):
		e = self.enrol(conditions=[])
		new = W.course(enrolment=e.name)
		self.assertIsNone(new["name"])
		self.assertIn("Malaria", [c["name"] for c in new["conditions"]])
		with self.assertRaises(frappe.ValidationError):
			W.save_course({"values": {"condition": "Malaria", "start_date": today()}, "medicines": []}, enrolment=e.name)  # no medicine
		c = W.save_course({"values": {"condition": "Malaria", "start_date": today()}, "medicines": [{"medicine": "Artemether/Lumefantrine", "dose": "4 tabs", "days": 3}]}, enrolment=e.name)
		self.assertEqual((c["status"], c["end_date"]), ("Active", str(add_days(today(), 2))))
		self.assertTrue(c["next_check"])
		card = W.card(self.patient)
		self.assertEqual((card["name"], card["status"], [k["condition"] for k in card["courses"]]), (e.name, "Active", ["Malaria"]))
		lost = W.lost_course(c["name"], "No answer after three calls")
		self.assertEqual((lost["status"], lost["editable"]), ("Lost to follow-up", False))
		self.assertEqual(frappe.db.get_value("Rx WeCare Enrolment", e.name, "status"), "Ended")  # courses only: WeCare ends

	def test_start_a_course(self):
		self.assertEqual(W.start(self.patient), {"enrolment": None, "invoice": None})  # enrol first
		e = self.enrol()
		self.assertEqual(W.start(self.patient)["enrolment"], e.name)
		self.assertEqual(W.card(self.patient)["name"], e.name)
