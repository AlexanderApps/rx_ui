import { createRouter, createWebHistory } from "vue-router";
import { boot } from "./boot";
import { askLeave } from "./leave";
import { anyDirty, forget, peek } from "./stores/forms";
import { receiveDirty, resetReceive } from "./stores/receive";

const routes = [
	{ path: "/", name: "home", component: () => import("./pages/Home.vue"), meta: { tab: true } },
	{ path: "/todo", name: "todo", component: () => import("./pages/Todo.vue"), meta: { tab: true } },
	{ path: "/calendar", name: "calendar", component: () => import("./pages/Calendar.vue") },
	{ path: "/drafts", name: "drafts", component: () => import("./pages/Drafts.vue"), meta: { tab: true } },
	{ path: "/doc/:doctype/:name", name: "doc", component: () => import("./pages/DocView.vue"), props: true },
	{ path: "/me", name: "me", component: () => import("./pages/Me.vue"), meta: { tab: true } },
	{ path: "/receive", name: "receive", component: () => import("./pages/receive/Receive.vue"), meta: { action: "receive" } },
	{ path: "/transfers", name: "transfers", component: () => import("./pages/transfers/Transfers.vue"), meta: { action: "transfers" } },
	{ path: "/transfers/send/:name", name: "transfer-send", component: () => import("./pages/transfers/SendRequest.vue"), meta: { action: "transfers" } },
	{ path: "/transfers/arrive/:name", name: "transfer-arrive", component: () => import("./pages/transfers/Arrive.vue"), meta: { action: "transfers" } },
	{ path: "/dashboard", name: "dashboard", component: () => import("./pages/Dashboard.vue"), meta: { action: "dashboard" } },
	{ path: "/cheques", name: "cheques", component: () => import("./pages/payments/Cheques.vue"), meta: { action: "cheques" } },
	{ path: "/transfer-funds", name: "transfer-funds", component: () => import("./pages/payments/TransferFunds.vue"), meta: { action: "transfer-funds" } },
	{ path: "/payments-by-method", name: "payments-by-method", component: () => import("./pages/payments/ByMethod.vue"), meta: { action: "payments-by-method" } },
	{ path: "/pick-lists", name: "pick-lists", component: () => import("./pages/stock/PickLists.vue"), meta: { action: "pick-lists" } },
	{ path: "/pick-lists/:name", name: "pick-list", component: () => import("./pages/stock/PickList.vue"), props: true, meta: { action: "pick-lists" } },
	{ path: "/transfer-register", name: "transfer-register", component: () => import("./pages/transfers/Register.vue"), meta: { action: "transfer-register" } },
	{ path: "/transfers/push", name: "transfer-push", component: () => import("./pages/transfers/Push.vue"), meta: { action: "transfers" } },
	{ path: "/transfers/push/:name", name: "transfer-push-draft", component: () => import("./pages/transfers/Push.vue"), meta: { action: "transfers" } },
	{ path: "/items", name: "items", component: () => import("./pages/items/Items.vue"), meta: { action: "lookup" } },
	{ path: "/lookup", name: "lookup", component: () => import("./pages/stock/Lookup.vue"), meta: { action: "lookup", tab: true } },
	{ path: "/count", name: "count", component: () => import("./pages/stock/CountSessions.vue"), meta: { action: "count" } },
	{ path: "/count/:session", name: "count-sheet", component: () => import("./pages/stock/CountSheet.vue"), meta: { action: "count" } },
	{ path: "/rxpharmily", name: "rxpharmily", component: () => import("./pages/rxpharmily/RxPharmily.vue"), meta: { action: "rxpharmily" } },
	{ path: "/counts/:name", name: "count-session", component: () => import("./pages/stock/CountSession.vue"), props: true, meta: { action: "count" } },
	{ path: "/stock-health", name: "stock-health", component: () => import("./pages/stock/Health.vue"), meta: { action: "stock-health" } },
	{ path: "/write-off", name: "write-off", component: () => import("./pages/stock/WriteOff.vue"), meta: { action: "write-off" } },
	{ path: "/adjust", name: "adjust", component: () => import("./pages/stock/Adjustments.vue"), meta: { action: "adjust" } },
	{ path: "/adjust/:name", name: "adjust-one", component: () => import("./pages/stock/Adjust.vue"), meta: { action: "adjust" } },
	{ path: "/sales", name: "sales", component: () => import("./pages/sales/Sales.vue"), meta: { action: "sales" } },
	{ path: "/purchase-orders", name: "purchase-orders", component: () => import("./pages/purchasing/PurchaseOrders.vue"), meta: { action: "purchase-orders" } },
	{ path: "/deliveries", name: "deliveries", component: () => import("./pages/deliveries/Deliveries.vue"), meta: { action: "deliveries" } },
	{ path: "/refills", name: "refills", component: () => import("./pages/care/Refills.vue"), meta: { action: "refills" } },
	{ path: "/vitals", name: "vitals", component: () => import("./pages/care/Vitals.vue"), meta: { action: "vitals" } },
	{ path: "/vitals/:patient", name: "vitals-for", component: () => import("./pages/care/Vitals.vue"), meta: { action: "vitals" } },
	{ path: "/approvals", name: "approvals", component: () => import("./pages/approvals/Approvals.vue"), meta: { action: "approvals", split: true, view: "approvals" } },
	{ path: "/approvals/:kind/:name", name: "approval", component: () => import("./pages/approvals/Approvals.vue"), meta: { action: "approvals", split: true, view: "approvals" } },
	{ path: "/customers", name: "customers", component: () => import("./pages/customers/Customers.vue"), meta: { action: "customers", split: true, view: "customers" } },
	{ path: "/customers/:name", name: "customer", component: () => import("./pages/customers/Customers.vue"), meta: { action: "customers", split: true, view: "customers" } },
	{ path: "/return/:invoice", name: "return", component: () => import("./pages/customers/Return.vue"), meta: { action: "customers" } },
	{ path: "/deliveries/cash-up/:courier", name: "cash-up", component: () => import("./pages/deliveries/CashUp.vue"), props: true, meta: { action: "deliveries" } },
	{ path: "/advice", name: "advice", component: () => import("./pages/stock/Advice.vue"), meta: { action: "advice" } },
	{ path: "/pricing", name: "pricing", component: () => import("./pages/manage/Pricing.vue"), meta: { action: "pricing" } },
	{ path: "/generics", name: "generics", component: () => import("./pages/items/Generics.vue"), meta: { action: "generics" } },
	{ path: "/requests", name: "requests", component: () => import("./pages/sales/CustomerRequests.vue"), meta: { action: "requests" } },
	{ path: "/requests/:name", name: "request", component: () => import("./pages/sales/CustomerRequest.vue"), props: true, meta: { action: "requests" } },
	{ path: "/pings", name: "pings", component: () => import("./pages/stock/Pings.vue"), meta: { action: "pings" } },
	{ path: "/batches", name: "batches", component: () => import("./pages/stock/Batches.vue"), meta: { action: "batches" } },
	{ path: "/reports", name: "reports", component: () => import("./pages/reports/Reports.vue"), meta: { action: "reports" } },
	{ path: "/report/:name", name: "report", component: () => import("./pages/reports/Report.vue"), props: true, meta: { report: true } },
	{ path: "/returns", name: "returns", component: () => import("./pages/sales/Returns.vue"), meta: { action: "returns" } },
	{ path: "/stock-in", name: "stock-in", component: () => import("./pages/stock/StockIn.vue"), meta: { action: "stock-in" } },
	{ path: "/supplier-return", name: "supplier-return", component: () => import("./pages/stock/SupplierReturn.vue"), meta: { action: "supplier-return" } },
	{ path: "/batches/:name", name: "batch", component: () => import("./pages/stock/Batch.vue"), props: true, meta: { action: "batches" } },
	{ path: "/lists", redirect: "/lists/item-groups" },
	{ path: "/lists/:kind", name: "lists", component: () => import("./pages/manage/Lists.vue"), props: true, meta: { action: "lists" } },
	{ path: "/item-names", name: "item-names", component: () => import("./pages/purchasing/ItemNames.vue"), meta: { action: "item-names" } },
	{ path: "/couriers", name: "couriers", component: () => import("./pages/deliveries/Couriers.vue"), meta: { action: "couriers" } },
	{ path: "/shelves", name: "shelves", component: () => import("./pages/stock/Shelves.vue"), meta: { action: "shelves" } },
	{ path: "/branches", name: "branches", component: () => import("./pages/manage/Branches.vue"), meta: { action: "branches" } },
	{ path: "/branches/:name", name: "branch", component: () => import("./pages/manage/Branch.vue"), props: true, meta: { action: "branches" } },
	{ path: "/payment-methods", name: "payment-methods", component: () => import("./pages/manage/PaymentMethods.vue"), meta: { action: "payment-methods" } },
	{ path: "/staff", name: "staff", component: () => import("./pages/manage/Staff.vue"), meta: { action: "staff" } },
	{ path: "/credit", name: "credit", component: () => import("./pages/credit/Credit.vue"), meta: { action: "credit" } },
	{ path: "/insurers", name: "insurers", component: () => import("./pages/credit/Insurers.vue"), meta: { action: "insurers" } },
	// opens the settings dialog: for everyone (the pharmacy's part is checked in the dialog)
	{ path: "/settings", name: "settings", component: () => import("./pages/manage/Settings.vue") },
	{ path: "/shifts", name: "shifts", component: () => import("./pages/manage/Shifts.vue"), meta: { action: "shifts" } },
	{ path: "/shifts/:name", name: "closing", component: () => import("./pages/manage/Closing.vue"), props: true, meta: { action: "shifts" } },
	{ path: "/offline", name: "offline", component: () => import("./pages/manage/Offline.vue"), meta: { action: "offline" } },
	{ path: "/offline/:name", name: "offline-issue", component: () => import("./pages/manage/OfflineIssue.vue"), props: true, meta: { action: "offline" } },
	{ path: "/invoice-imports", name: "invoice-imports", component: () => import("./pages/purchasing/InvoiceImports.vue"), meta: { action: "invoice-imports" } },
	{ path: "/invoice-imports/new", name: "invoice-import-new", component: () => import("./pages/purchasing/InvoiceImports.vue"), meta: { action: "invoice-imports", view: "invoice-imports" } },
	{ path: "/invoice-imports/:name", name: "invoice-import", component: () => import("./pages/purchasing/InvoiceImport.vue"), props: true, meta: { action: "invoice-imports" } },
	{ path: "/quotes", name: "quotes", component: () => import("./pages/sales/Quotes.vue"), meta: { action: "quotes" } },
	{ path: "/quotes/:name", name: "quote", component: () => import("./pages/sales/Quote.vue"), props: true, meta: { action: "quotes" } },
	{ path: "/medication", name: "medication", component: () => import("./pages/care/Medications.vue"), meta: { action: "medication" } },
	{ path: "/medication/:name", name: "medicine", component: () => import("./pages/care/Medication.vue"), props: true, meta: { action: "medication" } },
	{ path: "/wecare", name: "wecare", component: () => import("./pages/care/WeCare.vue"), meta: { action: "wecare" } },
	{ path: "/wecare/course/:name", name: "wecare-course", component: () => import("./pages/care/WeCareCourse.vue"), props: true, meta: { action: "wecare" } },
	{ path: "/wecare/follow-up/:name", name: "wecare-follow-up", component: () => import("./pages/care/WeCareFollowUp.vue"), props: true, meta: { action: "wecare" } },
	{ path: "/wecare/new", name: "wecare-enrol", component: () => import("./pages/care/WeCareEnrol.vue"), meta: { action: "wecare" } },
	{ path: "/wecare/:name/edit", name: "wecare-edit", component: () => import("./pages/care/WeCareEnrol.vue"), props: true, meta: { action: "wecare" } },
	{ path: "/wecare/:name", name: "wecare-patient", component: () => import("./pages/care/WeCarePatient.vue"), props: true, meta: { action: "wecare" } },
	{ path: "/referrals", name: "referrals", component: () => import("./pages/care/Referrals.vue"), meta: { action: "referrals" } },
	{ path: "/adr", name: "adr", component: () => import("./pages/care/AdrReports.vue"), meta: { action: "adr" } },
	{ path: "/adr/new", name: "adr-new", component: () => import("./pages/care/AdrReport.vue"), meta: { action: "adr" } },
	{ path: "/adr/:name", name: "adr-report", component: () => import("./pages/care/AdrReport.vue"), props: true, meta: { action: "adr" } },
	{ path: "/bundles", name: "bundles", component: () => import("./pages/items/Bundles.vue"), meta: { action: "bundles" } },
	{ path: "/bundles/:name", name: "bundle", component: () => import("./pages/items/Bundle.vue"), props: true, meta: { action: "bundles" } },
	{ path: "/new-item", alias: "/items/new", name: "new-item", component: () => import("./pages/items/NewItem.vue"), meta: { action: "new-item" } },
	{ path: "/suppliers", name: "suppliers", component: () => import("./pages/suppliers/Suppliers.vue"), meta: { action: "suppliers", split: true, view: "suppliers" } },
	{ path: "/suppliers/:name", name: "supplier", component: () => import("./pages/suppliers/Suppliers.vue"), meta: { action: "suppliers", split: true, view: "suppliers" } },
	{ path: "/pay-in", name: "pay-in", component: () => import("./pages/payments/Payments.vue"), props: { kind: "in" }, meta: { action: "pay-in", split: true, view: "pay-in" } },
	{ path: "/pay-in/:party", name: "pay-in-party", component: () => import("./pages/payments/Payments.vue"), props: { kind: "in" }, meta: { action: "pay-in", split: true, view: "pay-in" } },
	{ path: "/pay-out", name: "pay-out", component: () => import("./pages/payments/Payments.vue"), props: { kind: "out" }, meta: { action: "pay-out", split: true, view: "pay-out" } },
	{ path: "/pay-out/:party", name: "pay-out-party", component: () => import("./pages/payments/Payments.vue"), props: { kind: "out" }, meta: { action: "pay-out", split: true, view: "pay-out" } },
	{ path: "/f/:key", name: "form-list", component: () => import("./pages/forms/FormsPage.vue"), meta: { form: true, split: true } },
	{ path: "/f/:key/:name", name: "form", component: () => import("./pages/forms/FormsPage.vue"), meta: { form: true, split: true } },
	{ path: "/:pathMatch(.*)*", redirect: "/" },
];

