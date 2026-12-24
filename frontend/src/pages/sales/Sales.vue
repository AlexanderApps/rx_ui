<!-- /sales: a day's takings (rx_ui.api.sales), today by default, a day at a time, against the
     same weekday a week before. Sellers see their own sales, branch leads their branch (or
     all their branches), owners every branch or one. Net sales, by hour, how it was paid,
     the tills (open shifts), top items, staff, returns and the latest sales. -->
<template>
	<PageTop :desk="listUrl" title="Today's sales" :subtitle="subtitle" back="/" />
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<div class="mb-4 flex flex-wrap items-center gap-2">
			<div class="flex items-center rounded-4 border border-outline-gray-2 bg-surface-base">
				<Button variant="ghost" size="sm" icon="lucide-chevron-left" label="The day before" @click="shift(-1)" />
				<DateField v-model="date" :max="data?.today" variant="ghost" height="8" class="w-[8.5rem]" />
				<Button variant="ghost" size="sm" icon="lucide-chevron-right" label="The day after" :disabled="!data || date >= data.today" @click="shift(1)" />
			</div>
			<Button v-if="data && date !== data.today" variant="subtle" size="sm" @click="date = data.today">Today</Button>
			<div v-if="data?.branches?.length > 1" class="w-48">
				<Choice
					v-model="branch"
					:options="[...(data.all_allowed ? [{ value: '', label: data.scope === 'all' ? 'All branches' : 'All my branches' }] : []), ...data.branches]"
					label="Branch"
					height="8"
				/>
			</div>
		</div>

		<ErrorNote v-if="error" :text="error" />
		<FigureSkeleton v-else-if="!data" grid="grid-cols-3 @3xl:grid-cols-4" first="col-span-3 @3xl:col-span-1" :charts="1" chart-height="h-52" />
		<div v-else class="relative">
			<RxLoader cover :show="loading" compact />

			<!-- the numbers -->
			<div class="grid grid-cols-3 gap-2 sm:gap-3 @3xl:grid-cols-4">
				<div class="col-span-3 rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3 @3xl:col-span-1">
					<div class="text-xs font-medium text-ink-gray-6">Net sales</div>
					<div class="mt-1 text-2xl font-semibold tabular-nums text-ink-gray-9">{{ m(data.total) }}</div>
					<div class="mt-0.5 text-xs" :class="data.delta == null ? 'text-ink-gray-5' : data.delta >= 0 ? 'text-ink-green-7' : 'text-ink-red-7'">
						<template v-if="data.delta != null">{{ data.delta >= 0 ? "▲" : "▼" }} {{ Math.abs(data.delta) }}% on {{ lastWeek }}</template>
						<template v-else>{{ data.last_week ? `${m(data.last_week)} ${lastWeek}` : `nothing ${lastWeek}` }}</template>
					</div>
				</div>
				<Stat label="Sales" :value="data.sales" :sub="data.sales ? `average ${m(data.average)}` : ' '" />
				<Stat label="Returns" :value="data.returns.count" :sub="data.returns.count ? m(data.returns.amount) : ' '" :alert="data.returns.count > 0" />
				<Stat label="Before returns" :value="m(data.gross)" :sub="`${data.last_week_sales} sales ${lastWeek}`" />
			</div>

			<div v-if="!data.sales && !data.returns.count" class="mt-4 rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-10 text-center text-sm text-ink-gray-5">
				No sales {{ date === data.today ? "yet today" : "that day" }}.
				<div v-if="date === data.today && pos" class="mt-3">
					<a :href="pos.url" target="_blank" rel="noopener"><Button variant="subtle" size="sm" icon-left="lucide-shopping-cart">Open POS</Button></a>
				</div>
			</div>

			<div v-else class="mt-4 grid items-start gap-4 @3xl:grid-cols-2">
				<!-- by hour -->
				<section v-if="bars.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3 @3xl:col-span-2">
					<div class="mb-3 flex items-center gap-3 text-xs text-ink-gray-6">
						<span class="font-medium uppercase tracking-wide text-ink-gray-5">By hour</span>
						<span class="ms-auto inline-flex items-center gap-1.5"><span class="size-2.5 rounded-sm bg-surface-gray-7" />{{ date === data.today ? "Today" : dayName(data.date) }}</span>
						<span class="inline-flex items-center gap-1.5"><span class="size-2.5 rounded-sm bg-surface-gray-3" />{{ cap(lastWeek) }}</span>
					</div>
					<div class="flex h-36 items-end gap-1" role="img" :aria-label="`Sales by hour: ${bars.map((b) => `${b.label} ${m(b.now)}`).join(', ')}`">
						<div v-for="b in bars" :key="b.label" class="group relative flex h-full min-w-0 flex-1 flex-col justify-end">
							<div class="flex h-full items-end gap-px">
								<div class="flex-1 rounded-t-sm bg-surface-gray-7" :style="{ height: pct(b.now) }" />
								<div class="flex-1 rounded-t-sm bg-surface-gray-3" :style="{ height: pct(b.then) }" />
							</div>
							<div class="pointer-events-none absolute bottom-full left-1/2 z-10 mb-1 hidden -translate-x-1/2 whitespace-nowrap rounded-4 bg-surface-gray-9 px-2 py-1 text-xs text-ink-gray-1 group-hover:block">
								{{ b.label }} · {{ m(b.now) }} <span class="opacity-70">({{ m(b.then) }})</span>
							</div>
						</div>
					</div>
					<div class="mt-1 flex gap-1 text-[10px] tabular-nums text-ink-gray-5">
						<div v-for="(b, i) in bars" :key="b.label" class="min-w-0 flex-1 truncate text-center">{{ i % labelEvery === 0 ? b.label.slice(0, 2) : "" }}</div>
					</div>
				</section>

				<!-- paid by -->
				<Card title="How it was paid">
					<List v-if="data.payments.length" :rows="data.payments.map((p) => ({ label: p.label, value: m(p.value), bar: p.value / top(data.payments) }))" />
					<p v-else class="px-4 py-3 text-sm text-ink-gray-5">No payments taken: {{ data.sales ? "sales on account" : "no sales" }}.</p>
				</Card>

				<!-- tills -->
				<Card title="Tills">
					<ul v-if="data.tills.length" class="divide-y divide-outline-gray-1">
						<li v-for="t in data.tills" :key="t.label" class="px-4 py-2.5">
							<div class="flex items-center gap-2">
								<span class="min-w-0 flex-1 truncate text-sm text-ink-gray-9">{{ t.label }}<span v-if="t.branch && !branch" class="text-ink-gray-5"> · {{ t.branch }}</span></span>
								<span class="text-sm tabular-nums text-ink-gray-9">{{ m(t.amount) }}</span>
							</div>
							<div class="flex items-center gap-2 text-xs text-ink-gray-5">
								<span>{{ t.sales }} {{ t.sales === 1 ? "sale" : "sales" }}</span>
								<span v-for="s in t.open" :key="s.name" class="inline-flex items-center gap-1 text-ink-green-7"><span class="size-1.5 rounded-full bg-ink-green-6" />open · {{ s.user }} since {{ time(s.since) }}</span>
							</div>
						</li>
					</ul>
					<p v-else class="px-4 py-3 text-sm text-ink-gray-5">No till open.</p>
				</Card>

				<!-- top items -->
				<Card v-if="data.items.length" title="Top items">
					<List :rows="data.items.map((p) => ({ label: p.label, sub: p.sub, value: m(p.value), bar: p.value / top(data.items) }))" />
				</Card>

				<!-- staff -->
				<Card v-if="data.staff.length > 1" title="By staff">
					<List :rows="data.staff.map((p) => ({ label: p.label, sub: p.sub, value: m(p.value), bar: p.value / top(data.staff) }))" />
				</Card>

				<!-- returns -->
				<Card v-if="data.returns.count" :title="`Returns (${data.returns.count})`">
					<ul class="divide-y divide-outline-gray-1">
						<li v-for="r in data.returns.rows" :key="r.name">
							<RouterLink :to="view(r.name)" class="flex items-center gap-3 px-4 py-2 hover:bg-surface-gray-1">
								<span class="w-10 shrink-0 text-xs tabular-nums text-ink-gray-5">{{ r.time }}</span>
								<span class="min-w-0 flex-1">
									<span class="block truncate text-sm text-ink-gray-9">{{ r.customer }}</span>
									<span class="block truncate text-xs text-ink-gray-5">{{ r.name }}{{ r.against ? ` · for ${r.against}` : "" }}</span>
								</span>
								<span class="text-sm tabular-nums text-ink-red-7">−{{ m(r.amount) }}</span>
							</RouterLink>
						</li>
					</ul>
				</Card>

				<!-- latest -->
				<Card title="Latest sales" class="@3xl:col-span-2">
					<ul class="divide-y divide-outline-gray-1">
						<li v-for="r in data.recent" :key="r.name" class="flex items-center gap-3 px-4 py-2">
							<span class="w-10 shrink-0 text-xs tabular-nums text-ink-gray-5">{{ r.time }}</span>
							<span class="min-w-0 flex-1">
								<RouterLink v-if="r.customer && !walkIn(r)" :to="`/customers/${encodeURIComponent(r.customer)}`" class="block truncate text-sm text-ink-gray-9 hover:underline">{{ r.customer_name }}</RouterLink>
								<span v-else class="block truncate text-sm text-ink-gray-9">{{ r.customer_name }}</span>
								<span class="block truncate text-xs text-ink-gray-5"><RouterLink :to="view(r.name)" class="hover:text-ink-gray-8 hover:underline">{{ r.name }}</RouterLink>{{ [r.paid_by || (r.on_account ? "on account" : null), r.by].filter(Boolean).map((x) => ` · ${x}`).join("") }}</span>
							</span>
							<Badge v-if="r.return" theme="red" label="Return" />
							<Badge v-else-if="r.on_account" theme="amber" label="On account" />
							<span class="w-24 shrink-0 text-right text-sm tabular-nums" :class="r.return ? 'text-ink-red-7' : 'text-ink-gray-9'">{{ m(r.amount) }}</span>
							<a :href="print(r.name)" target="_blank" rel="noopener" class="size-8 grid shrink-0 place-items-center rounded-4 text-ink-gray-5 hover:text-ink-gray-9" :aria-label="`Print ${r.name}`"><span class="lucide-printer size-4" /></a>
						</li>
					</ul>
					<a :href="listUrl" class="flex items-center gap-1.5 border-t border-outline-gray-1 px-4 py-2.5 text-sm text-ink-gray-6 hover:text-ink-gray-9">
						<span class="lucide-external-link size-4" />All of {{ date === data.today ? "today's" : "that day's" }} sales in the desk
					</a>
				</Card>
			</div>
		</div>
	</div>
