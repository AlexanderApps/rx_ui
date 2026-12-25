# RxPharm Plus (rx_ui)

The everyday RxPharm actions as a fast single-page app at **/rx** (Vue 3 + frappe-ui),
on the same ERPNext site. Desk stays for everything else. In the interface it is always
called **RxPharm Plus**; `rx_ui` is only the app's code name. Rx Home (the desk) has one card
for it, RxPharm Plus, right after Print label; its other cards stay on the desk.

**Layout.** Two frames from frappe-ui, picked by width: phones (under 768px) get
`MobileShell` with a tab bar (Home, Drafts, Me; hidden on lists and documents, which
have a back button and a bottom action bar); from 768px, `DesktopShell` with the sidebar
(Home, Drafts, then the person's screens by area, from the boot), collapsed to icons
below 1280px. From 1280px a simple form shows its list and the open document side by
side. Each form's typed state lives in `src/stores/` (not the page), so a change of
frame or pane keeps it; leaving with unsaved changes asks Save draft / Leave / Stay.

**Theme.** Light, dark or system, the same setting as the desk's (User → Desk Theme,
which the POS follows too): read at page load (set on `<html>` before the first
paint), saved back to the desk when changed here (sidebar menu → Theme; Me on phones).

Two kinds of screen, both thin: the document is always built on the server with
ERPNext's own functions, so permissions, validation and the other apps' hooks apply.

**Simple forms** (`/rx/f/<key>`): a Definition in `rx_ui/forms/` lists the few fields
and the item lines; the shared screens in `frontend/src/pages/forms/` draw any of them
(list, new, edit, view) through one API, `rx_ui.api.forms`. Each has **Open in desk**:
what's typed is saved as a draft first, then the desk form opens for the rest (taxes,
discounts, attachments). A document the form can't show faithfully (`complex()`) opens
read-only with the reason; submitted ones are view-only with Print / PDF. Plain fields a
site adds to the form's Quick View (rx_setup) show as extras; fields that change what
the document does (stock, returns, currency, taxes...) never do.

| Form | Key | Doctype |
|---|---|---|
| Request stock | `material_request` | Material Request |
| Supplier invoice | `supplier_invoice` | Purchase Invoice (from a delivery received) |
| Expense | `expense` | Journal Entry (expense account, paid with, branch cost center) |

Add one: a module in `rx_ui/forms/` with a `Definition` subclass as `DEF`, listed in
`rx_ui/forms/__init__.py`, and a test that builds a real document.

**Hand-built screens**, where the workflow is the point:

