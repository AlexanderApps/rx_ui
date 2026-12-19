<!-- Add or change one shelf (rx_ui.api.shelves.save_location, on rx_setup's Rx Shelf Location):
     code, zone, area, walk order, on / off, a note. -->
<template>
	<Dialog v-model:open="open" :title="row ? `Shelf ${row.code}` : 'New shelf'" size="sm">
		<div class="space-y-3">
			<div class="grid grid-cols-2 gap-3">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Code <span class="text-ink-red-6">*</span></span>
					<input v-model="v.code" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm uppercase placeholder:normal-case" placeholder="e.g. A-03-2, Fridge 1" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Walk order</span>
					<input v-model.number="v.walk_order" type="number" min="0" step="1" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-end text-sm tabular-nums" placeholder="Last" />
				</label>
			</div>
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Zone</span>
				<input v-model="v.zone" list="rx-shelf-zones" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="e.g. Front shop, Dispensary, Fridge" />
				<datalist id="rx-shelf-zones"><option v-for="z in zones" :key="z" :value="z" /></datalist>
			</label>
			<label v-if="areas.length" class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Area</span>
				<Choice v-model="v.area" :options="[{ value: '', label: 'None' }, ...areas]" label="Area" />
			</label>
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Note</span>
				<input v-model="v.description" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="Optional" />
			</label>
			<Checkbox v-if="row" v-model="v.active" size="sm" label="In use (off: not offered when placing items)" />
			<p class="text-xs text-ink-gray-5">Counters walk the shelves in walk order; count sheets follow it.</p>
			<ErrorNote v-if="error" :text="error" />
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="open = false">Cancel</Button>
				<Button variant="solid" icon-left="lucide-check" :loading="busy" :disabled="!(v.code || '').trim()" @click="save">Save</Button>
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
const props = defineProps({ row: Object, warehouse: String, zones: { type: Array, default: () => [] }, areas: { type: Array, default: () => [] } });
const emit = defineEmits(["saved"]);
const v = reactive({});
const error = ref("");
const busy = ref(false);

watch(open, (o) => {
	if (!o) return;
	error.value = "";
	const r = props.row || {};
	Object.assign(v, { code: r.code || "", walk_order: r.walk_order || null, zone: r.zone || "", area: r.area || "", description: r.description || "", active: props.row ? !!r.active : true });
});

async function save() {
	busy.value = true;
	error.value = "";
	const values = { code: v.code.trim().toUpperCase(), zone: v.zone, area: v.area || "", description: v.description, walk_order: v.walk_order || 0 };
	if (props.row) values.active = v.active ? 1 : 0;
	else values.warehouse = props.warehouse;
	if (!props.row && !v.walk_order) delete values.walk_order;
	try {
		const r = await api("rx_ui.api.shelves.save_location", { values, name: props.row?.name || null });
		toast.success(`Shelf ${r.code} saved`);
		open.value = false;
		emit("saved", r);
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}
</script>