</template>

<script setup>
import Choice from "@/components/Choice.vue";
import { computed, h, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Badge, Button } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import DateField from "@/components/DateField.vue";
import PageTop from "@/components/PageTop.vue";
import RxLoader from "@/components/RxLoader.vue";
import FigureSkeleton from "@/components/skeletons/FigureSkeleton.vue";
import { api, errorText } from "@/api";
import { bootNow } from "@/boot";
import { money } from "@/format";

// small pieces, only used here
const Stat = (p) =>
	h("div", { class: "min-w-0 rounded-6 border border-outline-gray-1 bg-surface-base px-3 py-3 sm:px-4" }, [
		h("div", { class: "truncate text-xs font-medium text-ink-gray-6" }, p.label),
		h("div", { class: ["mt-1 truncate text-base font-semibold sm:text-xl tabular-nums", p.alert ? "text-ink-red-7" : "text-ink-gray-9"] }, String(p.value)),
		h("div", { class: "mt-0.5 truncate text-xs text-ink-gray-5" }, p.sub),
	]);
Stat.props = ["label", "value", "sub", "alert"];
const Card = (p, { slots }) =>
	h("section", { class: "overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base" }, [
		h("h3", { class: "border-b border-outline-gray-1 px-4 py-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5" }, p.title),
		slots.default?.(),
	]);