| Action | Screen | API |
|---|---|---|
| Receive purchase | `/rx/receive` | `rx_ui.api.receive` |
| Transfers: send for a request, push (to another branch: into its shop or its store, each listed when it has both, through its transit and received there; or within the branch to another of its warehouses for sale, e.g. Stores to Retail: straight, no transit or rider; a line in any of the item's units, the picker shown when it has more than one; **Save draft** keeps it unsent (nothing moves, no chat), listed under Transfers → Drafts to finish, send or discard); **Sent** lists what's on its way and the rest of the last 30 days with where each stands (Sent, Out for delivery, Delivered, Partly received, Received, Received with issues, Refused, Recalled, Moved); a transfer's page shows its steps with when and who, and what was sent; **Transfer note** prints it (the page's header, and after sending), **Pick sheet** prints a draft for picking (saving changes first), receive (damaged / missing), mark lost | `/rx/transfers`, `/rx/transfers/push` | `rx_ui.api.transfers` (on `rx_setup.transfers`) |
| Transfer requests' way through (rx_setup.transfer_requests): To approve — requests waiting for the sending branch's approver (when approval is on), Approve / Decline with a reason; Decline also on a request to send; My requests — the branch's own requests with where each stands (waiting, to send, part sent, declined and why, stopped, sent), Stop / Reopen; on a transfer on its way, Recall (the sender, before any is received) or Refuse and send back (the receiver, with a reason). The approval switch is in Settings → Transfers | `/rx/transfers` | `rx_ui.api.transfers` (on `rx_setup.transfer_requests`) |
| Sending for a request from a warehouse with logistic areas: each batch line shows where it's taken from (Auto: the areas holding it, in walking order; or one chosen, held stock left out); **Pick list** saves the request's ERPNext Pick List with the lines as chosen (a draft, replaced each time) and opens its Rx Pick List print | `/rx/transfers/send/<request>` | `rx_ui.api.transfers.request`, `.send`, `.pick_list` (on `rx_setup.logistic_areas`) |
| Transfer register (rx_setup's Transfer Register): totals (transfers, value sent, on their way, fill rate, received in full, days to send and in transit, problems, value damaged or lost), each transfer opening into its lines (asked, sent, received, damaged, lost, refused, on its way), or by route / item / receiving branch; filters in the address; values for managers only. From Transfers, and in the Stock and Manage workspaces | `/rx/transfer-register` | `rx_ui.api.transfer_report.get` (on `rx_setup.transfer_register`) |
| Transfer register chart: transfers sent each day (each week past two months), stacked by how they ended up, with tooltips and a legend to hide a status; first use of frappe-ui/charts | `/rx/transfer-register` | (the register's data) |
| Value sent by route: horizontal bars, from → to, largest first (the 10 largest), at valuation, for the filtered transfers; managers only. On the Overview as the Transfers by route card (opens the register by route) | `/rx/transfer-register`, `/rx/dashboard` | `routes` in the register's data; `rx_setup.home.widgets.transfer_routes` |
| Overview: the business at a glance on frappe-ui/charts — figures with deltas and a sales sparkline, sales over time against the period before, payments and sales by item group as donuts, top items / branches / staff / customers as bars, stock by expiry, busy hours heatmap (weekday × hour, last 4 weeks), lists; each card opens its rx_ui screen or the desk report; period picker; what each person sees follows Rx Home's widget roles and scope | `/rx/dashboard` | `rx_ui.api.dashboard.get` (on `rx_setup.home.dashboard`) |
| Page tabs: frappe-ui's Tabs, underline variant, the active tab's line 2px (PageTabs) | Transfers, Deliveries, Purchase orders, Approvals, Stock advice | — |
| Customers: balance, credit limit, recent sales, medication (Rx Care) | `/rx/customers` | `rx_ui.api.customers` |
| Return to a customer's account (credit note; cash refunds stay at the till) | `/rx/return/<sale>` | `rx_ui.api.returns` |
| Receive payment: a customer pays what they owe, oldest invoices first | `/rx/pay-in` | `rx_ui.api.payments` |
| Cheques (once Rx Setup takes cheques): customers' cheques by where they are (in hand, deposited, cleared, bounced) at the person's branches; tick and Deposit (bank account, slip; post-dated ones wait for their date), Mark cleared, Mark bounced with a reason (the receipt and deposit are cancelled, the invoices owed again); taken in Receive payment as Cheque with its number and date; sidebar count of cheques to bank | `/rx/cheques` | `rx_ui.api.cheques` (on `rx_setup.ui_api.cheques`) |
| Transfer funds: move money between the business's own accounts (bank the day's cash or MoMo): from one of the branch's ways to pay, with what it holds at the branch, to another bank or cash account; a reference when a bank is involved; one Internal Transfer payment entry on the branch's cost center, shown as a Transfer in Payments by method; for those who may create payment entries | `/rx/transfer-funds` | `rx_ui.api.funds` |
| Payments by method: one way to pay (Mobile Money, Card, a branch's cash...) at a branch over some days, every payment taken or paid out with a total for each day; period chips, cashier filter for managers, a cashier sees their own; Print gives an A4 sheet with a tick column and a sign-off. In Manage and Sell | `/rx/payments-by-method` | `rx_ui.api.payment_report.get` (on `rx_setup.payments_by_method`) |
| Pay a supplier: their open invoices, oldest due first | `/rx/pay-out` | `rx_ui.api.payments` |
| Links to Rx Home tiles (Open POS, Print label: whoever Rx Home shows them to), first on Home in every view (a workspace's, Everything), its screens under their workspace's name below | Home, sidebar | `rx_ui.api.boot.LINKS` |
| Rx Home's tiles for screens rx_ui has (Stock advice, At risk of expiry, Quote from a request, ADR reports, Deliveries and the rest) open the /rx screen: rx_ui's tiles stand in for the domain apps' desk tiles of the same key, quietly, with the same badges | `/app/rx-home` | `rx_ui.api.boot.home_tiles` (`stands_in`, rx_setup home/registry.py) |
| To do: work waiting (drafts, transfers, counts, expired stock, Rx Home's counts). An Rx Home count whose tile goes to the desk opens rx_ui's own screen when there is one and the person may use it (Deliveries, Stock advice, At risk of expiry, Quote from a request, ADR reports, Item list, Price list, Transfer stock, Count stock, Staff, Insurers, Credit customers, Supplier invoice, Expiring soon / Low stock in Stock health), with that screen's own count; otherwise the desk. Find (Ctrl K) does the same. The screens keep their own links to the desk | `/rx/todo` | `rx_ui.api.nav.todo`, `rx_ui.api.nav.rx_home` |
| Deliveries list the same ones as the desk's dispatch board: everything the person may read, held to their branches' warehouses (stores too) when they're limited to branches; one not tied to a warehouse yet shows too; one on a cancelled trip is waiting again (and sending it takes it off that trip first) | `/rx/deliveries` | `rx_ui.api.deliveries` |
| Approvals: purchase / sales orders waiting (lines against last purchase price, customer credit), Approve / Reject with a reason; Rx Home's two approval tiles open here | `/rx/approvals` | `rx_ui.api.approvals` |
| Today's sales: net sales against the same weekday last week, by hour, how it was paid, tills and open shifts, top items, staff, returns, latest sales; any past day; own / branch / all by Rx Home's sales scopes | `/rx/sales` | `rx_ui.api.sales` (on `rx_setup.home.widgets`) |
| Purchase orders: what to order (rx_stock's purchase suggestions for the branch, by supplier: tick, change quantities, Order → a draft to check), new orders (the simple form: rates from the supplier's price list), Place order through the approval workflow (Approve within the limit or for approvers, else Send for Approval), orders on their way with Receive; a placed order's **Change items** (the desk's Update Items: quantities, rates, lines added or removed, not below what's received; an approved order by its approver) and **Next step** (ordered → received → billed → paid, with Receive goods, Record supplier invoice or Pay supplier, and its deliveries and invoices) | `/rx/purchase-orders`, `/rx/f/purchase_order` | `rx_ui.api.purchasing`, `rx_ui.forms.purchase_order` |
| Items list: every item a page at a time, name, code, group, generic, stock in the person's warehouses, the till's price; search, by group, in stock / out / disabled; each opens its card. From Item lookup (All items) | `/rx/items` | `rx_ui.api.stock.items_list` |
| Batches: tabs With stock / Expiring (90 days) / Expired / All batches with counts, search by batch, item code or name, soonest expiry first, stock in the person's warehouses (counted from Serial and Batch Bundles like ERPNext's own batch qty); a batch shows its item, dates, supplier and the receipt it came in on, its stock per warehouse and elsewhere, its last 30 movements here; those who may change batches **Correct dates** (noted as a comment) and switch it off or on; an expired one with stock opens Write off. Item lookup's batch numbers open it | `/rx/batches`, `/rx/batches/<batch>` | `rx_ui.api.batches` |
| Return to supplier: choose the supplier (or come from their card, a batch, or Write off), then what goes back by batch and where it is now — the shelves or the branch's Expired-Damaged — with why (Expired, Near expiry, Damaged, Recalled, Wrong item, Overstock) and the supplier's reference. Each batch is matched to the deliveries it came on from that supplier, newest first, and one return is made per delivery (ERPNext's make_return_doc): a Purchase Receipt return, or a debit note where the invoice moves stock (off what's owed). Submitted when the person may, else a draft for a manager | `/rx/supplier-return` | `rx_ui.api.supplier_returns` |
| Returns made: **From customers** (credit notes: at the till or to the account) and **To suppliers** (goods returns and debit notes), from the person's warehouses and their Expired-Damaged ones, newest first, over 30 days / 90 days / 12 months / all, searched by party, number or the sale / delivery it was against; how many and how much; drafts marked; each opens its document and what it was against. In Sell and Buy | `/rx/returns` | `rx_ui.api.return_notes` |
| Reports, in their own **Reports** workspace (the Overview moved there too; the Transfer register is in it as well as Stock): **All reports** lists them by section with RxPharm Plus's own report screens; each report is a screen of the workspace (sidebar, Find) at `/rx/report/<key>`: a period picker (today … this year, or dates), the report's filters (branches and warehouses only the person's own, refused otherwise; the last used kept on the device), figure cards, a chart (frappe-ui/charts, loaded only when there is one), a table on frappe-ui/list (sortable, totals, cells opening items / customers / suppliers / batches / documents, a page at a time, a few columns on a phone, sideways scroll for wide ones), Refresh, Export (Excel / CSV, every row and column, for those the desk lets export) and In the desk with the same filters. Results kept two minutes. Each app defines its reports in its `ui_api.reports` (contract in `rx_ui.api.reports`); ERPNext's in `rx_ui.api.report_defs`. First two: Sales and expenses (rx_setup), Stock balance (ERPNext) | `/rx/reports`, `/rx/report/<key>` | `rx_ui.api.reports` |
| Reports, phase 1 (sales and money): **Sales analytics** (ERPNext; by week / month / quarter / year, by item group, item, customer or customer group; for those not held to branches, as it can't be limited to one), **Gross profit** (ERPNext; by item group, item, customer or month; sales, cost, profit and margin; the person's branches' cost centres), **Debtors** (ERPNext's receivables summary; owed by age, 0–30 to over 120 days), **Customer sales**, **Sales by ATC group**, **Insurance claims** (an insurer to choose first) and **Customer statement** (a customer to choose first; Receive payment from it; the customer's card opens it). Every report can be **printed**: its filters, figures and rows on a page of their own. Trees (Sales analytics) are indented, their totals counted once; a report's own Total row is left to the screen's totals | `/rx/report/sales-analytics`, `gross-profit`, `debtors`, `customer-sales`, `sales-by-atc-group`, `insurance-claims`, `customer-statement` | `rx_ui.api.report_defs`, `rx_setup.ui_api.reports` |
| Reports, phase 2 (stock): **Expired and damaged** (rx_stock; written off, at risk of expiring, by supplier, to destroy, destroyed — each with its own filters and the period only where it counts), **Stock cover** (days of cover, the shortest charted, against the reorder point), **Demand forecast**, **Stock usage** (opening to closing; the most sold charted), **Count variance** (counts open on their page here), **Stock by area** and **Items by location** (rx_setup; a warehouse to choose, its areas or zones as a tree), and **Debts written off** (rx_setup, in Money; company-wide, so for those not held to branches). rx_stock's are in `rx_stock.ui_api.report_definitions` | `/rx/report/expired-and-damaged`, `stock-cover`, `demand-forecast`, `stock-usage`, `count-variance`, `stock-by-area`, `items-by-location`, `debt-write-offs` | `rx_stock.ui_api.report_definitions`, `rx_setup.ui_api.reports` |
| Reports, phase 3 (buying): **Purchase analytics** (ERPNext; by week / month / quarter / year, by supplier, supplier group, item or item group; for those not held to branches), **Purchase register** (ERPNext; every supplier invoice and debit note — so net of returns — with net, tax, total, still owed and the largest suppliers charted; the person's branch), **Creditors** (ERPNext's payables summary, in Money; owed by age), **Supplier price comparison** (rx_setup; each supplier's price, the cheapest, the last paid and the saving) and **Supplier invoice imports** (rx_stock; how many lines matched by themselves). A link's filters (`?only_compared=0`) are read as their kind | `/rx/report/purchase-analytics`, `purchase-register`, `creditors`, `supplier-price-comparison`, `supplier-invoice-imports` | `rx_ui.api.report_defs`, `rx_setup.ui_api.reports`, `rx_stock.ui_api.report_definitions` |
| Reports, phase 4 (compliance and care): **Controlled drug register** (rx_stock; each drug's movements with patient and prescriber on sales and the running balance, by drug and warehouse; printed in landscape), **Controlled daily consumption** (day by day under each drug, the issued line charted), **Controlled stock** (held on a day; the drug picker offers controlled drugs only), **ADR register**, **Patient vitals**, **Refills due** (rx_care; reports, patients and medication open their pages here), **Substitutions** (rx_setup, in Sales), **Staff access** and **Offline batch changes** (rx_setup; open / resolved / all). Ticks show as ✓, date-times as dates and times; wide reports print in landscape | `/rx/report/controlled-drug-register`, `controlled-daily-consumption`, `controlled-stock`, `adr-register`, `patient-vitals`, `refills-due`, `substitutions`, `staff-access`, `offline-batch-changes` | `rx_stock` / `rx_care.ui_api.report_definitions`, `rx_setup.ui_api.reports` |
| Reports, phase 5 (delivery and the rest): **Deliveries**, **Courier performance** and **Pay on delivery reconciliation** (rx_delivery, in a Delivery section; the reconciliation's "What to do" note and its check against the clearing account; settled sales on a tick), **Services sold** (by service, branch, day or cashier, or each sale; the service picker offers non-stock items only), **Customer requests** (each opens its request here), **Asked for** (pings), **Forecast accuracy** (its first column opens the item, branch or group it's grouped by: links `@link`) | `/rx/report/deliveries`, `courier-performance`, `pay-on-delivery-reconciliation`, `services-sold`, `customer-requests`, `pings`, `forecast-accuracy` | `rx_delivery` / `rx_stock.ui_api.report_definitions` |
| Deliveries and Services sold show fewer columns on screen and in print (Deliveries: delivery, date, customer, zone, courier, status, to collect, collected, as, sale → door, not delivered because; Services sold: no average price, customers, busiest or stock used). Excel / CSV still have every column | `rx_delivery` v0.16.1, `rx_stock` v0.54.1 (definitions only) | `columns` in each definition |
| Reports on a phone: the period as a dropdown and a **Filters** button (how many are set) in one row, the rest opening below (open already when the report needs something chosen), so the figures and chart come first; Refresh, Print, Export and In the desk in the header's **⋯** menu; the table's few columns fit the width (numbers narrow, text sharing the rest); a tick has no blank line above it when the filters are in one column | `/rx/report/<key>` on a phone | `ReportFilters.vue` (`compact`), `ReportTable.vue`, `Report.vue` |
| A report's figures are frappe-ui **number cards** (`NumberCard` from frappe-ui/charts): money, percentages and counts formatted, a report's own text figure ("100%", "636 min") shown as it is, red / green / amber kept. Reports only: the Overview and other pages are unchanged | `/rx/report/<key>` | `Report.vue` |
| **Calendar** (sidebar, below To do; on a phone a button in To do's header), on frappe-ui's experimental Calendar: open **customer requests** on their needed-by day (amber, late orange → the request), **refills due** on the medication's next refill day (violet, overdue orange → the medication), and **events** people schedule (Frappe Events: click a day or a time to add one, click one to change it, drag to move it; *Everyone* or *Just me* = Public / Private; colour, note, all day or times, over several days). Chips show or hide each kind. Only whoever made an event changes, moves or deletes it (a System Manager any); a repeating event is changed in the desk; a request's or refill's date stays its record's (a drag puts it back). Month, Week, Day, Agenda; a phone opens on the Agenda (Month and Agenda) | `/rx/calendar` | `rx_ui.api.calendar` (`get`, `event`, `save_event`, `move_event`, `delete_event`), `pages/Calendar.vue` |
| A report's filter dropdowns and dates are **filled** (frappe-ui's `subtle`: a gray background, no border), the period picker on a phone too. Forms and other screens keep the outlined ones (`LinkInput` takes `variant`, default outline) | `/rx/report/<key>` | `ReportFilters.vue`, `form/LinkInput.vue` |
| Calendar events for **one branch**: *Who sees it* is Everyone, **My branch** (the branch you're working at, or another of yours when you have more than one) or Just me; a branch event shows its branch, and only that branch's staff (its maker, and people who see every branch) see it, in RxPharm Plus and the desk (rx_setup holds it). Needs rx_setup 1.192.0 (compat) | `/rx/calendar` | `rx_ui.api.calendar` (`who`, `branch`; `branches`, `my_branch`), `rx_setup.ui_api.events` |
| Settings → Till: **Send to RxLabel** (rx_setup's Send to label from the till) | `/rx/settings` | `rx_ui.api.settings` (`sb_send_to_label`) |
| Stock in & repack: **Stock in** (a Material Receipt) for stock that comes without a purchase — free or bonus goods, samples and donations (at nothing unless given a value), or another reason with a value suggested from the item's cost — each line with its batch and expiry (made if new), from whom, a note; **Repack**: one item and batch broken into another item in the same warehouse, the new batch keeping the old one's expiry and the value moving across. A type switched off in Rx Setup → Stock Entry Types says so. Submitted when the person may, else a draft | `/rx/stock-in` | `rx_ui.api.stock_in` |
| Alternatives on the item card (as the desk's Alternatives button: rx_setup's engine): stock in one of the person's warehouses, quantity needed, match level, stock, expiry, the till price, other branches; Pin puts one on the item's Alternatives | `/rx/lookup` | `rx_ui.api.stock.alternatives` |
| Update notice (as the desk's Version Updated): the page notes the build it loaded (the built page and the apps' versions), checks it when the tab comes back into view and every 10 minutes, and offers Refresh when it changed | every page | `rx_ui.api.boot.version` |
| Items: a new item in one form (name, group, generic — suggested from the name, a new one made with its ingredient, strength, form and ATC code when picked — dosage form, unit and the other units it comes in (1 Box = 100 Tablet), storage, controlled, barcode, price, alternatives — same generic / same ATC class suggested, or any item; the code from the group's prefix), and from Item lookup's card: change a price (the pricing rule's figure from the last cost offered; keep it fixed) and set the shelf | `/rx/new-item`, `/rx/lookup` | `rx_ui.api.items` |
| Tills and shifts (POS Next, managers): tills open now with their sales, one left open from an earlier day flagged; Close the till for its cashier (POS Next's own closing: expected by way of payment, the counts typed here); closings of the last 14 days, short / over / balanced, each with its count by way of payment, sales, returns, credit sales, money paid out | `/rx/shifts` | `rx_ui.api.shifts` |
| Offline sales (rx_setup's Rx POS Offline Issue, managers): offline sales not saved (the error, the tries, the sale as the till sent it to enter again) and saved with another batch (picked vs recorded); Mark resolved with what was done | `/rx/offline` | `rx_ui.api.offline` |
| Quote from a request (rx_stock): upload a customer's LPO, tender list or photo (read at once, or in the background for a PDF / photo), review each line (our item, quantity, price, stock, checks; offer something instead; untick what isn't quoted), Make the quotation → a draft Quotation; add the customer read off the request | `/rx/quotes` | `rx_ui.api.quotes` (on `rx_stock.quotation_import`) |
| Adverse reactions (Rx Care, pharmacists): the FDA Blue Form in short (what happened, how serious, the patient filled from their record, suspected products from one of their sales with batch and expiry, the reporter), due dates (7 days serious, 28 others), Ready / Sent to FDA / Closed, the FDA print and PDF | `/rx/adr` | `rx_ui.api.adr` (on `rx_care.adr`) |
| Approve a customer for credit (rx_setup's Rx Credit Customer): from the customer card, may buy on account, limit and days to pay; approval counts at once, the terms reach the Customer through rx_setup's apply for that customer | `/rx/customers/<customer>` | `rx_ui.api.customers` |
| Sales order (simple form): customer, price list (switching it prices every line again; a typed rate wins), from which warehouse (a central store's only when its branch has Sells by Order), deliver by; Confirm order through rx_setup's sales order approval when it's on | `/rx/f/sales_order` | `rx_ui.forms.sales_order` |
| Taxes and discounts (sales orders, quotations, purchase orders, supplier invoices): **Taxes**, a tax template of the company or No taxes, following ERPNext's choice (the supplier's or customer's, else the company's default) until one is picked; a **Discounts** switch (frappe-ui's Switch; off drawn as an outline with a grey thumb so it shows in light and dark), the screen's own (off, the form stays simple: no discount boxes; on when the document has a discount, else as this browser last chose for the form; switching it off clears the discounts typed); with it on, a **discount %** on each line (its price stays the price before discount; not on a line whose price is fixed by Maintain Same Rate) and an **order discount**, a % or an amount off the total before tax; the totals worked out by the server while typing (items, order discount, before tax, each tax, total; prices with tax inside them shown as such). Sales stay within rx_setup's discount limit for the person: over it, a note while typing and the save refused. The template's rows take the order's cost center (the branch's). A document whose taxes were set by hand or differ from their template, or with a discount on the grand total, opens read only with a link to the desk | `/rx/f/sales_order`, `/rx/f/quotation`, `/rx/f/purchase_order`, `/rx/f/supplier_invoice` | `rx_ui.forms.money`, `rx_ui.api.forms.preview` |
| Units on the same four: a line in any of its item's units (UOM), the picker shown only when the item has more than one ("Box (10 Nos)"). A new line takes the item's purchase or sales unit, else its stock unit, priced in it: a sales list's own price for that unit, else its stock-unit price × the unit's factor; purchases, the last purchase rate × the factor. Choosing another unit prices the line again (the quantity stays, in the new unit), and so does switching the price list. The conversion factor is always the item's, never the screen's; a unit the item hasn't is refused. Lines from a delivery or an order keep their unit, as do a placed order's kept lines when its items change | same | `rx_ui.forms.base` (`Lines.units`, `units_of`, `set_unit`), `rx_ui.api.forms.unit_rates` |
| Quotation (simple form): customer, price list (switching it prices every line again; a typed rate wins), from which warehouse, valid till (CRM Settings' days, else a month); Confirm quotation submits it. Its Next step: **Make sales order** (ERPNext's mapping, so the quotation shows Ordered) as a draft order to check and confirm, and the orders made from it; list tabs Open / Expired. Quotations from Quote from a request open here too | `/rx/f/quotation` | `rx_ui.forms.quotation`, `rx_ui.api.quotations.make_sales_order` |
| Sales order Next step (by the selling flow, rules in `rx_setup.sell_steps`): progress (ordered, picked, issued % — the goods out of stock, invoiced %, then the rider's delivery when there is one), what's missing for the stock and the accounts, the step to do — Invoice and issue (with Delivery note first as the option: the goods out now, invoiced later from the note), or Issue goods then Invoice what's issued; Receive payment while its invoices are owed; Pick list where the warehouse picks by area (the step that then moves the stock asks to confirm it was picked, confirms it and makes its document from it, so no pick list is left open); Send with a rider for what was delivered — each confirmed with its lines and total (short stock stops it), then made and submitted; the documents made, opening here. List tabs To issue / To bill (To invoice), and To do counts. Delivery notes have a read-only view | `/rx/f/sales_order/<name>`, `/rx/doc/delivery-note/<name>` | `rx_ui.api.sell_steps.preview` / `.run`, `rx_ui.api.forms.get` |
| **Pick lists** (Stock): pick lists in my warehouses — Open (to pick) and Confirmed (picked, waiting to be delivered), searchable; a pick list's page shows each line's warehouse, areas and batch, and while a draft the quantity picked (0 takes the line off: delivered short) and the batch taken (only one that holds the stock), with Save picks, Confirm picked (a sales order's), Discard, Print (Rx Pick List) and the order or transfer it's for. The sales order's Next step, its pick-list document and the transfer request now open it here, not the desk | `/rx/pick-lists`, `/rx/pick-lists/<name>` | `rx_ui.api.pick_lists` (on ERPNext Pick List; `rx_setup.logistic_areas` areas) |
| New supplier: company or person, phone and email (the primary contact), group, tax ID; a name already there asks first. From Suppliers (and "Add …" when a search finds nobody) | `/rx/suppliers` | `rx_ui.api.suppliers` |
| Pricing (rx_setup's pricing): Prices — items whose price from cost differs (to raise, no price, above the rule, no cost yet, kept fixed), tick and Set N prices; Markups — the default and Markup by Item Group, every row (for every price list or one list), with gross profit; Rules — which price list prices from cost or from another list, on which stock coming in, into where, markup, rounding; Price lists — add, turn on / off; Setup — the Pricing settings. Each tab loads when opened | `/rx/pricing` | `rx_ui.api.pricing` (on `rx_setup.pricing`) |
| Asked for (rx_stock's Rx Ping): what customers asked for per branch, our item or typed freely, times asked and how many, customers waiting, stock here now, last asked; by status / branch, search; count an ask (our items and earlier asks suggested, close spellings too); an ask's recent asks, spellings, waiting customers; managers mark ordered / stocked / dismissed or merge spellings | `/rx/pings` | `rx_ui.api.pings` (on `rx_stock.pings`) |
| Customer requests (rx_stock's Rx Customer Request): products promised to a customer, by status (open, late, arrived, given, closed) / branch, search by name, phone or product; take one (customer found by name or phone, needed by, products, note; each product pinged); a request — give, something else instead, not available, call / WhatsApp, managers close with a reason or reopen. Sidebar count: arrived or late | `/rx/requests` | `rx_ui.api.customer_requests` (on `rx_stock.requests`) |
| Item names (rx_stock's Rx Supplier Item Alias): the wording suppliers use on invoices and customers on requests for our items, as rx_stock compares it; search, by supplier / customer; point one at another item, remove one (stock / purchase managers), add one before the first invoice. Rx_stock learns them as imported lines are confirmed | `/rx/item-names` | `rx_ui.api.item_names` |
| Couriers and zones (rx_delivery's Rx Courier, Rx Delivery Zone, Rx Delivery Settings; dispatchers and managers): couriers with kind, phone, how they record runs, vehicle, pay, last 30 days, out now, cash not yet cashed up; add or change one (rx_delivery keeps their Driver and Vehicle); zones with fee, per-km guide, neighbourhoods; Setup — till button, city, unbilled orders, what couriers see, run links, delivery codes, customer messages. From Deliveries too | `/rx/couriers` | `rx_ui.api.couriers` |
| Generics and ATC codes (rx_setup's Rx Generic and WHO ATC list): generics with their ATC code and WHO substance, items using each (open one to see them), with / without a code, off; add or change one (rx_setup tidies it; warnings shown), with rx_setup's ATC suggestion and a search of the WHO list; Codes to fill — generics without a code, a page at a time, each with a suggestion, ticked and set (their items without a code too); ATC lookup — search by code or substance, browse a group and subgroup, a code's generics and items here | `/rx/generics` | `rx_ui.api.generics` (on `rx_setup.atc`, `rx_setup.atc_match`) |
| Shelves and areas (rx_setup's shelf locations and logistic areas), per warehouse (stores too): shelves in walk order by zone / area, how many items at each (open one to see them); add or change one; Make shelves — a block of aisles × shelves × positions, previewed; Not on a shelf — items in stock with no shelf there, tick and put them on one; Areas — slots used, items, what each accepts; change, add, or turn areas on (previewed) | `/rx/shelves` | `rx_ui.api.shelves` (on `rx_setup.shelf_locations`, `rx_setup.logistic_areas`) |
| Branches (rx_setup's Rx Branch): shops and central stores, open or closed, tills, staff; a branch's page — code, phone, email, licence no., address, supplied by, tills (numbered or named), changed by the owner (Rx Setup then applies that branch: new tills get a POS profile, removed ones are turned off); each till's POS profile (warehouse, price list, ways to pay, users, open now) and the Manager POS, read only; close / reopen; the RxPharm administrator adds branches | `/rx/branches` | `rx_ui.api.branches` |
| Payment methods (rx_setup's Rx Payment Method; owner and accounts managers): in POS button order, type, own per branch or shared, the modes of payment and accounts made for each branch, each account's balance, tills offering it; add one or change the order (rx_setup then applies it to every branch; type / per branch stay fixed once made) | `/rx/payment-methods` | `rx_ui.api.payment_methods` |
| Bank accounts (rx_setup's Rx Bank Account), on the Payment methods page: bank, number, the default one, the account made under Bank Accounts and its balance; add one (rx_setup then makes the account, the Bank and ERPNext's Bank Account). Where Transfer funds banks the takings | `/rx/payment-methods` | `rx_ui.api.payment_methods.add_bank` |
| Staff (rx_setup's Rx Staff, under its Rx Setup User rules: owners all, branch managers their branches' staff, never themselves or a privileged role): role and other roles, branches, signed in or not yet, on / off; add or change someone, optionally with an ERPNext Employee (gender, date of birth, joining date; shown as a link once made), turn them off or on (Rx Setup makes or updates their login, access and employee record, in the background); a first sign-in link (emailed, or copied to pass on) for someone who has never signed in. rx_ui never shows a password | `/rx/staff` | `rx_ui.api.staff` |
| Credit customers (rx_setup's Rx Credit Customer): allowed / stopped / off, search by name or TIN, what each owes and how much is overdue, limit and days (their own or the group's); add an existing customer or a new organization / person, change one (Rx Setup makes or updates the customer, in the background); the credit groups; Setup — the credit settings | `/rx/credit` | `rx_ui.api.credit` |
| Insurers (rx_setup's Rx Insurer): price list and items covered, co-pay, what the Manager POS asks (member number, claim code, prescriber), what each owes; add or change one (Rx Setup makes its customer, receivable account and POS price list); its members (Rx Insured Patient), searchable | `/rx/insurers` | `rx_ui.api.insurers` |
| Settings (a frappe-ui settings dialog, opened from the account menu, your name, Me on a phone, `/settings` or Ctrl+Shift+,; full screen on a phone): You — Profile (name and phone), Password, Preferences (branch, workspace, theme), Pinned; Pharmacy (who may use Settings): every Rx Setup Settings section — Business, Till (POS, Manager POS, screen, search, cart preview, receipt), Pricing, Buying (purchasing flow, PO approval), Selling (wholesale flow, credit customers, controlled drugs), Stock and items (item groups, codes, new items, units, counts, shelves, alternatives, transfers, pings), Printing (letterheads and the documents table), Chat, Accounts (taxes, withholding, write-offs, cheques); Advanced → Platform, for the RxPharm administrator only (System Manager; the server neither lists nor opens them for anyone else): company, naming, modules, features, stock policy, warehouses, RxLabel, Quick View tabs, Rx Home (tiles, dashboard), branding, email, numbering, administration, drift check, backups, with After Apply on those Preview & Apply writes to the system; passwords and licence keys are never drawn (set in the desk or from the environment); what only the desk form can do (the POS Next JSON, Quick View tabs' fields, roles on Rx Home tiles and widgets, the edition preset, the last drift check) is linked under its section as In the desk, opening the form at that option; Advanced → Preview & Apply, for whoever Rx Setup lets apply (the owner and the administrator): the last run and its record, Preview (counts, problems that stop Apply, each step's changes, what's already right on request), Apply with a confirm, its steps as they finish (polled), the result; with no background worker running, Apply is greyed out under a note saying so, and a run already queued shows as waiting for a worker; new users' passwords are never fetched: it says how many wait and links to Rx Setup in the desk, which shows them once; All settings with a search that opens the sections that match, then one tab per group, each section a collapsible card loaded when opened and saved alone through Rx Setup's checks; tables edited row by row; picking a purchase or selling flow fills in its ticks (Custom when they differ), as the desk form does; Set up — the screens set once (branches, payment methods, insurers, generics, shelves, item names, bundles) open as pages. Closing (the × at the top right, Esc, or outside the dialog) with unsaved changes asks first; the rest stays on the desk form | `/rx/settings` (opens the dialog; `?open=<section>`, `?tab=profile…`) | `rx_ui.api.settings`, `rx_ui.api.setup_apply`, `rx_ui.api.account` |
| Patients' medication (Rx Care's Rx Chronic Medication): by patient, active / paused / stopped; start a medicine (condition, medicine, dose, how often, refill size and days, prescriber), change, pause, stop, restart; its refills. From the customer card too | `/rx/medication` | `rx_ui.api.care_more` |
| Referrals (Rx Care's Rx Referral): who to, urgency, why, which readings / tests / notes / medication go with it; printed with Rx Care's health record. The customer card has Refer and Health record | `/rx/referrals` | `rx_ui.api.care_more` |
| Product bundles (ERPNext's Product Bundle): items sold together as one (a kit, a pack): its name (an item of its own, not kept in stock, coded from its group), the items in it with quantities, its price with what the items come to beside it; edit, turn off | `/rx/bundles` | `rx_ui.api.bundles` |
| New customer: a person or a company, phone and email (the primary contact), address (street or landmark and town: the primary address, ERPNext's, in the company's country), group, gender, date of birth and allergies (Rx Care); a phone another customer has asks first. From Customers (and "Add …" when a search finds nobody) | `/rx/customers` | `rx_ui.api.customers` |
| Suppliers: what we owe (overdue), bought in 12 months, their prices for what we buy most (last, change, trend), unpaid invoices, open orders and recent deliveries at the person's branches; New order, Receive and Pay from the card | `/rx/suppliers` | `rx_ui.api.suppliers` |
| Deliveries (rx_delivery): waiting by zone (mark packed, a pharmacist checks controlled ones, pick some and a courier, Send out), out by trip (record delivered / not delivered, WhatsApp the customer), not delivered (try again / returned), delivered today, cash couriers hold; the person's branches only | `/rx/deliveries` | `rx_ui.api.deliveries` |
| Courier cash-up (rx_delivery's Rx Courier Cash-up): from what couriers hold on Deliveries, their deliveries since the last cash-up, cash and MoMo collected, what they earned, what to hand in; the amounts handed in (short / over as typed), Cash up books their pay, the money and any shortfall; their earlier cash-ups | `/rx/deliveries/cash-up/<courier>` | `rx_ui.api.cashup` |
| Refills due (Rx Care): patients whose medication is due this week or overdue, with Call, Sell at the till (the till opens with the customer chosen) and Vitals | `/rx/refills` | `rx_ui.api.care` |
| Record vitals (an Rx Health Check): BP, pulse, SpO₂, temperature, weight / height with BMI, tests; confidential tests only for pharmacists, with consent. Also from the customer card | `/rx/vitals/<customer>` | `rx_ui.api.care` |
| Item lookup → Duplicate, for those who may add items: the whole item copied as the desk's Duplicate does (units, defaults, taxes, reorder levels, alternatives…; not its barcodes or prices), with the name and group given, under the next free code from rx_setup's item codes (a site that types codes gives one, CODE-2 offered); the copy's card opens. Not for variants (made from their template in the desk) | `/rx/lookup?item=<code>` | `rx_ui.api.items.duplicate_context` / `.duplicate` |
| Groups and brands (Settings → Set up): item, customer and supplier groups (trees) and brands and manufacturers — add, rename, move under another group, switch off (rx_setup's Disabled check: no longer offered when picking one; what uses it keeps it), delete what nothing uses; each row says how many items, customers or suppliers use it; the list's own fields (an item group's code prefix, a customer group's default price list and payment terms, a supplier group's terms, a brand's description, a manufacturer's full name and country). A group can be made a group of groups (or back, with nothing under it); groups on the tills' tabs (Settings → Till → Till Group Tabs) are marked. Rx Setup's item groups are changed in Settings → Item Groups, a credit group's terms on Credit | `/rx/lists/<kind>` | `rx_ui.api.masters` |
| Read-only views: a sale or credit note, supplier invoice, delivery received, payment, stock movement (who, when, lines with batches and expiry, totals, paid / still owed, linked documents opening here too; print, PDF, desk). Customer and supplier cards, Today's sales, returns, payments, transfers and notifications open these instead of the desk | `/rx/doc/<doctype>/<name>` | `rx_ui.api.docs` |
| Document actions (⋯ beside a document's own buttons, on its simple form and its read-only view), each only for those whose permissions allow it and only when it applies: Duplicate (a new, unsaved one in the same form with its fields and lines — not what's received or billed, nor the documents it came from; a date already past starts afresh); an order Hold / Resume, Close / Re-open (purchase and sales orders); a stock request Stop / Re-open; Cancel (submitted); Delete (draft or cancelled); Amend (cancelled: a new draft to correct, opening here). Each says what it does first; cancel, close, hold and stop take an optional reason, kept as a comment. ERPNext does the work, with its own checks (e.g. a cancel refused while later documents point at it) | `/rx/f/<form>/<name>`, `/rx/doc/<doctype>/<name>` | `rx_ui.api.doc_actions` |
| Item lookup / price check (the phones' Scan tab) | `/rx/lookup` | `rx_ui.api.stock` |
| Stock advice (rx_stock): transfers between branches and batches at risk of expiry for the person's branches, by priority with the reason; tick, change quantities, Move (draft transfer requests in the simple form) or Take on; Dismiss with Rx Stock's reasons for 7–90 days (also on Purchase orders' suggestions) | `/rx/advice` | `rx_ui.api.advice` (on `rx_stock.demand.advice`) |
| Stock health: a branch's running low (with open stock advice), expiring / expired batches and stock not sold for 90 days; each item opens its card | `/rx/stock-health` | `rx_ui.api.health` |
| RxPharmily (when rx_pharmily is installed, switched on in Rx Setup Settings → Features and connected; for those rx_pharmily lets answer): MediScope requests from other facilities, each with your matching item (and how sure), in stock / out of stock / not stocked, stock by branch and your price; All / I have it / Answered, search; Respond or Update: your item (kept for next time, not sent), Full or Partial, where, cost, comment, never quantities. A request's photo opens docked beside the list, as on the POS (another swaps it, Esc closes; full screen on a phone). Asked by us: your requests on MediScope, open first, with the answers (facility, Full or Partial, where, cost, note, Call), Check for new ones, Went with this (fulfilled), Close, Cancel. Ask on MediScope here, from Asked for (an open ask) or a Customer Request (a waiting line): what you're looking for, a note, answers by, every facility or your region, a photo. RxRFQs: open requests for quotation (buyer, lines, when quotes close) with the quote made from each and where it stands (draft, submitted, sent); Review: your item for each line (suggested, how sure; a line without one is left out), quantity, unit, rate (no line without a rate), Create quotation (a draft; taxes and charges in the desk), Submit with the delivery date (no line at no price), Send to RxPharmily, Send again. Awards: awards won in the last 180 days, Review, Create sales order (a draft on your branch: its warehouse and cost center), opened in the Sales order form. Sidebar count of requests you can fill and of yours with answers. Connecting and price sharing stay on the desk | `/rx/rxpharmily` | `rx_ui.api.rxpharmily`, `rx_pharmily.ui_api` |
| Stock count: To count (the counter's sheet of an open count). Count managers also get All counts (open, posted, cancelled) and New count (warehouse and area, full / partial / spot, blind, date); a count's page lists a partial count's items (searched, or a shelf zone's), Start counting, the lines counted so far and by whom, each counter's sheet, Close counting, stock at the start against counted with the difference and its value (selling goes on while counting: what went out or came in before a line was counted is shown and allowed for, rx_stock), keep or zero what nobody counted, Reopen, Post (one Stock Reconciliation, linked), Cancel | `/rx/count`, `/rx/count/<count>`, `/rx/counts/<count>` | `rx_stock.ui_api` (`count_*`, `session_*`, `rx_stock.count_manage`) |
| Write off expired / damaged stock: Write off — expired batches (ticked) or damaged stock (scanned) out of a shelf warehouse into the branch's Expired-Damaged (a transfer with its reason); To destroy — what waits there, recorded as destroyed with the date, authority (FDA, EPA, Other), its reference / certificate no., witnesses and the certificate (rx_stock's Destroyed entry: the value leaves the books here, against the branch's cost center) | `/rx/write-off`, `?tab=destroy` | `rx_ui.api.stock` (rx_stock's Expired / Damaged / Destroyed entries) |

Scanning: a hardware scanner (types the code, then Enter), typing, or on phones whose
browser reads barcodes (BarcodeDetector: Chrome on Android) the camera.

## Build

    cd frontend && npm install && npm run build      # -> rx_ui/public/frontend, rx_ui/www/rx.html

Dev server with the bench behind it (proxies /api, /assets to the site):

    cd frontend && npm run dev      # http://localhost:8080/rx

Install on a bench: `bench get-app <repo>`, `bench --site <site> install-app rx_ui`.


## The default view

rx_ui is where regular staff work; the desk is for power users (more actions, full lists and
reports).

- **Who lands where.** After logging in, staff land in `/rx`, and the desk's front door (`/desk`,
  `/app`, the site's root) takes them there too (a 302, so nothing sticks in browsers). System
  Managers and anyone with the **Rx Power User** role keep the desk. Give the role in the desk:
  User → Roles.
- **The desk stays reachable.** Links to a desk page (a sales invoice, a report) work as before;
  the Desk link in /rx's menu opens Rx Home in the desk; `/desk?desk=1` opens the front door.
- **Keeping the desk as everyone's landing:** `bench --site <site> set-config rx_ui_default 0`.
- **To do** also has the desk's assignments (Done closes one) and notifications (opening one marks
  it read); **My account** (Me, or the account menu) edits name and phone and changes the
  password.

## Staying fast

The one rule: rx_ui stays instant. Heavy lists and reports stay in the desk; rx_ui shows a
summary and links there.

- **Size**: `yarn build` checks the files after building (`frontend/scripts/budget.mjs`): the main
  bundle ≤ 200 KB gzipped, styles ≤ 60 KB, any other chunk (a page) ≤ 30 KB, and ECharts ≤ 260 KB
  (below). Over budget, the build fails.
- **Charts**: interactive charts use frappe-ui's `frappe-ui/charts` (BarChart, LineChart, AreaChart,
  DonutChart, NumberCard…), drawn with ECharts as SVG. ECharts is its own chunk (`charts-echarts`,
  about 190 KB gzipped with the axis charts) that only pages with a chart load, once, then from the
  browser's cache; the main bundle doesn't grow. Import the chart components a page uses by name
  (`import { BarChart } from "frappe-ui/charts"`), never the whole module, so only those parts of
  ECharts are built in. Give the chart a height (its card), colour series with the
  `var(--chart-*)` tokens so they follow the theme, and keep the numbers on the server.
  In dark, a chart's card is #242424 (`.rx-chart` on the card, `index.css`), as in frappe-ui's
  own dark samples.
- **Server**: `bench --site <site> execute rx_ui.perf.run --kwargs "{'user': '<email>'}"` times
  each screen's call as that person (median of 5); any over 300 ms fails. Run it on a site with
  real-sized data before a release.
- **Lists**: capped (20–50 rows) and searched on the server, with the rest in the desk.
- **One call per screen**: each page gets what it shows in one request.

## Boundaries with the domain apps

rx_ui shows, shapes, defaults and checks who may open a screen; a rule that must hold
however a document is made lives in the domain app (the document's validation or a hook),
and rx_ui only says it kindly. rx_ui reaches a domain app through its `ui_api` only:
`rx_stock.ui_api`, `rx_care.ui_api`, `rx_delivery.ui_api` and the `rx_setup.ui_api` package
(one module per area); POS Next only through `rx_setup.ui_api.pos`.
`tests/test_boundaries.py` fails on any import, string path or page call past it, or on a
private name.

**Which versions fit.** rx_setup and rx_stock are `required_apps`; rx_care and rx_delivery are
optional. `rx_ui/compat.py` names the oldest version of each that this Rx UI works with and the
`ui_api` CONTRACT it was written against (a ui_api raises CONTRACT when a name rx_ui relies on
is removed or changes shape). `bench migrate` stops before changing anything when an installed
app is too old or speaks another contract, and says what to update; `RX_UI_SKIP_COMPAT=1` lets
an emergency migrate through. System Managers also see the same lines in a bar at the top of
/rx, in case the code was updated without a migrate; nobody else does. When a domain app's
ui_api changes, raise the minimum in `compat.py` with the rx_ui release that needs it
(`tests/test_compat.py` checks the bench's apps fit).

## Screens switched off

A screen still being built, or not wanted yet, is switched off in code: `"disabled": True` on
its action in `rx_ui/api/boot.py` (`ACTIONS`), or `disabled = True` on a simple form's
Definition (`rx_ui/forms`). It's then offered nowhere — sidebar, Home, search, Settings → Set
up, the links on other screens — and its address goes Home; its code and endpoints stay.
`rx_ui_show_disabled: 1` in a site's `site_config.json` shows them all (a developer's site).
Off now: Item names.

## Workspaces and the sidebar

The screens are grouped in **workspaces** by the work they're for (`rx_ui.workspaces`):
**Sell** (the counter), **Care** (refills, vitals, patients' medication, referrals, ADR),
**Stock**, **Buy**, **Manage** (tills, offline sales, approvals, expenses, money in and out). A screen's workspace comes from its section; Receive purchase
is in Stock and Buy, Receive payment, Cheques, Transfer funds and Payments by method in Sell and Manage, Pay a supplier in Buy and Manage, Customers in Sell and
Care.
People see only workspaces with screens they may use; with one, there's no switcher.

Sidebar: the header (branch, theme… in its menu) and the workspace switcher (with what's
waiting in each; Alt+1…4, ⌃1…4 on a Mac) stay put; below them, scrolling: Find an action,
Home (the landing page), To do (drafts are one of its lines, in its count); the person's
**pinned** actions, in every workspace (pin from a Home tile; until they do, **Overview,
Customers, Item lookup** as far as they may open them, filled to three by what they do); the
workspace's first five screens (`rx_ui.workspaces.TOP`, not the pinned ones), then **More**
with the rest (open or not is remembered in the browser; a screen with something waiting, or
the one open, is never hidden there); **Apps** (Open POS, Print label, Rx Home). Collapsed
(tablets), the switcher is the workspace's icon. A click on the sidebar's right edge collapses or
expands it, as in the desk (the cursor points the way it goes).

The workspace **follows the screen opened** (from search, Home, a notification) unless it's
pinned, and is saved for the person (a user default), so it's the same on their other
devices. A new person starts where their roles point: managers Manage, the counter Sell,
purchasing Buy, stock staff Stock. **Home** shows the workspace's screens (pinned first),
the other workspaces and Everything a tab away.

Staff with more than one branch choose the one they're **working at** in the header menu:
rx_ui's defaults (warehouse, cost center, company) follow it; what they may see doesn't
change. `rx_ui.api.nav`.

**Find an action** (top of the sidebar, Ctrl K / ⌘K anywhere; the phone's + sheet too):
type to find any action, rx_ui's screens and the rest of Rx Home's tiles (those open in
the desk, `rx_ui.api.nav.rx_home`). Arrow keys move, Enter opens.

## Tabs and filters stay in view

A page's tabs, search box and filters stay pinned under the header while its list scrolls
(`components/StickyBar.vue`; `PageTabs` pins itself), on a computer and a phone, and inside a
list pane beside a document. When a tab has its own search, the search pins under the tabs. A
hairline appears under them once rows pass beneath.

Filter chips (`rx-chips` in `index.css`): a choice with nothing in it is faded (unless picked);
on a phone the row stays one line and scrolls sideways. Transfers list requests most overdue
first, saying how late ("8 days late"), with the needed-by date ahead of the request number.

On a computer, Transfers, Stock count and Customer requests are tables (from 768px of room:
each detail in its own column, under headings), up to 1200px wide; Customers, with nobody
open, shows who owes the most and who was served lately beside the search
(`rx_ui.api.customers.overview`).

On a phone: pull a page down from its top to reload it (`pullRefresh.js`; asks first with
unsaved changes); hold an icon-only button to see what it does (`longPress.js`); swipe
sideways across a page with tabs to change tab (`PageTabs`; the browser's own swipe-back is
off, `overscroll-behavior-x`); shortcut chips (`ScreenLinks`) stay on one line; Home's
workspace chips fade on the right while there are more. On a computer (`listKeys.js`): `/`
jumps to the page's search, ↓ / ↑ move through a list's rows, Enter opens one. Empty
screens offer a next step (Today's sales: Open POS; Stock health: the other lists with
something in them).

Every screen with a desk counterpart has **In the desk** in its header (`PageTop`'s `desk`: the same list, filtered as the screen is — a tab, a period, the warehouse's documents — or the document open on it; on a phone, in the corner when the page has no action of its own). Left out: Home, To do, Drafts, Me and the Overview (each row or card opens its own), Settings (each section links its desk option) and the simple forms (Open in desk on the document, In the desk under the list).

Lists that come a page at a time end with `ListFoot`: how many are shown and Show more, or
"All N shown" once complete. Customers and Suppliers find what's typed a page at a time
(`search(txt, start, limit)`). Stock health says when a list stops at its first 200. Back in
RxPharm Plus after a while in another tab or app (`comeBack.js`): the badges are counted
again after 30 seconds away, and a list screen is drawn afresh after two minutes (not with
unsaved changes, a dialog open, or on a document).

## Phones

Tabs: Home (the workspace's screens, workspace chips with what's waiting, Find an action
and Chat at the top), Scan (item lookup), **+** (a sheet: the person's pinned actions, then
the workspace's, a box to find any action, the way to Home), To do (with its count; drafts
are in it), Me (working branch, workspace, pinned actions to reorder / remove / add, theme,
apps, log out).
