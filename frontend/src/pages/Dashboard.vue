<!-- Overview: the business at a glance, drawn with frappe-ui's charts. The cards and who sees
     what are Rx Home's dashboard (rx_setup.home): sales, margin, payments, items, branches,
     staff, what's owed, stock, expiry, purchases, expenses, care. Each section: its figures
     (with the change against the period before) beside its charts and lists. Each card opens
     rx_ui's own screen where there is one, else the desk. -->
<template>
	<PageTop title="Overview" :subtitle="subtitle">
		<template #actions>
			<Choice v-model="period" :options="periodOptions" label="Period" height="8" class="w-40" />
			<Button variant="subtle" size="sm" icon="lucide-refresh-cw" label="Refresh" :loading="loading" @click="load(1)" />
		</template>
		<template #mobile>
			<Button variant="ghost" size="md" icon="lucide-refresh-cw" label="Refresh" :loading="loading" @click="load(1)" />
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1400px] px-4 py-4 sm:px-5">
		<Choice v-model="period" :options="periodOptions" label="Period" height="9" class="mb-4 @xl:hidden" />
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<FigureSkeleton v-if="!d && !error" :sections="2" titled grid="grid-cols-1 @lg:grid-cols-2 @4xl:grid-cols-4" :charts="1" chart-height="h-80" />
		<div v-else-if="d && !d.enabled" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">
			The dashboard is switched off (Rx Setup Settings → Rx Home → Dashboard).
		</div>
		<div v-else-if="d" class="flex flex-col gap-6" :class="{ 'opacity-60': loading }">
			<section v-for="s in d.sections" :key="s.label">
				<h2 class="mb-2 text-sm font-semibold text-ink-gray-8">{{ s.label }}</h2>
				<!-- the section's figures, in a row -->
				<div v-if="s.widgets.some((w) => w.kind === 'number')" class="mb-3 grid grid-cols-1 gap-3 @lg:grid-cols-2 @4xl:grid-cols-4">
					<template v-for="w in s.widgets.filter((x) => x.kind === 'number')" :key="w.key">
						<!-- h-full: a row's figures share one height (the one with a sparkline sets it) -->
						<div class="relative h-full">
							<NumberCard
								class="h-full"
								:title="w.label"
								:value="num(w.data.value)"
								:format="fmt(w.data)"
								:suffix="w.data.unit ? ` ${w.data.unit}` : ''"
								:delta="w.data.delta ?? null"
								delta-suffix="%"
								:delta-caption="w.period ? 'vs the period before' : ''"
								:negative-is-better="w.data.good === 'down'"
								:sparkline="w.key === 'sales' && spark ? { data: spark } : undefined"
							>
								<template #actions><OpenLink :to="openOf(w)" /></template>
								<template v-if="w.data.sub?.length" #caption>
									<span :class="TONE[w.data.tone] || 'text-ink-gray-5'">{{ w.data.sub.join(" · ") }}</span>
								</template>
							</NumberCard>
						</div>
					</template>
				</div>
				<!-- then its charts and lists, two to a row -->
				<div class="grid grid-cols-1 gap-3 @3xl:grid-cols-2">
					<template v-for="w in s.widgets.filter((x) => x.kind !== 'number')" :key="w.key">
						<!-- over time: this period against the period before -->
						<div v-if="w.kind === 'chart'" :class="[CARD, 'h-80 @3xl:col-span-2']">
							<component
								:is="w.data.type === 'line' ? LineChart : BarChart"
								:title="w.label"
								:subtitle="periodLabel"
								:data="wide(w.data)"
								x="label"
								:y="w.data.datasets.map((x) => x.name)"
								:x-axis="{ type: 'category' }"
								:y-axis="{ format: axis(w.data) }"
								palette="categorical"
								:series-config="{ [w.data.datasets[1]?.name || '_']: { dashed: true } }"
							>
								<template #actions><OpenLink :to="openOf(w)" /></template>
							</component>
						</div>

						<!-- shares of a whole: payments, item groups -->
						<div v-else-if="DONUT.has(w.key) && w.kind === 'bars'" :class="[CARD, 'h-80']">
							<DonutChart
								:title="w.label"
								:subtitle="periodLabel"
								:data="w.data.rows"
								category="label"
								value="value"
								:format="fmt(w.data)"
								:center-label="w.key === 'payments' ? 'received' : 'sales'"
								:max-slices="6"
							>
								<template #actions><OpenLink :to="openOf(w)" /></template>
							</DonutChart>
						</div>

						<!-- stock by expiry: each bucket in its own colour -->
						<div v-else-if="w.key === 'expiring'" :class="[CARD, 'h-80']">
							<BarChart
								:title="w.label"
								subtitle="Value at cost, by time to expiry"
								:data="w.data.rows"
								x="label"
								y="value"
								:x-axis="{ type: 'category' }"
								:y-axis="{ format: axis(w.data) }"
								:series-config="{ value: { echartOptions: { itemStyle: { color: (p) => w.data.rows[p.dataIndex]?.colour } } } }"
							>
								<template #actions><OpenLink :to="openOf(w)" /></template>
							</BarChart>
						</div>

						<!-- a ranking: items, branches, staff -->
						<div v-else-if="w.kind === 'bars' || (w.kind === 'list' && numeric(w))" :class="[CARD, 'h-80']">
							<BarChart
								:title="w.label"
								:subtitle="w.period ? periodLabel : 'Now'"
								:data="w.data.rows.map((r) => ({ label: r.label, value: num(r.value) }))"
								x="label"
								y="value"
								horizontal
								:y-axis="{ format: axis(w.data) }"
								:series-config="{ value: { showDataLabels: true } }"
							>
								<template #actions><OpenLink :to="openOf(w)" /></template>
							</BarChart>
						</div>

						<!-- a list: open tills, most asked for -->
						<div v-else :class="[CARD, 'min-h-48']">
							<div class="mb-2 flex items-start justify-between gap-2">
								<div>
									<div class="text-base font-semibold text-ink-gray-9">{{ w.label }}</div>
									<div class="text-sm text-ink-gray-5">{{ w.period ? periodLabel : "Now" }}</div>
								</div>
								<OpenLink :to="openOf(w)" />
							</div>
							<div v-if="!w.data.rows?.length" class="py-6 text-center text-sm text-ink-gray-5">{{ w.data.empty || "Nothing here." }}</div>
							<ul v-else class="divide-y divide-outline-gray-1">
								<li v-for="(r, i) in w.data.rows" :key="i" class="flex items-center justify-between gap-3 py-2 text-sm">
									<div class="min-w-0">
										<div class="truncate text-ink-gray-9">{{ r.label }}</div>
										<div v-if="r.sub" class="truncate text-xs text-ink-gray-5">{{ r.sub }}</div>
									</div>
									<span class="shrink-0 tabular-nums" :class="TONE[r.tone] || 'text-ink-gray-8'">{{ typeof r.value === "number" ? fmt(w.data)(r.value) : r.value }}</span>
								</li>
							</ul>
						</div>
					</template>

					<!-- when the counter is busy: sales by weekday and hour -->
					<div v-if="s.label === 'Sales' && d.busy_hours" :class="[CARD, 'h-72 @3xl:col-span-2']">
						<HeatmapChart
							title="Busy hours"
							:subtitle="`Sales by weekday and hour, last ${d.busy_hours.weeks} weeks`"
							:data="d.busy_hours.cells"
							x="hour"
							y="day"
							value="sales"
							palette="sequential"
						/>
					</div>
				</div>
			</section>
		</div>
	</div>
