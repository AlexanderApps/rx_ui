<!-- A report's filters: the period (presets, or two dates), then the definition's own — a link
     (one, or several as chips), a choice (tabs when the definition says so), a tick. Emits the
     values whenever one changes. On a phone (compact) it's one row — the period as a dropdown and
     a Filters button with how many are set — and the rest opens below; it starts open when the
     report needs something chosen. Its dropdowns and dates are filled (frappe-ui's subtle), not outlined. -->
<template>
	<div class="grid gap-3">
		<div v-if="compact" class="flex items-center gap-2">
			<div v-if="def.period && shownWhen(def.period)" class="w-0 min-w-0 flex-1">
				<Choice variant="subtle" :model-value="preset" :options="PERIODS.map((p) => ({ value: p.k, label: p.k === 'custom' ? 'Pick dates' : p.l }))" label="Period" @update:model-value="pick" />
			</div>
			<div v-else class="flex-1" />
			<Button v-if="others.length || tabs || preset === 'custom'" variant="subtle" size="md" class="shrink-0" icon-left="lucide-sliders-horizontal" :aria-expanded="open" @click="open = !open">Filters{{ setCount ? ` · ${setCount}` : "" }}</Button>
		</div>
		<span v-if="compact && def.period && shownWhen(def.period) && preset !== 'custom'" class="-mt-1.5 text-xs text-ink-gray-5">{{ date(v[def.period.from]) }} – {{ date(v[def.period.to]) }}</span>
		<div v-if="compact && open && preset === 'custom'" class="flex items-center gap-2">
			<DateField variant="subtle" v-model="v[def.period.from]" class="min-w-0 flex-1" :max="v[def.period.to] || undefined" @update:model-value="changed" />
			<span class="text-xs text-ink-gray-5">to</span>
			<DateField variant="subtle" v-model="v[def.period.to]" class="min-w-0 flex-1" :min="v[def.period.from] || undefined" @update:model-value="changed" />
		</div>
		<div v-if="!compact && def.period && shownWhen(def.period)" class="flex flex-wrap items-center gap-2">
			<div class="flex flex-wrap rounded-4 bg-surface-gray-2 p-0.5 text-xs" role="tablist" aria-label="Period">
				<button v-for="p in PERIODS" :key="p.k" type="button" role="tab" :aria-selected="preset === p.k" class="rounded-3 px-2.5 py-1.5" :class="preset === p.k ? 'bg-surface-base text-ink-gray-9 shadow-sm' : 'text-ink-gray-6'" @click="pick(p.k)">{{ p.l }}</button>
			</div>
			<template v-if="preset === 'custom'">
				<DateField variant="subtle" v-model="v[def.period.from]" class="w-40" :max="v[def.period.to] || undefined" @update:model-value="changed" />
				<span class="text-xs text-ink-gray-5">to</span>
				<DateField variant="subtle" v-model="v[def.period.to]" class="w-40" :min="v[def.period.from] || undefined" @update:model-value="changed" />
			</template>
			<span v-else class="text-xs text-ink-gray-5">{{ date(v[def.period.from]) }} – {{ date(v[def.period.to]) }}</span>
		</div>
		<div v-if="tabs && (!compact || open)" class="flex w-fit flex-wrap rounded-4 bg-surface-gray-2 p-0.5 text-xs" role="tablist" :aria-label="tabs.label">
			<span class="px-2 py-1.5 text-ink-gray-5">{{ tabs.label }}</span>
			<button v-for="o in opts(tabs)" :key="o.value" type="button" role="tab" :aria-selected="v[tabs.fieldname] === o.value" class="rounded-3 px-2.5 py-1.5" :class="v[tabs.fieldname] === o.value ? 'bg-surface-base text-ink-gray-9 shadow-sm' : 'text-ink-gray-6'" @click="set(tabs.fieldname, o.value)">{{ o.label }}</button>
		</div>
		<div v-if="others.length && (!compact || open)" class="grid gap-3 @xl:grid-cols-2 @4xl:grid-cols-3">
			<div v-for="f in others" :key="f.fieldname">
				<span v-if="f.type !== 'check'" class="mb-1 block text-xs font-medium text-ink-gray-6">{{ f.label }}<span v-if="f.required" class="text-ink-red-6"> *</span></span>
				<span v-else class="mb-1 hidden text-xs @xl:block" aria-hidden="true">&nbsp;</span>
				<template v-if="f.type === 'link'">
					<LinkInput variant="subtle" v-if="!f.multi" :model-value="v[f.fieldname] || null" :search="(t) => find(f, t)" :label="f.label" :placeholder="f.required ? 'Choose' : f.scope ? 'All yours' : 'All'" class="w-full" @update:model-value="(x) => set(f.fieldname, x || null)" />
					<template v-else>
						<LinkInput variant="subtle" :key="`${f.fieldname}-${(v[f.fieldname] || []).length}`" :model-value="null" :search="(t) => find(f, t)" :label="f.label" :placeholder="(v[f.fieldname] || []).length ? 'Add another' : f.scope ? 'All yours' : 'All'" class="w-full" @update:model-value="(x) => add(f.fieldname, x)" />
						<div v-if="(v[f.fieldname] || []).length" class="mt-1.5 flex flex-wrap gap-1.5">
							<button v-for="x in v[f.fieldname]" :key="x" type="button" class="inline-flex items-center gap-1 rounded-full bg-surface-gray-2 px-2 py-0.5 text-xs text-ink-gray-8 hover:bg-surface-gray-3" :aria-label="`Remove ${x}`" @click="drop(f.fieldname, x)">{{ labels[x] || x }}<span class="lucide-x size-3" /></button>
						</div>
					</template>
				</template>
				<Choice variant="subtle" v-else-if="f.type === 'select'" :model-value="v[f.fieldname] || ''" :options="opts(f)" :label="f.label" @update:model-value="(x) => set(f.fieldname, x)" />
				<Checkbox v-else-if="f.type === 'check'" :model-value="!!v[f.fieldname]" size="md" class="h-9" :label="f.label" @update:model-value="(x) => set(f.fieldname, x ? 1 : 0)" />
				<input v-else-if="f.type === 'int'" :value="v[f.fieldname] ?? ''" inputmode="numeric" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm tabular-nums" :aria-label="f.label" @change="(e) => set(f.fieldname, e.target.value.trim() === '' ? null : parseInt(e.target.value, 10) || 0)" />
				<DateField variant="subtle" v-else-if="f.type === 'date'" :model-value="v[f.fieldname]" @update:model-value="(x) => set(f.fieldname, x)" />
				<input v-else :value="v[f.fieldname] || ''" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" :aria-label="f.label" @change="(e) => set(f.fieldname, e.target.value.trim() || null)" />
			</div>
		</div>
	</div>
</template>

<script setup>
import { computed, reactive, ref } from "vue";
import { Button, Checkbox } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import DateField from "@/components/DateField.vue";
import LinkInput from "@/components/form/LinkInput.vue";
import { api } from "@/api";
import { date } from "@/format";

const props = defineProps({ def: { type: Object, required: true }, start: { type: Object, default: () => ({}) }, compact: Boolean });
const emit = defineEmits(["change"]);
const PERIODS = [
	{ k: "today", l: "Today" },
	{ k: "this_week", l: "This week" },
	{ k: "this_month", l: "This month" },
	{ k: "last_month", l: "Last month" },
	{ k: "last_30", l: "30 days" },
	{ k: "this_quarter", l: "Quarter" },
	{ k: "this_year", l: "Year" },
	{ k: "custom", l: "Dates" },
];
const v = reactive({ ...Object.fromEntries(props.def.filters.map((f) => [f.fieldname, f.default])), ...props.start });
// values from a link (?only_compared=0) come as text: a tick is 1 or 0, a number a number
for (const f of props.def.filters) {
	if (typeof v[f.fieldname] !== "string") continue;
	if (f.type === "check") v[f.fieldname] = Number(v[f.fieldname]) ? 1 : 0;
	if (f.type === "int") v[f.fieldname] = parseInt(v[f.fieldname], 10) || 0;
	if (f.multi) v[f.fieldname] = [v[f.fieldname]];
}
const preset = ref(props.start._period || props.def.period?.default || "this_month");
const labels = reactive({});
// a select's choices: [value] or [{value, label}]; "" is "All"
const opts = (f) => (f.options || []).map((o) => (typeof o === "object" ? o : { value: o, label: o === "" ? "All" : o }));
const tabs = computed(() => props.def.filters.find((f) => f.type === "select" && f.tabs));
// a filter (or the period) drawn only for some choices of another (when: {fieldname: [values]})
const shownWhen = (x) => Object.entries(x.when || {}).every(([k, vs]) => vs.includes(v[k]));
const others = computed(() => props.def.filters.filter((f) => f !== tabs.value && shownWhen(f)));
// how many filters differ from where the report starts (a phone's Filters button shows it)
const empty = (x) => x === null || x === undefined || x === "" || x === 0 || (Array.isArray(x) && !x.length);
const setCount = computed(() => props.def.filters.filter((f) => shownWhen(f) && !empty(v[f.fieldname]) && v[f.fieldname] !== f.default).length);
// a phone's filters start open when the report can't run without one
const open = ref(props.def.filters.some((f) => f.required && empty(v[f.fieldname])));

// a preset's dates, as the server works them out (rx_ui.api.reports._period)
function range(k) {
	const t = new Date();
	const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
	const day = (n) => new Date(t.getFullYear(), t.getMonth(), t.getDate() + n);
	if (k === "today") return [iso(t), iso(t)];
	if (k === "this_week") return [iso(day(-((t.getDay() + 6) % 7))), iso(t)];
	if (k === "last_month") return [iso(new Date(t.getFullYear(), t.getMonth() - 1, 1)), iso(new Date(t.getFullYear(), t.getMonth(), 0))];
	if (k === "last_30") return [iso(day(-29)), iso(t)];
	if (k === "this_quarter") return [iso(new Date(t.getFullYear(), Math.floor(t.getMonth() / 3) * 3, 1)), iso(t)];
	if (k === "this_year") return [iso(new Date(t.getFullYear(), 0, 1)), iso(t)];
	return [iso(new Date(t.getFullYear(), t.getMonth(), 1)), iso(t)];
}
if (props.def.period && preset.value !== "custom") [v[props.def.period.from], v[props.def.period.to]] = range(preset.value);

function pick(k) {
	preset.value = k;
	if (k !== "custom") [v[props.def.period.from], v[props.def.period.to]] = range(k);
	changed();
}
function set(f, x) {
	v[f] = x;
	changed();
}
function add(f, x) {
	if (!x) return;
	const list = v[f] || [];
	if (!list.includes(x)) v[f] = [...list, x];
	changed();
}
function drop(f, x) {
	v[f] = (v[f] || []).filter((y) => y !== x);
	changed();
}
async function find(f, txt) {
	const got = await api("rx_ui.api.reports.search", { key: props.def.key, fieldname: f.fieldname, txt });
	got.forEach((g) => (labels[g.value] = g.label));
	return got;
}
function changed() {
	emit("change", { ...v, _period: preset.value });
}
defineExpose({ values: () => ({ ...v, _period: preset.value }) });
</script>
