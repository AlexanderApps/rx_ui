<!-- A report's table (frappe-ui/list): the columns sized by kind (text grows, numbers fixed
     and right-aligned), sortable headers, a totals row, cells that open what they name; a
     phone shows the definition's few columns. Wide reports scroll sideways. A page at a time
     (PAGE rows, then Show more). -->
<template>
	<div class="overflow-x-auto rounded-6 border border-outline-gray-1 bg-surface-base">
		<div :style="{ minWidth: `${minWidth}px` }">
			<List :columns="tracks" :row-height="40" class="list-row-px-4 list-gap-4 text-sm">
				<ListHeader class="bg-surface-gray-1">
					<ListHeaderCellSort
						v-for="c in shown"
						:key="c.fieldname"
						:direction="sort.by === c.fieldname ? sort.dir : null"
						:align="isNum(c) ? 'end' : 'start'"
						@click="toggle(c.fieldname)"
					>{{ c.label }}</ListHeaderCellSort>
				</ListHeader>
				<ListRows :items="page" :row-key="(r, i) => i">
					<template #default="{ item }">
						<ListRow>
							<ListCell v-for="(c, ci) in shown" :key="c.fieldname" :class="[isNum(c) ? 'justify-end tabular-nums' : '', item.bold || (tree && !item.indent) ? 'font-medium' : '']" :style="ci === 0 && item.indent ? { paddingInlineStart: `${item.indent * 16}px` } : undefined">
								<RouterLink v-if="item._links?.[c.fieldname]?.to" :to="item._links[c.fieldname].to" class="truncate text-ink-gray-9 hover:underline">{{ show(c, item[c.fieldname]) }}</RouterLink>
								<a v-else-if="item._links?.[c.fieldname]?.href" :href="item._links[c.fieldname].href" class="truncate text-ink-gray-9 hover:underline">{{ show(c, item[c.fieldname]) }}</a>
								<span v-else class="truncate" :class="tone(c, item[c.fieldname])" :title="String(item[c.fieldname] ?? '')">{{ show(c, item[c.fieldname]) }}</span>
							</ListCell>
						</ListRow>
					</template>
				</ListRows>
			</List>
			<!-- the totals, on the same columns -->
			<div v-if="hasTotals" class="grid items-center gap-4 border-t border-outline-gray-2 bg-surface-gray-1 px-4 py-2.5 text-sm font-medium text-ink-gray-9" :style="{ gridTemplateColumns: (isMobile ? tracks.base : tracks.md).join(' ') }">
				<span v-for="(c, i) in shown" :key="c.fieldname" :class="isNum(c) ? 'text-end tabular-nums' : ''">{{ c.fieldname in totals ? show(c, totals[c.fieldname]) : i === 0 ? "Total" : "" }}</span>
			</div>
		</div>
	</div>
	<ListFoot :shown="page.length" :more="page.length < sorted.length" :total="count" :note="more ? `the first ${rows.length} of ${count}: Export has them all` : ''" @more="limit += PAGE" />
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { List, ListCell, ListHeader, ListHeaderCellSort, ListRow, ListRows } from "frappe-ui/list";
import ListFoot from "@/components/ListFoot.vue";
import { date, dateTime, money, qty } from "@/format";
import { isMobile } from "@/screen";

const props = defineProps({
	columns: { type: Array, default: () => [] },
	rows: { type: Array, default: () => [] },
	totals: { type: Object, default: () => ({}) },
	mobile: { type: Array, default: () => [] },
	currency: { type: String, default: "" },
	count: { type: Number, default: 0 },
	more: Boolean,
});
const PAGE = 100;
const limit = ref(PAGE);
const sort = ref({ by: null, dir: null });
watch(() => props.rows, () => (limit.value = PAGE));

const isNum = (c) => ["Currency", "Float", "Int", "Percent"].includes(c.type);
const width = (c) => (c.type === "Currency" ? 130 : isNum(c) ? 100 : c.type === "Date" ? 110 : c.type === "Datetime" ? 150 : 160);
const track = (c, i) => (i === 0 || (!isNum(c) && c.type !== "Date") ? `minmax(${i === 0 ? 10 : 8}rem, 1fr)` : `${width(c) / 16}rem`);
const mobileCols = computed(() => {
	const want = props.mobile.length ? props.mobile : props.columns.slice(0, 3).map((c) => c.fieldname);
	return want.map((f) => props.columns.find((c) => c.fieldname === f)).filter(Boolean);
});
const shown = computed(() => (isMobile.value ? mobileCols.value : props.columns));
// a phone's few columns fit its width: text shares what's left, numbers and dates stay narrow
const phoneTrack = (c, i) => (c.type === "Currency" ? "6.5rem" : isNum(c) ? "4.5rem" : c.type === "Date" ? "5.5rem" : c.type === "Datetime" ? "7rem" : `minmax(0, ${i === 0 ? 1.5 : 1}fr)`);
const tracks = computed(() => ({ base: mobileCols.value.map(phoneTrack), md: props.columns.map(track) }));
const minWidth = computed(() => (isMobile.value ? 0 : props.columns.reduce((t, c, i) => t + (i === 0 ? 180 : width(c)) + 16, 32)));
// a tree (rows with an indent): its rows stay in order, indented; the top ones in bold
const tree = computed(() => props.rows.some((r) => Number(r.indent) > 0));
const hasTotals = computed(() => Object.keys(props.totals || {}).length > 0 && props.rows.length > 1);

function toggle(f) {
	const s = sort.value;
	sort.value = s.by !== f ? { by: f, dir: "desc" } : s.dir === "desc" ? { by: f, dir: "asc" } : { by: null, dir: null };
}
const sorted = computed(() => {
	const { by, dir } = sort.value;
	if (!by || tree.value) return props.rows;
	const c = props.columns.find((x) => x.fieldname === by);
	const k = (r) => (c && isNum(c) ? Number(r[by]) || 0 : String(r[by] ?? "").toLowerCase());
	return [...props.rows].sort((a, b) => (k(a) < k(b) ? -1 : k(a) > k(b) ? 1 : 0) * (dir === "asc" ? 1 : -1));
});
const page = computed(() => sorted.value.slice(0, limit.value));

function show(c, v) {
	if (v === null || v === undefined || v === "") return "";
	if (c.type === "Currency") return money(v, props.currency);
	if (c.type === "Percent") return `${(Number(v) || 0).toFixed(1)}%`;
	if (c.type === "Float" || c.type === "Int") return qty(v);
	if (c.type === "Date") return date(String(v).slice(0, 10));
	if (c.type === "Datetime") return dateTime(v);
	if (c.type === "Check") return Number(v) ? "✓" : "";
	return String(v);
}
const tone = (c, v) => (isNum(c) && Number(v) < 0 ? "text-ink-red-7" : "text-ink-gray-8");
</script>
