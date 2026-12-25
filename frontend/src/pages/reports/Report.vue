<!-- /report/<key>: one report (rx_ui.api.reports): its filters (the last ones used kept on this
     device), its figures, its chart, then its table with totals. Refresh runs it again; Export
     gives every row as Excel or CSV; In the desk opens it there with the same filters. -->
<template>
	<PageTop :title="def?.label || 'Report'" :subtitle="def?.description" :crumbs="[{ label: 'Reports', to: '/reports' }]" :desk="r?.desk_url || def?.desk_url || ''">
		<template v-if="def" #actions>
			<RouterLink v-for="a in shownActions" :key="a.label" :to="a.to"><Button variant="subtle" size="sm" :icon-left="ICONS[a.icon]">{{ a.label }}</Button></RouterLink>
			<Button variant="ghost" size="sm" icon-left="lucide-refresh-cw" :loading="loading" @click="load(true)">Refresh</Button>
			<Button v-if="def.print && r?.rows?.length" variant="ghost" size="sm" icon-left="lucide-printer" @click="print">Print</Button>
			<Dropdown v-if="def.can_export" :options="[{ label: 'Excel', onClick: () => download('xlsx') }, { label: 'CSV', onClick: () => download('csv') }]">
				<Button variant="subtle" size="sm" icon-left="lucide-download">Export</Button>
			</Dropdown>
		</template>
		<!-- a phone: everything above in one menu -->
		<template v-if="def" #mobile>
			<Dropdown :options="phoneMenu"><Button variant="ghost" size="md" icon="lucide-more-horizontal" label="More" /></Dropdown>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1400px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error && !def" :text="error" />
		<template v-if="def">
			<ReportFilters ref="filtersRef" :def="def" :start="saved" :compact="isMobile" class="mb-4" @change="changed" />
			<ErrorNote v-if="error" :text="error" class="mb-3" />
			<FigureSkeleton v-if="!r && loading" class="mb-4" />
			<div v-if="r?.needs" class="rounded-6 border border-dashed border-outline-gray-3 px-4 py-8 text-center text-sm text-ink-gray-6">Choose {{ r.needs.join(", ").toLowerCase() }} to see the report.</div>
			<div v-else-if="r" :class="{ 'opacity-60 transition-opacity': loading }">
				<p v-if="r.message" class="mb-3 rounded-6 border border-outline-gray-1 bg-surface-gray-1 px-3 py-2 text-sm text-ink-gray-7">{{ r.message }}</p>
				<!-- the figures: frappe-ui number cards (a report's own text figure shows as it is) -->
				<div v-if="r.cards.length" class="mb-4 grid grid-cols-2 gap-3 @3xl:grid-cols-4" :class="r.cards.length > 4 ? '@5xl:grid-cols-5' : ''">
					<NumberCard v-for="c in r.cards" :key="c.label" class="h-full" :class="TONE[c.tone]" :title="c.label" :value="typeof c.value === 'number' ? c.value : c.value ?? null" :format="cardFormat(c)" />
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
import { computed, defineAsyncComponent, ref, watch } from "vue";
import { Button, Dropdown } from "frappe-ui";
import { NumberCard } from "frappe-ui/charts";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import ReportFilters from "@/components/reports/ReportFilters.vue";
import ReportTable from "@/components/reports/ReportTable.vue";
import FigureSkeleton from "@/components/skeletons/FigureSkeleton.vue";
import { api, errorText } from "@/api";
import { date, dateTime, money, qty } from "@/format";
import { ICONS } from "@/icons";
import { isMobile } from "@/screen";
import { useRoute, useRouter } from "vue-router";

// the chart (ECharts) loads only when a report has one
const ReportChart = defineAsyncComponent(() => import("@/components/reports/ReportChart.vue"));
// a figure's tone: the number card's value in red, green or amber
const TONE = { red: "[&_.tabular-nums]:!text-ink-red-7", green: "[&_.tabular-nums]:!text-ink-green-7", orange: "[&_.tabular-nums]:!text-ink-amber-7" };
const route = useRoute();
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
	// a link can set filters: /report/customer-statement?customer=X
	for (const [k, x] of Object.entries(route.query)) if (typeof x === "string") saved.value[k] = x;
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
// a number card's format: money, a percentage or a count (a text figure isn't formatted)
// a figure as text (the printed page): money, a percentage, a count, or the report's own words
const card = (c) => (typeof c.value !== "number" ? c.value : cardFormat(c)(c.value));
const cardFormat = (c) => (c.money ? (v) => money(v, r.value.currency) : c.percent ? (v) => `${(Number(v) || 0).toFixed(1)}%` : (v) => qty(v));
// the definition's buttons (Receive payment…), once the filters they name are set
const shownActions = computed(() =>
	(def.value?.actions || [])
		.map((a) => {
			let ok = true;
			const to = a.to.replace(/\{(\w+)\}/g, (_m, k) => {
				const x = r.value?.filters?.[k];
				if (!x) ok = false;
				return encodeURIComponent(x || "");
			});
			return ok ? { ...a, to } : null;
		})
		.filter(Boolean),
);

// a phone's menu: the definition's buttons, Refresh, Print, Export, In the desk
const router = useRouter();
const phoneMenu = computed(() => {
	const desk = r.value?.desk_url || def.value?.desk_url;
	return [
		...shownActions.value.map((a) => ({ label: a.label, icon: ICONS[a.icon], onClick: () => router.push(a.to) })),
		{ label: "Refresh", icon: "lucide-refresh-cw", onClick: () => load(true) },
		...(def.value?.print && r.value?.rows?.length ? [{ label: "Print", icon: "lucide-printer", onClick: print }] : []),
		...(def.value?.can_export ? [{ label: "Export Excel", icon: "lucide-download", onClick: () => download("xlsx") }, { label: "Export CSV", icon: "lucide-download", onClick: () => download("csv") }] : []),
		...(desk ? [{ label: "In the desk", icon: "lucide-external-link", onClick: () => (window.location.href = desk) }] : []),
	];
});

// Print: the report on its own page (its filters, figures and every row), printed from there
function print() {
	const esc = (x) => String(x ?? "").replace(/[&<>"]/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[ch]);
	const num = (c) => ["Currency", "Float", "Int", "Percent"].includes(c.type);
	const cell = (c, x) => (x === null || x === undefined || x === "" ? "" : c.type === "Currency" ? money(x, r.value.currency) : c.type === "Percent" ? `${(+x || 0).toFixed(1)}%` : num(c) ? qty(x) : c.type === "Date" ? date(String(x).slice(0, 10)) : c.type === "Datetime" ? dateTime(x) : c.type === "Check" ? (Number(x) ? "✓" : "") : x);
	const f = r.value.filters || {};
	const p = def.value.period;
	const shown = def.value.filters.filter((x) => f[x.fieldname] && !(Array.isArray(f[x.fieldname]) && x.scope)).map((x) => `${esc(x.label)}: ${esc([].concat(f[x.fieldname]).join(", "))}`);
	if (p) shown.unshift(`${date(f[p.from])} – ${date(f[p.to])}`);
	const cols = r.value.columns;
	const head = cols.map((c) => `<th class="${num(c) ? "n" : ""}">${esc(c.label)}</th>`).join("");
	const body = r.value.rows.map((row) => `<tr class="${row.bold ? "b" : ""}">${cols.map((c, i) => `<td class="${num(c) ? "n" : c.type === "Date" ? "d" : ""}" style="${i === 0 && row.indent ? `padding-left:${row.indent * 12 + 6}px` : ""}">${esc(cell(c, row[c.fieldname]))}</td>`).join("")}</tr>`).join("");
	const tot = Object.keys(r.value.totals || {}).length ? `<tr class="t">${cols.map((c, i) => `<td class="${num(c) ? "n" : ""}">${c.fieldname in r.value.totals ? esc(cell(c, r.value.totals[c.fieldname])) : i === 0 ? "Total" : ""}</td>`).join("")}</tr>` : "";
	const cards = (r.value.cards || []).map((c) => `<div class="c"><div class="l">${esc(c.label)}</div><div class="v">${esc(card(c))}</div></div>`).join("");
	const w = window.open("", "_blank");
	if (!w) return;
	w.document.write(`<!doctype html><html><head><meta charset="utf-8"><title>${esc(def.value.label)}</title><style>
		body{font:12px system-ui,sans-serif;color:#111;margin:24px} h1{font-size:18px;margin:0} .s{color:#555;margin:4px 0 12px}
		.cs{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:12px} .c{border:1px solid #ddd;border-radius:6px;padding:6px 10px} .l{color:#666;font-size:11px} .v{font-weight:600;font-size:14px}
		table{border-collapse:collapse;width:100%} th,td{border-bottom:1px solid #e5e5e5;padding:4px 6px;text-align:left;vertical-align:top} th{background:#f5f5f5;font-weight:600}
		.n{text-align:right;white-space:nowrap} .d{white-space:nowrap} tr.b td{font-weight:600} tr.t td{font-weight:700;border-top:2px solid #999} .f{color:#777;margin-top:10px;font-size:10px}
		@page{margin:12mm${cols.length > 8 ? ";size:landscape" : ""}} thead{display:table-header-group}
	</style></head><body><h1>${esc(def.value.label)}</h1><div class="s">${shown.join(" · ")}</div><div class="cs">${cards}</div>
	<table><thead><tr>${head}</tr></thead><tbody>${body}${tot}</tbody></table>
	<div class="f">${r.value.more ? `The first ${r.value.rows.length} of ${r.value.count} rows. ` : ""}Printed ${esc(new Date().toLocaleString())}</div>
	<script>window.onload=()=>{window.print()}<\/script></body></html>`);
	w.document.close();
}

function download(fmt) {
	const q = new URLSearchParams({ key: props.name, filters: JSON.stringify(sent()), file_format: fmt });
	window.open(`/api/method/rx_ui.api.reports.export?${q}`, "_blank");
}
</script>