const router = createRouter({ history: createWebHistory("/rx"), routes });

// a screen the person may not use goes back home (the server refuses it anyway)
router.beforeEach(async (to) => {
	const action = to.meta.form ? `f/${to.params.key}` : to.meta.report ? `report/${to.params.name}` : to.meta.action;
	if (!action) return true;
	const b = await boot();
	if (to.meta.form && (b.forms || []).includes(to.params.key)) return true; // reached from another screen
	return b.actions.some((a) => a.key === action) ? true : { name: "home" };
});

// leaving a form or a delivery with unsaved changes asks first: Save draft / Leave / Stay
router.beforeEach(async (to, from) => {
	if (from.name === "form") {
		const key = from.params.key;
		const name = from.params.name === "new" ? null : decodeURIComponent(from.params.name);
		const same = to.name === "form" && to.params.key === key && (to.params.name === from.params.name || (!name && to.params.name !== "new"));
		const f = peek(key, name);
		if (same || !f?.s.dirty) return true;
		const choice = await askLeave(!f.missing.value.length);
		if (choice === "stay") return false;
		if (choice === "save") return (await f.save(false)) ? true : false;
		forget(key, name);
		return true;
	}
	if (from.name === "receive" && to.name !== "receive" && receiveDirty()) {
		const choice = await askLeave(false);
		if (choice === "stay") return false;
		resetReceive();
	}
	return true;
});

window.addEventListener("beforeunload", (e) => {
	if (anyDirty() || receiveDirty()) {
		e.preventDefault();
		e.returnValue = "";
	}
});

export default router;
