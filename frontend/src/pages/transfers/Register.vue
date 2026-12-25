<!-- Transfer register: every transfer between branches, from the request to what arrived
     (rx_setup.transfer_register, also the desk's Transfer Register report). Each transfer
     opens into its item lines; or grouped by route, item or receiving branch. Values show
     to managers only (rx_setup decides). -->
<template>
	<PageTop title="Transfer register" subtitle="From the request to what arrived" :crumbs="[{ label: 'Transfers', to: '/transfers' }]">
		<template #actions>
			<a :href="deskUrl" target="_blank"><Button variant="subtle" size="sm" icon-left="lucide-external-link">Open in the desk</Button></a>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1200px] px-4 py-4 sm:px-5">
		<!-- filters: filled (frappe-ui's subtle), as on the other reports -->
		<div class="mb-4 grid grid-cols-2 gap-2 @2xl:grid-cols-4">
			<DateField variant="subtle" v-model="f.from_date" height="8" placeholder="From" />
			<DateField variant="subtle" v-model="f.to_date" height="8" placeholder="To" />
			<Choice variant="subtle" v-model="f.date_based_on" :options="[{ value: 'sent', label: 'Dates are when sent' }, { value: 'asked', label: 'Dates are when asked' }]" label="Dates are when" height="8" />
			<Choice variant="subtle" v-model="f.status" :options="STATUS_OPTIONS" label="Status" height="8" />
			<Choice variant="subtle" v-model="f.from_branch" :options="[{ value: '', label: 'From any branch' }, ...(branches || [])]" label="From branch" height="8" />
			<Choice variant="subtle" v-model="f.to_branch" :options="[{ value: '', label: 'To any branch' }, ...(branches || [])]" label="To branch" height="8" />
			<div class="col-span-2 flex flex-wrap items-center gap-x-5 gap-y-2 px-1">
				<Checkbox v-model="f.problems_only" size="sm" label="Problems only" />
				<Checkbox v-model="f.include_unsent" size="sm" label="Requests never sent" />
				<Checkbox v-model="f.include_recalled" size="sm" label="Recalled" />
			</div>
		</div>
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<TableSkeleton v-if="!d && !error" :cols="6" />
		<template v-else-if="d">
			<!-- totals: frappe-ui number cards, as on the other reports -->
			<div class="mb-4 grid grid-cols-2 gap-3 @3xl:grid-cols-4" :class="d.summary.length > 4 ? '@5xl:grid-cols-5' : ''">
				<NumberCard v-for="s in d.summary" :key="s.key" class="h-full" :class="TONE[s.indicator]" :title="s.label" :value="s.value ?? null" :format="cardFormat(s)" />
			</div>

			<!-- transfers sent over the dates, by how they ended up (frappe-ui/charts) -->
			<div v-if="d.transfers.length" class="rx-chart mb-4 h-72 rounded-6 border border-outline-gray-1 bg-surface-base p-3 sm:p-4">
				<BarChart
					title="Transfers sent"
					:subtitle="trend.by === 'week' ? 'Each week, by how they ended up' : 'Each day, by how they ended up'"
					:data="trend.rows"
					x="period"
					y="count"
					split-by="status"
					stacked
					:x-axis="{ type: 'category' }"
					:y-axis="{ integer: true }"
					:series-config="SERIES"
				/>
			</div>

			<!-- value sent by route, largest first (managers only: rx_setup sends routes to those who see values) -->
			<div v-if="d.routes?.length" class="rx-chart mb-4 rounded-6 border border-outline-gray-1 bg-surface-base p-3 sm:p-4" :style="{ height: `${Math.max(176, routeRows.length * 34 + 96)}px` }">
				<BarChart
					title="Value sent by route"
					:subtitle="d.routes.length > ROUTES ? `The ${ROUTES} largest of ${d.routes.length} routes, at valuation` : 'At valuation, largest first'"
					:data="routeRows"
					x="route"
					y="value"
					horizontal
					:y-axis="{ format: compact }"
					:series-config="{ value: { name: 'Value sent', showDataLabels: true } }"
				/>
			</div>

			<PageTabs v-model="f.group_by" :tabs="GROUPS" label="Show" />
			<div :class="{ 'opacity-60': loading }">
				<!-- each transfer, opening into its lines -->
				<template v-if="f.group_by === 'transfer'">
					<div v-if="!d.transfers.length && !d.requests.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">No transfers in these dates.</div>
					<ul v-else-if="d.transfers.length" class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
						<li v-for="t in d.transfers" :key="t.stock_entry">
							<button class="flex w-full items-center gap-3 px-4 py-3 text-left hover:bg-surface-gray-1" :aria-expanded="open.has(t.stock_entry)" @click="toggle(t.stock_entry)">
								<span :class="open.has(t.stock_entry) ? 'lucide-chevron-down' : 'lucide-chevron-right'" class="size-4 shrink-0 text-ink-gray-5" />
								<div class="min-w-0 flex-1">
									<div class="truncate text-sm font-medium text-ink-gray-9">{{ t.from_branch || t.from_warehouse }} → {{ t.to_branch }}</div>
									<div class="truncate text-xs text-ink-gray-5">
										{{ t.stock_entry }} · sent {{ date(t.posting_date) }}{{ t.sent_by ? ` by ${t.sent_by}` : "" }} · {{ t.line_count }} {{ t.line_count === 1 ? "line" : "lines" }}
										<span v-if="t.request"> · {{ t.request }}</span><span v-if="t.courier"> · {{ t.courier }}</span>
									</div>
									<div v-if="t.recall_reason" class="truncate text-xs text-ink-gray-6">{{ t.recall_reason }}</div>
								</div>
								<div class="hidden text-right text-xs tabular-nums @xl:block">
									<div v-if="t.days_in_transit !== null" :class="t.late ? 'font-semibold text-ink-red-7' : 'text-ink-gray-6'">{{ t.days_in_transit }} d in transit</div>
									<div v-if="d.sees_value" class="text-ink-gray-6">{{ money(t.value) }}<span v-if="t.value_lost" class="text-ink-red-7"> · {{ money(t.value_lost) }} lost</span></div>
								</div>
								<Badge :theme="THEME[t.status] || 'gray'" :label="t.status" />
							</button>
							<div v-if="open.has(t.stock_entry)" class="border-t border-outline-gray-1 bg-surface-gray-1 px-4 py-3">
								<div class="mb-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-ink-gray-6">
									<span v-if="t.request">Asked {{ date(t.asked_on) }} by {{ t.asked_by }}<span v-if="t.needed_by">, needed by {{ date(t.needed_by) }}</span></span>
									<span v-if="t.approval">{{ t.approval }}{{ t.decided_by ? ` by ${t.decided_by}` : "" }}<span v-if="t.hours_to_decide !== null"> in {{ t.hours_to_decide }} h</span></span>
									<span v-if="t.days_to_send !== null">Sent {{ t.days_to_send }} d after asking<span v-if="t.sent_late" class="text-ink-red-7"> (after it was needed)</span></span>
									<RouterLink :to="`/transfers/arrive/${encodeURIComponent(t.stock_entry)}`" class="font-medium text-ink-gray-7 underline">Open the transfer</RouterLink>
								</div>
								<div class="overflow-x-auto">
									<table class="w-full min-w-[760px] text-sm">
										<thead>
											<tr class="text-left text-xs text-ink-gray-5">
												<th class="py-1.5 pr-3 font-medium">Item</th>
												<th class="py-1.5 pr-3 font-medium">Batch</th>
												<th class="py-1.5 pr-3 text-right font-medium">Asked</th>
												<th class="py-1.5 pr-3 text-right font-medium">Sent</th>
												<th class="py-1.5 pr-3 text-right font-medium">Received</th>
												<th class="py-1.5 pr-3 text-right font-medium">Damaged</th>
												<th class="py-1.5 pr-3 text-right font-medium">Lost</th>
												<th class="py-1.5 pr-3 text-right font-medium">Refused</th>
												<th class="py-1.5 pr-3 text-right font-medium">On its way</th>
												<th class="py-1.5 font-medium">Status</th>
											</tr>
										</thead>
										<tbody class="divide-y divide-outline-gray-1">
											<tr v-for="l in t.lines" :key="l.ste_detail" class="align-top">
												<td class="py-2 pr-3">
													<div class="text-ink-gray-9">{{ l.item_name }}</div>
													<div class="text-xs text-ink-gray-5">{{ l.item_code }}<span v-if="l.area"> · {{ l.area }}</span></div>
												</td>
												<td class="py-2 pr-3 text-xs text-ink-gray-7">{{ l.batch_no || "—" }}<div v-if="l.expiry_date" class="text-ink-gray-5">exp {{ date(l.expiry_date) }}</div></td>
												<td class="py-2 pr-3 text-right tabular-nums text-ink-gray-6">{{ l.asked === null ? "—" : qty(l.asked) }}</td>
												<td class="py-2 pr-3 text-right tabular-nums">{{ qty(l.sent) }} <span class="text-xs text-ink-gray-5">{{ l.uom }}</span></td>
												<td class="py-2 pr-3 text-right tabular-nums">{{ n(l.received) }}</td>
												<td class="py-2 pr-3 text-right tabular-nums" :class="l.damaged > 0 && 'text-ink-red-7'">{{ n(l.damaged) }}</td>
												<td class="py-2 pr-3 text-right tabular-nums" :class="l.lost > 0 && 'text-ink-red-7'">{{ n(l.lost) }}</td>
												<td class="py-2 pr-3 text-right tabular-nums" :class="l.refused > 0 && 'text-ink-red-7'">{{ n(l.refused) }}</td>
												<td class="py-2 pr-3 text-right tabular-nums" :class="l.in_transit > 0 && 'text-ink-amber-7'">{{ n(l.in_transit) }}</td>
												<td class="py-2"><Badge :theme="THEME[l.status] || 'gray'" :label="l.status" size="sm" /></td>
											</tr>
										</tbody>
									</table>
								</div>
							</div>
						</li>
					</ul>
					<template v-if="d.requests.length">
						<h3 class="mb-2 mt-5 text-sm font-semibold text-ink-gray-8">Requests never sent</h3>
						<ul class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
							<li v-for="r in d.requests" :key="r.request">
								<RouterLink :to="`/f/material_request/${encodeURIComponent(r.request)}`" class="flex items-center gap-3 px-4 py-3 hover:bg-surface-gray-1">
									<div class="min-w-0 flex-1">
										<div class="truncate text-sm font-medium text-ink-gray-9">{{ r.from_branch || r.from_warehouse }} → {{ r.to_branch }}</div>
										<div class="truncate text-xs text-ink-gray-5">{{ r.request }} · asked {{ date(r.asked_on) }} by {{ r.asked_by }}<span v-if="r.needed_by"> · needed by {{ date(r.needed_by) }}</span></div>
										<div v-if="r.reason" class="truncate text-xs text-ink-red-7">{{ r.decided_by ? `${r.decided_by}: ` : "" }}{{ r.reason }}</div>
									</div>
									<Badge v-if="r.late" theme="red" label="Late" />
									<Badge :theme="THEME[r.status] || 'gray'" :label="r.status" />
								</RouterLink>
							</li>
						</ul>
					</template>
				</template>

				<!-- grouped -->
				<template v-else>
					<div v-if="!d.groups?.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">No transfers in these dates.</div>
					<div v-else class="overflow-x-auto rounded-6 border border-outline-gray-1 bg-surface-base">
						<table class="w-full min-w-[820px] text-sm">
							<thead>
								<tr class="border-b border-outline-gray-1 text-left text-xs text-ink-gray-5">
									<th class="px-4 py-2 font-medium">{{ GROUPS.find((g) => g.k === f.group_by)?.l }}</th>
									<th class="px-2 py-2 text-right font-medium">Transfers</th>
									<th class="px-2 py-2 text-right font-medium">Fill rate</th>
									<th class="px-2 py-2 text-right font-medium">In full</th>
									<th class="px-2 py-2 text-right font-medium">Days to send</th>
									<th class="px-2 py-2 text-right font-medium">Days in transit</th>
									<th class="px-2 py-2 text-right font-medium">On their way</th>
									<th class="px-2 py-2 text-right font-medium">Problems</th>
									<th v-if="d.sees_value" class="px-2 py-2 text-right font-medium">Value sent</th>
									<th v-if="d.sees_value" class="px-4 py-2 text-right font-medium">Value lost</th>
								</tr>
							</thead>
							<tbody class="divide-y divide-outline-gray-1">
								<tr v-for="g in d.groups" :key="g.group">
									<td class="px-4 py-2.5">
										<div class="text-ink-gray-9">{{ g.item_name || g.group }}</div>
										<div v-if="g.item_name" class="text-xs text-ink-gray-5">{{ g.group }} · {{ qty(g.sent) }} {{ g.uom }} sent</div>
									</td>
									<td class="px-2 py-2.5 text-right tabular-nums">{{ g.transfers }}</td>
									<td class="px-2 py-2.5 text-right tabular-nums">{{ pct(g.fill_rate) }}</td>
									<td class="px-2 py-2.5 text-right tabular-nums">{{ pct(g.in_full) }}</td>
									<td class="px-2 py-2.5 text-right tabular-nums">{{ g.days_to_send ?? "—" }}</td>
									<td class="px-2 py-2.5 text-right tabular-nums">{{ g.days_in_transit ?? "—" }}</td>
									<td class="px-2 py-2.5 text-right tabular-nums" :class="g.late && 'text-ink-red-7'">{{ g.in_transit }}<span v-if="g.late" class="text-xs"> ({{ g.late }} late)</span></td>
									<td class="px-2 py-2.5 text-right tabular-nums" :class="g.problems && 'text-ink-red-7'">{{ g.problems }}</td>
									<td v-if="d.sees_value" class="px-2 py-2.5 text-right tabular-nums">{{ money(g.value) }}</td>
									<td v-if="d.sees_value" class="px-4 py-2.5 text-right tabular-nums" :class="g.value_lost && 'text-ink-red-7'">{{ money(g.value_lost) }}</td>
								</tr>
							</tbody>
						</table>
					</div>
				</template>
			</div>
		</template>
	</div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Badge, Button, Checkbox } from "frappe-ui";
