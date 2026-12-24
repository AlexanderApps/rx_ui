<!-- A table option of Rx Setup Settings (item groups, units, print documents…), row by row:
     each column drawn by its type (tick, choice, link with search, text, number); columns Rx
     Setup fills itself are shown, not edited. Rows can be added and taken out unless the table
     is a fixed list (only its ticks change). The value: [{name?, column: value}]. -->
<template>
	<div class="overflow-x-auto rounded-6 border border-outline-gray-1">
		<table class="w-full text-sm">
			<thead class="bg-surface-gray-1 text-xs text-ink-gray-6">
				<tr>
					<th v-for="c in field.columns" :key="c.fieldname" class="whitespace-nowrap px-2.5 py-1.5 text-start font-medium">
						{{ c.label }}<span v-if="c.reqd && !c.read_only" class="text-ink-red-6"> *</span>
					</th>
					<th v-if="field.can_add && !disabled" class="w-8" />
				</tr>
			</thead>
			<tbody class="divide-y divide-outline-gray-1">
				<tr v-for="(row, i) in rows" :key="row.name || `new-${i}`" v-show="!filter || matches(row)">
					<td v-for="c in field.columns" :key="c.fieldname" class="px-2.5 py-1" :class="c.type === 'check' ? 'w-16' : ''">
						<span v-if="c.read_only || disabled" class="block py-1 text-ink-gray-8">
							<span v-if="c.type === 'check'" :class="row[c.fieldname] ? 'lucide-check' : 'lucide-minus text-ink-gray-4'" class="size-4" />
							<template v-else>{{ row[c.fieldname] ?? "" }}</template>
						</span>
						<Checkbox v-else-if="c.type === 'check'" :model-value="!!row[c.fieldname]" size="sm" :aria-label="`${c.label}, row ${i + 1}`" @update:model-value="(v) => set(i, c.fieldname, v ? 1 : 0)" />
						<select v-else-if="c.type === 'select'" :value="row[c.fieldname] ?? ''" class="h-8 w-full min-w-[7rem] rounded-4 border border-outline-gray-2 bg-surface-base px-2 text-sm" :aria-label="`${c.label}, row ${i + 1}`" @change="set(i, c.fieldname, $event.target.value)">
							<option v-for="o in c.options" :key="o" :value="o">{{ o || "—" }}</option>
						</select>
						<LinkInput v-else-if="c.type === 'link'" class="min-w-[10rem]" :model-value="row[c.fieldname]" :display="row[c.fieldname]" :search="(txt) => find(c, txt)" :label="`${c.label}, row ${i + 1}`" @update:model-value="(v) => set(i, c.fieldname, v)" />
						<input
							v-else
							:value="row[c.fieldname] ?? ''"
							:inputmode="['int', 'float', 'currency', 'percent'].includes(c.type) ? 'decimal' : undefined"
							class="h-8 w-full min-w-[7rem] rounded-4 border border-outline-gray-2 bg-surface-base px-2 text-sm"
							:aria-label="`${c.label}, row ${i + 1}`"
							@input="set(i, c.fieldname, $event.target.value)"
						/>
					</td>
					<td v-if="field.can_add && !disabled" class="px-1">
						<button type="button" class="grid size-7 place-items-center rounded-4 text-ink-gray-5 hover:bg-surface-gray-2 hover:text-ink-red-7" :aria-label="`Remove row ${i + 1}`" @click="remove(i)"><span class="lucide-x size-4" /></button>
					</td>
				</tr>
				<tr v-if="!rows.length">
					<td :colspan="field.columns.length + 1" class="px-2.5 py-3 text-center text-xs text-ink-gray-5">No rows</td>
				</tr>
			</tbody>
		</table>
	</div>
	<div class="mt-1.5 flex items-center gap-3">
		<button v-if="field.can_add && !disabled" type="button" class="inline-flex items-center gap-1 text-sm font-medium text-ink-gray-7 hover:text-ink-gray-9" @click="add"><span class="lucide-plus size-4" />Add a row</button>
		<input v-if="rows.length > 12" v-model="filter" type="search" class="ms-auto h-7 w-48 rounded-4 border border-outline-gray-2 bg-surface-base px-2 text-xs" placeholder="Find a row" :aria-label="`Find a row in ${field.label}`" />
	</div>
</template>

<script setup>
import { computed, ref } from "vue";
import { Checkbox } from "frappe-ui";
import LinkInput from "@/components/form/LinkInput.vue";
import { api } from "@/api";

const props = defineProps({ field: Object, modelValue: { type: Array, default: () => [] }, section: String, disabled: Boolean });
const emit = defineEmits(["update:modelValue"]);
const rows = computed(() => props.modelValue || []);
const filter = ref("");
const matches = (row) => props.field.columns.some((c) => String(row[c.fieldname] ?? "").toLowerCase().includes(filter.value.toLowerCase()));

function set(i, fieldname, v) {
	emit("update:modelValue", rows.value.map((r, j) => (j === i ? { ...r, [fieldname]: v } : r)));
}
function add() {
	const blank = Object.fromEntries(props.field.columns.map((c) => [c.fieldname, c.type === "check" ? 0 : c.type === "select" ? c.options.find((o) => o) || "" : null]));
	emit("update:modelValue", [...rows.value, blank]);
}
const remove = (i) => emit("update:modelValue", rows.value.filter((_r, j) => j !== i));
const find = (c, txt) => api("rx_ui.api.settings.search_link", { key: props.section, fieldname: props.field.fieldname, column: c.fieldname, txt });
</script>
