<!-- Logistic areas of a warehouse (rx_ui.api.shelves): change one (type, slots, what it
     accepts, picked from, fill order, on / off), or add areas, which turns areas on for a
     warehouse that has none (rx_setup.logistic_areas.enable), after showing what will happen. -->
<template>
	<Dialog v-model:open="open" :title="row ? row.area_name : uses ? 'Add areas' : 'Turn on areas'" :size="row ? 'lg' : '2xl'">
		<div v-if="row" class="space-y-3">
			<div class="grid grid-cols-2 gap-3">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Type</span>
					<Choice v-model="v.area_type" :options="types" label="Type" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Accepts</span>
					<Choice v-model="v.accepts" :options="accepts" label="Accepts" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Slots</span>
					<input v-model.number="v.slots" type="number" min="0" step="1" placeholder="No limit" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-end text-sm tabular-nums" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Fill order</span>
					<input v-model.number="v.area_order" type="number" min="0" step="1" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-end text-sm tabular-nums" />
				</label>
			</div>
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Note</span>
				<input v-model="v.description" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="Optional" />
			</label>
			<div class="flex flex-wrap gap-x-5 gap-y-2">
				<Checkbox v-model="v.pickable" size="sm" :disabled="['Quarantine', 'Receiving'].includes(v.area_type)" label="Stock may be picked from here" />
				<Checkbox v-model="v.disabled" size="sm" label="Turned off" />
			</div>
			<p class="text-xs text-ink-gray-5">Slots: pallet or shelf-bay positions (0: no limit). Lower fill order fills first. Quarantine and Receiving are never picked from.</p>
		</div>
		<div v-else class="space-y-3">
			<p v-if="!uses" class="text-sm text-ink-gray-7">The warehouse stays one warehouse; every stock line in it also records its area, so receipts are put away and picks taken by area. Stock already here keeps no area until it's moved or counted into one.</p>
			<div class="hidden grid-cols-[minmax(8rem,1fr)_8.5rem_5.5rem_9.5rem_2rem] gap-2 text-xs font-medium text-ink-gray-5 sm:grid">
				<span>Area</span><span>Type</span><span class="text-end">Slots</span><span>Accepts</span><span />
			</div>
			<div v-for="(r, i) in rows" :key="r._k" class="grid grid-cols-2 gap-2 sm:grid-cols-[minmax(8rem,1fr)_8.5rem_5.5rem_9.5rem_2rem]">
				<input v-model="r.area_name" class="col-span-2 h-9 rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm sm:col-span-1" placeholder="e.g. Cold Room, Bay 1" :aria-label="`Area ${i + 1}`" />
				<Choice v-model="r.area_type" :options="types" label="Type" />
				<input v-model.number="r.slots" type="number" min="0" step="1" placeholder="No limit" class="h-9 rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-end text-sm tabular-nums" :aria-label="`Slots of ${r.area_name || 'area'}`" />
				<Choice v-model="r.accepts" :options="accepts" label="Accepts" />
				<Button variant="ghost" size="sm" icon="lucide-x" :label="`Remove ${r.area_name || 'row'}`" @click="rows.splice(i, 1)" />
			</div>
			<Button variant="subtle" size="sm" icon-left="lucide-plus" @click="add">Add a row</Button>
			<div v-if="steps" class="rounded-6 bg-surface-gray-1 px-3 py-2.5">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">What will happen</span>
				<ul class="list-disc space-y-0.5 ps-5 text-sm text-ink-gray-8"><li v-for="s in steps" :key="s">{{ s }}</li></ul>
			</div>
		</div>
		<ErrorNote v-if="error" :text="error" class="mt-3" />
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="open = false">Cancel</Button>
				<Button v-if="row" variant="solid" icon-left="lucide-check" :loading="busy" @click="saveArea">Save</Button>
				<Button v-else-if="!steps" variant="solid" :loading="busy" :disabled="!rows.some((r) => (r.area_name || '').trim())" @click="go(1)">Next</Button>
				<Button v-else variant="solid" icon-left="lucide-check" :loading="busy" @click="go(0)">{{ uses ? "Add areas" : "Turn on areas" }}</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { reactive, ref, watch } from "vue";
import { Button, Checkbox, Dialog, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import { api, errorText } from "@/api";

const open = defineModel("open", { type: Boolean, default: false });
const props = defineProps({ row: Object, warehouse: String, uses: Boolean, types: { type: Array, default: () => [] }, accepts: { type: Array, default: () => [] } });
const emit = defineEmits(["saved"]);
const v = reactive({});
const rows = ref([]);
const steps = ref(null);
const error = ref("");
const busy = ref(false);
let k = 0;

const add = () => rows.value.push({ area_name: "", area_type: "General", slots: null, accepts: "Any", _k: ++k });

watch(open, (o) => {
	if (!o) return;
	error.value = "";
	steps.value = null;
	const r = props.row;
	if (r) Object.assign(v, { area_type: r.area_type, accepts: r.accepts, slots: r.slots || null, area_order: r.area_order, description: r.description || "", pickable: !!r.pickable, disabled: !!r.disabled });
	else {
		rows.value = [];
		add();
	}
});
watch(rows, () => (steps.value = null), { deep: true });

async function saveArea() {
	busy.value = true;
	error.value = "";
	try {
		await api("rx_ui.api.shelves.save_area", { name: props.row.name, values: { ...v, slots: v.slots || 0, area_order: v.area_order || 0, pickable: v.pickable ? 1 : 0, disabled: v.disabled ? 1 : 0 } });
		toast.success(`${props.row.area_name} saved`);
		open.value = false;
		emit("saved");
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}

async function go(preview) {
	busy.value = true;
	error.value = "";
	try {
		const r = await api("rx_ui.api.shelves.turn_on_areas", { warehouse: props.warehouse, rows: rows.value.map(({ _k, ...x }) => x), preview });
		if (preview) {
			steps.value = r.steps;
			return;
		}
		toast.success(`${(r.made || []).length} area${(r.made || []).length === 1 ? "" : "s"} added`);
		open.value = false;
		emit("saved");
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}
</script>