import { BarChart, NumberCard } from "frappe-ui/charts";
import Choice from "@/components/Choice.vue";
import DateField from "@/components/DateField.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTabs from "@/components/PageTabs.vue";
import PageTop from "@/components/PageTop.vue";
import TableSkeleton from "@/components/skeletons/TableSkeleton.vue";
import { api, errorText } from "@/api";
import { date, money, qty } from "@/format";

const GROUPS = [
	{ k: "transfer", l: "Each transfer" },
	{ k: "route", l: "By route" },
	{ k: "item", l: "By item" },
	{ k: "branch", l: "By receiving branch" },
];
const STATUSES = ["In transit", "Part received", "Received", "Problems", "Refused", "Recalled", "Declined", "Stopped", "Waiting for approval", "Not sent yet"];
const STATUS_OPTIONS = [{ value: "", label: "Any status" }, ...STATUSES.map((s) => ({ value: s, label: s }))];
const THEME = {
	"In transit": "blue", "Part received": "orange", Received: "green", Problems: "red", Refused: "red",
	Recalled: "gray", Declined: "red", Stopped: "gray", "Waiting for approval": "orange", "Not sent yet": "orange",
};
// each status keeps its badge's colour in the chart, in light and dark (the chart reads the variables)
const SERIES = {
	Received: { color: "var(--chart-categorical-3)" },
	"In transit": { color: "var(--chart-categorical-1)" },
	"Part received": { color: "var(--chart-categorical-7)" },
	Problems: { color: "var(--chart-categorical-9)" },
	Refused: { color: "var(--chart-categorical-10)" },
	Recalled: { color: "var(--chart-categorical-2)" },
};
const ORDER = Object.keys(SERIES);
// a figure's tone: the number card's value in red, amber or green
const TONE = { Red: "[&_.tabular-nums]:!text-ink-red-7", Orange: "[&_.tabular-nums]:!text-ink-amber-7", Green: "[&_.tabular-nums]:!text-ink-green-7" };