</template>

<script setup>
import { computed, h, onMounted, ref, watch } from "vue";
import { RouterLink, useRoute, useRouter } from "vue-router";
import { Button } from "frappe-ui";
import { BarChart, DonutChart, HeatmapChart, LineChart, NumberCard } from "frappe-ui/charts";

import Choice from "@/components/Choice.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import FigureSkeleton from "@/components/skeletons/FigureSkeleton.vue";
import { api, errorText } from "@/api";
import { bootNow } from "@/boot";
import { money } from "@/format";

const CARD = "rx-chart flex min-w-0 flex-col rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3";
const TONE = { red: "text-ink-red-7", orange: "text-ink-amber-7", green: "text-ink-green-7" };
const DONUT = new Set(["payments", "sales_mix"]);
// cards that open one of rx_ui's own screens (else the desk target rx_setup gives)
const HERE = {
	sales: "/sales",
	returns: "/sales",
	tills: "/shifts",
	stock_advice: "/advice",
	low_stock: "/stock-health?tab=low",
	transfer_routes: "/transfer-register?group_by=route",
	expiring: "/stock-health?tab=expiring",
	customer_requests: "/requests",
	most_asked: "/pings",
	refills_due: "/refills",
};
const SCOPE = { mine: "Your own", branch: "Your branches", all: "All branches" };