Card.props = ["title"];
const List = (p) =>
	h(
		"ul",
		{ class: "divide-y divide-outline-gray-1" },
		p.rows.map((r) =>
			h("li", { class: "relative px-4 py-2" }, [
				h("div", { class: "absolute inset-y-1 left-0 rounded-e-sm bg-surface-gray-2", style: { width: `${Math.max(0, Math.round((r.bar || 0) * 100))}%` } }),
				h("div", { class: "relative flex items-center gap-2" }, [
					h("span", { class: "min-w-0 flex-1" }, [
						h("span", { class: "block truncate text-sm text-ink-gray-9" }, r.label),
						r.sub ? h("span", { class: "block truncate text-xs text-ink-gray-5" }, r.sub) : null,
					]),
					h("span", { class: "shrink-0 text-sm tabular-nums text-ink-gray-9" }, r.value),
				]),
			]),
		),
	);
List.props = ["rows"];

const route = useRoute();
const router = useRouter();
// the till, for an empty day (Rx Setup's POS action, when they may open it)
const pos = computed(() => (bootNow()?.actions || []).find((x) => (x.key === "link/pos" || x.key === "pos") && x.url));
const data = ref(null);
const loading = ref(false);
const error = ref("");
const date = ref(typeof route.query.date === "string" ? route.query.date : "");
const branch = ref(typeof route.query.branch === "string" ? route.query.branch : null);