const route = useRoute();
const router = useRouter();
const today = new Date();
const iso = (x) => `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, "0")}-${String(x.getDate()).padStart(2, "0")}`;
const monthAgo = new Date(today);
monthAgo.setDate(monthAgo.getDate() - 30);

// filters live in the address, so a view can be bookmarked or shared
const q = route.query;
const f = reactive({
	from_date: q.from_date || iso(monthAgo),
	to_date: q.to_date || iso(today),
	date_based_on: q.date_based_on === "asked" ? "asked" : "sent",
	from_branch: q.from_branch || "",
	to_branch: q.to_branch || "",
	status: q.status || "",
	problems_only: q.problems_only === "1",
	include_unsent: q.include_unsent === "1",
	include_recalled: q.include_recalled === "1",
	group_by: GROUPS.some((g) => g.k === q.group_by) ? q.group_by : "transfer",
});
const d = ref(null);
const branches = ref(null);
const error = ref("");
const loading = ref(false);
const open = ref(new Set());

const args = () => ({ ...f, problems_only: f.problems_only ? 1 : 0, include_unsent: f.include_unsent ? 1 : 0, include_recalled: f.include_recalled ? 1 : 0 });
let seq = 0;
async function load() {
	const mine = ++seq;
	loading.value = true;
	error.value = "";
	try {
		const res = await api("rx_ui.api.transfer_report.get", { filters: JSON.stringify(args()), first: branches.value ? 0 : 1 });
		if (mine !== seq) return; // a newer filter change won
		if (res.branches) branches.value = res.branches;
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
		const query = Object.fromEntries(Object.entries(args()).filter(([, v]) => v !== "" && v !== 0 && v !== null));
		router.replace({ query });
		clearTimeout(timer);
		timer = setTimeout(load, 250);
	},
	{ deep: true },
);