const route = useRoute();
const router = useRouter();
const d = ref(null);
const error = ref("");
const loading = ref(false);
const period = ref(typeof route.query.period === "string" ? route.query.period : "");

const periodOptions = computed(() => (d.value?.periods || ["today", "yesterday", "week", "month", "30days"]).map((p) => ({ value: p, label: d.value?.period_labels?.[p] || p })));
const periodLabel = computed(() => d.value?.period_labels?.[d.value.period] || "");
const subtitle = computed(() => {
	if (!d.value?.enabled) return "The business at a glance";
	const sc = d.value.sections?.[0]?.widgets?.[0]?.scope;
	return [periodLabel.value, d.value.place || SCOPE[sc]].filter(Boolean).join(" · ");
});

async function load(fresh = 0) {
	loading.value = true;
	error.value = "";
	try {
		d.value = await api("rx_ui.api.dashboard.get", { period: period.value || undefined, fresh });
		if (!period.value && d.value.period) period.value = d.value.period;
	} catch (e) {
		error.value = errorText(e);
	} finally {
		loading.value = false;
	}
}
onMounted(() => load());
watch(period, (p, before) => {
	if (!before || p === d.value?.period) return;
	router.replace({ query: { ...route.query, period: p } });
	load();
});

// ---- shaping rx_setup's card data for frappe-ui's charts
const num = (v) => (typeof v === "number" ? v : Number(v) || 0);
const numeric = (w) => (w.data.rows || []).length > 0 && w.data.rows.every((r) => typeof r.value === "number");
function fmt(data) {
	if (data.format === "currency") return (v) => money(v, data.currency || d.value?.currency);
	return (v) => new Intl.NumberFormat().format(v);
}
// axes and tooltips: short (GH₵1.6K); the figure cards give the full amount
function axis(data) {
	const cur = data.currency || d.value?.currency || "GHS";
	let f;
	try {
		f = new Intl.NumberFormat(undefined, data.format === "currency" ? { style: "currency", currency: cur, notation: "compact", maximumFractionDigits: 1 } : { notation: "compact", maximumFractionDigits: 1 });
	} catch {
		f = new Intl.NumberFormat(undefined, { notation: "compact", maximumFractionDigits: 1 });
	}
	return (v) => f.format(v);
}
// {labels, datasets: [{name, values}]} → rows, one per label, a column per dataset
const wide = (data) => data.labels.map((label, i) => Object.fromEntries([["label", label], ...data.datasets.map((ds) => [ds.name, num(ds.values[i])])]));
// the Sales card's sparkline: the sales trend's line for this period
const spark = computed(() => {
	const t = d.value?.sections?.flatMap((s) => s.widgets).find((w) => w.key === "sales_trend");
	const v = t?.data?.datasets?.[0]?.values;
	return v && v.length > 1 ? v.map(num) : null;
});

// where a card's ↗ goes: rx_ui's screen when there is one the person may use, else the desk
const mine = new Set((bootNow()?.actions || []).map((a) => a.key));
function openOf(w) {
	const here = HERE[w.key];
	if (here && mine.has(here.slice(1).split("?")[0])) return { to: here };
	const o = w.open;
	if (!o?.target) return null;
	if (o.kind === "report") return { href: `/app/query-report/${encodeURIComponent(o.target)}` };
	if (o.kind === "list") {
		const q = new URLSearchParams(Object.entries(o.filters || {}).map(([k, v]) => [k, String(v)]));
		return { href: `/app/${o.target.toLowerCase().replace(/ /g, "-")}${q.toString() ? `?${q}` : ""}` };
	}
	return { href: `/app/${o.target}` };
}
const OpenLink = (props) => {
	const t = props.to;
	if (!t) return null;
	const cls = "grid size-7 place-items-center rounded-4 text-ink-gray-5 hover:bg-surface-gray-2 hover:text-ink-gray-8";
	const icon = h("span", { class: t.to ? "lucide-arrow-right size-4" : "lucide-arrow-up-right size-4" });
	return t.to
		? h(RouterLink, { to: t.to, class: cls, "aria-label": "Open", title: "Open" }, () => icon)
		: h("a", { href: t.href, class: cls, "aria-label": "Open in the desk", title: "Open in the desk" }, [icon]);
};
OpenLink.props = ["to"];
</script>
