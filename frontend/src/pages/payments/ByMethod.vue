<!-- Payments by method: one way to pay (Mobile Money, Card, a branch's cash) at a branch over
     some days, every payment taken or paid out, with a total for each day, to print and tick
     against the provider's statement or the till's summary. rx_setup.payments_by_method reads
     the ledger on the method's account and decides who sees what (a cashier: their own). -->
<template>
	<PageTop title="Payments by method" subtitle="Print one way to pay and reconcile it">
		<template #actions>
			<a :href="deskUrl" target="_blank" class="hidden sm:block"><Button variant="subtle" size="sm" icon-left="lucide-external-link">Open in the desk</Button></a>
			<Button variant="solid" size="sm" icon-left="lucide-printer" :disabled="!d || !d.rows.length" @click="print">Print</Button>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1200px] px-4 py-4 sm:px-5">
		<!-- filters: filled (frappe-ui's subtle) and the period as a segmented control, as on the other reports -->
		<div class="mb-4 grid grid-cols-2 gap-2 @2xl:grid-cols-5">
			<!-- the lists arrive with the first figures: drawn then, so a choice from the address shows -->
			<template v-if="methods">
				<Choice variant="subtle" v-model="f.method" :options="[{ value: '', label: 'Every way to pay' }, ...methods]" label="Way to pay" height="8" />
				<Choice variant="subtle" v-model="f.branch" :options="[{ value: '', label: allBranches ? 'Every branch' : 'All my branches' }, ...(branches || [])]" label="Branch" height="8" />
			</template>
			<template v-else><div class="h-8 rounded bg-surface-gray-2" /><div class="h-8 rounded bg-surface-gray-2" /></template>
			<DateField variant="subtle" v-model="f.from_date" height="8" placeholder="From" />
			<DateField variant="subtle" v-model="f.to_date" height="8" placeholder="To" />
			<Choice v-if="cashiers" variant="subtle" v-model="f.cashier" :options="[{ value: '', label: 'Every cashier' }, ...cashiers]" label="Cashier" height="8" class="col-span-2 @2xl:col-span-1" />
		</div>
		<div class="-mt-2 mb-4 flex w-fit flex-wrap rounded-4 bg-surface-gray-2 p-0.5 text-xs" role="tablist" aria-label="Period">
			<button v-for="p in PERIODS" :key="p.k" type="button" role="tab" :aria-selected="period === p.k" class="rounded-3 px-2.5 py-1.5" :class="period === p.k ? 'bg-surface-base text-ink-gray-9 shadow-sm' : 'text-ink-gray-6'" @click="pick(p.k)">{{ p.l }}</button>
		</div>
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<TableSkeleton v-if="!d && !error" :cols="4" />
		<template v-else-if="d">
			<p v-if="!d.manager" class="mb-3 text-sm text-ink-gray-6">Your own takings only.</p>
			<!-- totals: frappe-ui number cards, as on the other reports -->
			<div class="mb-4 grid grid-cols-2 gap-3 @3xl:grid-cols-4">
				<NumberCard v-for="s in tiles" :key="s.l" class="h-full" :class="s.tone" :title="s.l" :value="s.v" :format="s.f" />
			</div>

			<div :class="{ 'opacity-60': loading }">
				<div v-if="!d.rows.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">No payments {{ f.method ? `by ${f.method} ` : "" }}in these dates.</div>
				<div v-else class="overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
					<template v-for="day in groups" :key="day.date">
						<!-- the day, with its totals -->
						<div class="flex items-center gap-3 border-b border-outline-gray-1 bg-surface-gray-1 px-4 py-2 text-sm">
							<div class="flex-1 font-medium text-ink-gray-8">{{ longDate(day.date) }} <span class="font-normal text-ink-gray-5">· {{ day.count }} {{ day.count === 1 ? "payment" : "payments" }}</span></div>
							<div class="tabular-nums text-ink-gray-8">
								<span v-if="day.amount_out" class="me-3 text-ink-gray-5">in {{ money(day.amount_in, d.currency) }} · out {{ money(day.amount_out, d.currency) }}</span>
								<span class="font-semibold">{{ money(day.net, d.currency) }}</span>
							</div>
						</div>
						<ul class="divide-y divide-outline-gray-1 border-b border-outline-gray-1 last:border-b-0">
							<li v-for="r in day.rows" :key="r.voucher + r.method" class="flex items-start gap-3 px-4 py-2.5">
								<div class="w-11 shrink-0 pt-0.5 text-xs tabular-nums text-ink-gray-5">{{ r.time }}</div>
								<div class="min-w-0 flex-1">
									<div class="truncate text-sm text-ink-gray-9">
										{{ r.party_name || r.kind }}<span v-if="r.phone" class="text-ink-gray-5"> · {{ r.phone }}</span>
									</div>
									<div class="truncate text-xs text-ink-gray-5">
										<component :is="link(r) ? RouterLink : 'span'" :to="link(r)" :class="link(r) && 'underline decoration-outline-gray-3 hover:text-ink-gray-8'">{{ r.voucher }}</component>
										· {{ r.kind }}<span v-if="!f.method"> · {{ r.method }}</span><span v-if="!f.branch && d.branch === null"> · {{ r.branch }}</span>
										<span v-if="r.cashier_name"> · {{ r.cashier_name }}</span><span v-if="r.till"> · {{ r.till }}</span>
										<span v-if="r.reference"> · ref {{ r.reference }}</span>
									</div>
								</div>
								<div class="shrink-0 text-end text-sm tabular-nums" :class="r.amount < 0 ? 'text-ink-red-7' : 'text-ink-gray-9'">{{ r.amount < 0 ? "−" : "" }}{{ money(Math.abs(r.amount), d.currency) }}</div>
							</li>
						</ul>
					</template>
				</div>
			</div>
		</template>
	</div>

	<!-- the printout: A4, everything on paper, nothing of the app -->
	<Teleport to="body">
		<div v-if="d && d.rows.length" class="rx-print-sheet">
			<h1>Payments by method</h1>
			<p class="rx-print-meta">
				{{ f.method || "Every way to pay" }} · {{ branchLabel }} · {{ longDate(d.from_date) }}<template v-if="d.to_date !== d.from_date"> to {{ longDate(d.to_date) }}</template>
				<template v-if="d.cashier"> · {{ cashierLabel }}</template>
			</p>
			<table>
				<thead>
					<tr>
						<th>Date</th><th>Time</th><th>Document</th><th>Kind</th><th v-if="!f.method">Way to pay</th><th v-if="!f.branch">Branch</th>
						<th>Customer / party</th><th>Phone</th><th>Cashier</th><th>Reference</th><th class="num">In</th><th class="num">Out</th><th class="tick">✓</th>
					</tr>
				</thead>
				<tbody>
					<template v-for="day in groups" :key="day.date">
						<tr v-for="r in day.rows" :key="r.voucher + r.method">
							<td>{{ date(r.posting_date) }}</td><td>{{ r.time }}</td><td>{{ r.voucher }}</td><td>{{ r.kind }}</td><td v-if="!f.method">{{ r.method }}</td><td v-if="!f.branch">{{ r.branch }}</td>
							<td>{{ r.party_name }}</td><td>{{ r.phone }}</td><td>{{ r.cashier_name }}</td><td>{{ r.reference }}</td>
							<td class="num">{{ r.amount_in ? money(r.amount_in, d.currency) : "" }}</td><td class="num">{{ r.amount_out ? money(r.amount_out, d.currency) : "" }}</td><td class="tick" />
						</tr>
						<tr class="rx-print-day">
							<td :colspan="cols - 3">{{ longDate(day.date) }}: {{ day.count }} {{ day.count === 1 ? "payment" : "payments" }}</td>
							<td class="num">{{ money(day.amount_in, d.currency) }}</td><td class="num">{{ money(day.amount_out, d.currency) }}</td><td />
						</tr>
					</template>
				</tbody>
				<tfoot>
					<tr>
						<td :colspan="cols - 3">Total: {{ d.totals.count }} {{ d.totals.count === 1 ? "payment" : "payments" }}, net {{ money(d.totals.net, d.currency) }}</td>
						<td class="num">{{ money(d.totals.amount_in, d.currency) }}</td><td class="num">{{ money(d.totals.amount_out, d.currency) }}</td><td />
					</tr>
				</tfoot>
			</table>
			<div class="rx-print-sign">
				<div>Statement / summary total: ____________________</div>
				<div>Difference: ____________________</div>
				<div>Checked by: ____________________ Date: ____________</div>
			</div>
			<p class="rx-print-foot">Printed {{ printedAt }} by {{ me }}</p>
		</div>
	</Teleport>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from "vue";
import { RouterLink, useRoute, useRouter } from "vue-router";
import { Button } from "frappe-ui";
import { NumberCard } from "frappe-ui/charts";
import Choice from "@/components/Choice.vue";
import DateField from "@/components/DateField.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import TableSkeleton from "@/components/skeletons/TableSkeleton.vue";
import { api, errorText } from "@/api";
import { bootNow } from "@/boot";
import { date, money } from "@/format";

const PERIODS = [
	{ k: "today", l: "Today" },
	{ k: "yesterday", l: "Yesterday" },
	{ k: "week", l: "This week" },
	{ k: "last_week", l: "Last week" },
	{ k: "month", l: "This month" },
];
const DOCS = { "Sales Invoice": "sales-invoice", "Payment Entry": "payment-entry" };

const route = useRoute();
const router = useRouter();
const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const today = new Date();
const q = route.query;
const f = reactive({
	method: q.method || "",
	branch: q.branch || bootNow()?.branch || "",
	from_date: q.from_date || iso(today),
	to_date: q.to_date || iso(today),
	cashier: q.cashier || "",
});
const d = ref(null);
const branches = ref(null);
const methods = ref(null);
const cashiers = ref(null);
const allBranches = ref(false);
const error = ref("");
const loading = ref(false);

// the period chips: the dates they set (the week starts as the desk's does)
function range(k) {
	const t = new Date();
	const start = (bootNow()?.week_start || "sunday") === "monday" ? 1 : 0;
	const weekStart = (x) => {
		const s = new Date(x);
		s.setDate(s.getDate() - ((s.getDay() - start + 7) % 7));
		return s;
	};
	if (k === "today") return [t, t];
	if (k === "yesterday") {
		const y = new Date(t);
		y.setDate(y.getDate() - 1);
		return [y, y];
	}
	if (k === "week") return [weekStart(t), t];
	if (k === "last_week") {
		const s = weekStart(t);
		s.setDate(s.getDate() - 7);
		const e = new Date(s);
		e.setDate(e.getDate() + 6);
		return [s, e];
	}
	return [new Date(t.getFullYear(), t.getMonth(), 1), t];
}
const period = computed(() => PERIODS.find((p) => range(p.k).map(iso).join() === `${f.from_date},${f.to_date}`)?.k || null);
function pick(k) {
	const [s, e] = range(k);
	f.from_date = iso(s);
	f.to_date = iso(e);
}

let seq = 0;
async function load() {
	const mine = ++seq;
	loading.value = true;
	error.value = "";
	try {
		const res = await api("rx_ui.api.payment_report.get", { filters: JSON.stringify({ ...f }), first: methods.value ? 0 : 1 });
		if (mine !== seq) return; // a newer filter change won
		if (res.methods) {
			methods.value = res.methods;
			branches.value = res.branches;
			allBranches.value = res.all_branches;
			cashiers.value = res.cashiers || null;
			if (f.branch && !res.branches.some((b) => b.value === f.branch)) f.branch = "";
		}
		d.value = res;
	} catch (e) {
		if (mine === seq) error.value = errorText(e);
	} finally {
		if (mine === seq) loading.value = false;
	}
}
onMounted(load);
let timer;
watch(
	() => ({ ...f }),
	() => {
		router.replace({ query: Object.fromEntries(Object.entries(f).filter(([, v]) => v)) });
		clearTimeout(timer);
		timer = setTimeout(load, 250);
	},
);

const groups = computed(() => {
	if (!d.value) return [];
	const by = {};
	for (const r of d.value.rows) (by[r.posting_date] ||= []).push(r);
	return d.value.days.map((x) => ({ ...x, rows: by[x.date] || [] }));
});
const tiles = computed(() => {
	const t = d.value?.totals;
	if (!t) return [];
	const c = d.value.currency;
	const m = (v) => money(v, c);
	const RED = "[&_.tabular-nums]:!text-ink-red-7"; // money paid out
	return [
		{ l: "In", v: t.amount_in, f: m },
		{ l: "Out", v: t.amount_out, f: m, tone: t.amount_out ? RED : "" },
		{ l: "Net", v: t.net, f: m },
		{ l: "Payments", v: t.count, f: (v) => String(v ?? 0) },
	];
});
const link = (r) => (DOCS[r.voucher_type] ? `/doc/${DOCS[r.voucher_type]}/${encodeURIComponent(r.voucher)}` : null);
const longDate = (s) => {
	try {
		return new Date(`${s}T00:00:00`).toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short", year: "numeric" });
	} catch {
		return s;
	}
};
const branchLabel = computed(() => (f.branch ? branches.value?.find((b) => b.value === f.branch)?.label || f.branch : allBranches.value ? "Every branch" : "All my branches"));
const cashierLabel = computed(() => cashiers.value?.find((c) => c.value === d.value?.cashier)?.label || bootNow()?.full_name || d.value?.cashier);
const cols = computed(() => 11 + (f.method ? 0 : 1) + (f.branch ? 0 : 1));
const me = bootNow()?.full_name || "";
const printedAt = ref("");
function print() {
	printedAt.value = new Date().toLocaleString();
	setTimeout(() => window.print(), 50);
}
const deskUrl = computed(() => {
	const p = new URLSearchParams(Object.entries(f).filter(([, v]) => v));
	return `/app/query-report/Payments by Method?${p}`;
});
</script>

<style>
.rx-print-sheet {
	display: none;
}
@media print {
	@page {
		size: A4 landscape;
		margin: 12mm;
	}
	#app {
		display: none !important;
	}
	.rx-print-sheet {
		display: block;
		color: #000;
		background: #fff;
		font: 9pt/1.35 system-ui, sans-serif;
	}
	.rx-print-sheet h1 {
		font-size: 14pt;
		font-weight: 600;
		margin: 0 0 2pt;
	}
	.rx-print-meta {
		margin: 0 0 8pt;
		color: #333;
	}
	.rx-print-sheet table {
		width: 100%;
		border-collapse: collapse;
	}
	.rx-print-sheet th,
	.rx-print-sheet td {
		border-bottom: 0.5pt solid #bbb;
		padding: 2.5pt 4pt;
		text-align: left;
		vertical-align: top;
	}
	.rx-print-sheet th {
		border-bottom: 1pt solid #000;
		font-weight: 600;
	}
	.rx-print-sheet thead {
		display: table-header-group;
	}
	.rx-print-sheet tr {
		break-inside: avoid;
	}
	.rx-print-sheet .num {
		text-align: right;
		white-space: nowrap;
		font-variant-numeric: tabular-nums;
	}
	.rx-print-sheet .tick {
		width: 14pt;
		text-align: center;
	}
	.rx-print-day td {
		font-weight: 600;
		background: #f2f2f2;
		-webkit-print-color-adjust: exact;
		print-color-adjust: exact;
	}
	.rx-print-sheet tfoot td {
		font-weight: 700;
		border-top: 1pt solid #000;
		border-bottom: none;
	}
	.rx-print-sign {
		margin-top: 16pt;
		display: grid;
		gap: 10pt;
	}
	.rx-print-foot {
		margin-top: 12pt;
		color: #666;
		font-size: 8pt;
	}
}
</style>
