<!-- /report/<key>: one report (rx_ui.api.reports): its filters (the last ones used kept on this
     device), its figures, its chart, then its table with totals. Refresh runs it again; Export
     gives every row as Excel or CSV; In the desk opens it there with the same filters. -->
<template>
	<PageTop :title="def?.label || 'Report'" :subtitle="def?.description" :crumbs="[{ label: 'Reports', to: '/reports' }]" :desk="r?.desk_url || def?.desk_url || ''">
		<template v-if="def" #actions>
			<Button variant="ghost" size="sm" icon-left="lucide-refresh-cw" :loading="loading" @click="load(true)">Refresh</Button>
			<Dropdown v-if="def.can_export" :options="[{ label: 'Excel', onClick: () => download('xlsx') }, { label: 'CSV', onClick: () => download('csv') }]">
				<Button variant="subtle" size="sm" icon-left="lucide-download">Export</Button>
			</Dropdown>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1400px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error && !def" :text="error" />
		<template v-if="def">
			<ReportFilters ref="filtersRef" :def="def" :start="saved" class="mb-4" @change="changed" />
			<ErrorNote v-if="error" :text="error" class="mb-3" />
			<FigureSkeleton v-if="!r && loading" class="mb-4" />
			<div v-if="r" :class="{ 'opacity-60 transition-opacity': loading }">
				<p v-if="r.message" class="mb-3 rounded-6 border border-outline-gray-1 bg-surface-gray-1 px-3 py-2 text-sm text-ink-gray-7">{{ r.message }}</p>
				<div v-if="r.cards.length" class="mb-4 grid grid-cols-2 gap-3 @3xl:grid-cols-4" :class="r.cards.length > 4 ? '@5xl:grid-cols-5' : ''">
					<div v-for="c in r.cards" :key="c.label" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3">
						<div class="truncate text-xs text-ink-gray-5">{{ c.label }}</div>
						<div class="mt-1 truncate text-lg font-semibold tabular-nums" :class="TONE[c.tone] || 'text-ink-gray-9'">{{ c.money ? money(c.value, r.currency) : typeof c.value === "number" ? qty(c.value) : c.value }}</div>
					</div>
				</div>
				<ReportChart v-if="r.chart && r.chart.rows.length > 1" :chart="r.chart" :currency="r.currency" class="mb-4" />
				<div v-if="!r.rows.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">Nothing for these filters.</div>
				<ReportTable v-else :columns="r.columns" :rows="r.rows" :totals="r.totals" :mobile="r.mobile" :currency="r.currency" :count="r.count" :more="r.more" />
				<p class="mt-3 text-xs text-ink-gray-5">{{ r.cached ? "From a run" : "Ran" }} {{ dateTime(r.ran_at) }}{{ r.cached ? "" : ` in ${(r.ms / 1000).toFixed(1)} s` }} · {{ r.count }} {{ r.count === 1 ? "row" : "rows" }}</p>
			</div>
		</template>
	</div>
</template>

<script setup>
import { defineAsyncComponent, ref, watch } from "vue";
import { Button, Dropdown } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import ReportFilters from "@/components/reports/ReportFilters.vue";
import ReportTable from "@/components/reports/ReportTable.vue";
import FigureSkeleton from "@/components/skeletons/FigureSkeleton.vue";
import { api, errorText } from "@/api";
import { dateTime, money, qty } from "@/format";

// the chart (ECharts) loads only when a report has one
const ReportChart = defineAsyncComponent(() => import("@/components/reports/ReportChart.vue"));
const TONE = { red: "text-ink-red-7", green: "text-ink-green-7", orange: "text-ink-amber-7" };
const props = defineProps({ name: String }); // the report's key (a prop can't be called "key")
const def = ref(null);
const r = ref(null);
const saved = ref({});
const loading = ref(false);
const error = ref("");
const filtersRef = ref(null);
const store = (k) => `rx_report_${k}`;
let values = {};
let seq = 0;

async function open(key) {
	def.value = r.value = null;
	error.value = "";
	try {
		saved.value = JSON.parse(localStorage.getItem(store(key)) || "{}");
	} catch {
		saved.value = {};
	}
	try {
		def.value = await api("rx_ui.api.reports.get", { key });
	} catch (e) {
		error.value = errorText(e);
		return;
	}
	setTimeout(() => {
		values = filtersRef.value?.values() || {};
		load();
	});
}
watch(() => props.name, open, { immediate: true });

function changed(v) {
	values = v;
	try {
		localStorage.setItem(store(props.name), JSON.stringify(v));
	} catch {
		/* private mode: not kept */
	}
	load();
}
const sent = () => Object.fromEntries(Object.entries(values).filter(([k]) => !k.startsWith("_")));

async function load(fresh = false) {
	const me = ++seq;
	loading.value = true;
	error.value = "";
	try {
		const got = await api("rx_ui.api.reports.run", { key: props.name, filters: JSON.stringify(sent()), fresh: fresh ? 1 : 0 });
		if (me === seq) r.value = got;
	} catch (e) {
		if (me === seq) error.value = errorText(e);
	} finally {
		if (me === seq) loading.value = false;
	}
}
function download(fmt) {
	const q = new URLSearchParams({ key: props.name, filters: JSON.stringify(sent()), file_format: fmt });
	window.open(`/api/method/rx_ui.api.reports.export?${q}`, "_blank");
}
</script>