const m = (v) => money(v, data.value?.currency);
const top = (rows) => Math.max(...rows.map((r) => r.value), 1);
const dayName = (d) => new Date(`${d}T12:00`).toLocaleDateString(undefined, { weekday: "long" });
const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);
const lastWeek = computed(() => (data.value ? `last ${dayName(data.value.before)}` : ""));
const time = (s) => new Date(s.replace(" ", "T")).toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
const walkIn = (r) => /walk-?in/i.test(r.customer || "");
const view = (n) => `/doc/sales-invoice/${encodeURIComponent(n)}`;
const print = (n) => `/printview?doctype=Sales%20Invoice&name=${encodeURIComponent(n)}&trigger_print=1`;
const listUrl = computed(() => `/app/sales-invoice?posting_date=${data.value?.date}&docstatus=1`);
const subtitle = computed(() => {
	if (!data.value) return "Takings, tills and returns";
	const where = data.value.scope === "mine" ? "Your sales" : data.value.branch || (data.value.scope === "all" ? "All branches" : "All my branches");
	const d = new Date(`${data.value.date}T12:00`).toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });
	return `${where} · ${d}`;
});

// every hour of a working day (08–20), widened to any sale outside it
const bars = computed(() => {
	const hrs = data.value?.hours;
	if (!hrs?.labels?.length) return [];
	const by = {};
	hrs.labels.forEach((l, i) => (by[parseInt(l, 10)] = { now: hrs.datasets[0].values[i] || 0, then: hrs.datasets[1]?.values[i] || 0 }));
	const got = Object.keys(by).map(Number);
	const out = [];
	for (let h = Math.min(8, ...got); h <= Math.max(20, ...got); h++) out.push({ label: `${String(h).padStart(2, "0")}:00`, ...(by[h] || { now: 0, then: 0 }) });
	return out;
});
const maxBar = computed(() => Math.max(1, ...bars.value.flatMap((b) => [b.now, b.then])));
const pct = (v) => `${Math.max(v > 0 ? 2 : 0, (Math.max(v, 0) / maxBar.value) * 100)}%`;
const labelEvery = computed(() => (bars.value.length > 12 ? 3 : bars.value.length > 6 ? 2 : 1));

function shift(n) {
	const d = new Date(`${date.value || data.value.today}T12:00`);
	d.setDate(d.getDate() + n);
	const s = d.toISOString().slice(0, 10);
	date.value = s > data.value.today ? data.value.today : s;
}

let seq = 0;
async function load() {
	const me = ++seq;
	loading.value = !!data.value;
	error.value = "";
	try {
		const d = await api("rx_ui.api.sales.day", { date: date.value || null, branch: branch.value || null });
		if (me !== seq) return;
		data.value = d;
		if (!date.value) date.value = d.date;
		if (branch.value === null) branch.value = d.branch || "";
	} catch (e) {
		if (me === seq) error.value = errorText(e);
	} finally {
		if (me === seq) loading.value = false;
	}
}
watch([date, branch], ([d, b]) => {
	if (!data.value) return;
	if (d === data.value.date && (b || null) === (data.value.branch || null)) return;
	router.replace({ query: { ...(d && d !== data.value.today ? { date: d } : {}), ...(b ? { branch: b } : {}) } });
	load();
});
load();
</script>