// value by route: the largest few, in rx_setup's order (largest first)
const ROUTES = 10;
const routeRows = computed(() => (d.value?.routes || []).slice(0, ROUTES).map((r) => ({ route: r.label, value: r.value })));
const compact = computed(() => {
	let f;
	try {
		f = new Intl.NumberFormat(undefined, { style: "currency", currency: d.value?.currency || "GHS", notation: "compact", maximumFractionDigits: 1 });
	} catch {
		f = new Intl.NumberFormat(undefined, { notation: "compact", maximumFractionDigits: 1 });
	}
	return (v) => f.format(v);
});

// the chart's rows: transfers per day (per week past two months), per status, empty periods kept
const trend = computed(() => {
	const from = new Date(`${f.from_date}T00:00:00`);
	const to = new Date(`${f.to_date}T00:00:00`);
	const days = Math.round((to - from) / 86400000) + 1;
	const by = days > 62 ? "week" : "day";
	const start = (x) => {
		const t = new Date(x);
		if (by === "week") t.setDate(t.getDate() - ((t.getDay() + 6) % 7)); // Monday
		return iso(t);
	};
	const label = (k) => new Date(`${k}T00:00:00`).toLocaleDateString(undefined, { day: "numeric", month: "short" });
	const keys = [];
	for (let t = new Date(start(from) + "T00:00:00"); t <= to; t.setDate(t.getDate() + (by === "week" ? 7 : 1))) keys.push(iso(t));
	const count = {};
	const seen = new Set();
	for (const t of d.value?.transfers || []) {
		const k = start(new Date(`${t.posting_date}T00:00:00`));
		count[`${k}|${t.status}`] = (count[`${k}|${t.status}`] || 0) + 1;
		seen.add(t.status);
	}
	const statuses = ORDER.filter((x) => seen.has(x));
	const rows = keys.flatMap((k) => statuses.map((st) => ({ period: label(k), status: st, count: count[`${k}|${st}`] || 0 })));
	return { by, rows };
});

function toggle(k) {
	const s = new Set(open.value);
	s.has(k) ? s.delete(k) : s.add(k);
	open.value = s;
}

const n = (v) => (v ? qty(v) : "—");
const pct = (v) => (v === null || v === undefined ? "—" : `${v}%`);
// a number card's format: money, a percentage or a count (a text figure shows as it is)
function cardFormat(s) {
	if (s.datatype === "Currency") return (v) => money(v);
	if (s.datatype === "Percent") return (v) => `${v}%`;
	return (v) => (typeof v === "number" ? qty(v) : v);
}
const deskUrl = computed(() => {
	const p = new URLSearchParams(Object.entries(args()).filter(([, v]) => v !== "" && v !== 0 && v !== null).map(([k, v]) => [k, String(v)]));
	return `/app/query-report/Transfer Register?${p}`;
});
</script>
