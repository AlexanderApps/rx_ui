<!-- A Price Rule of Rx Setup (rx_ui.api.pricing.save_rule): which list it prices, from cost
     (when stock comes in: purchases, transfers in, material receipts, landed costs; where) or
     from another price list, its markup, rounding and how a current price is updated. Rx Setup
     checks it on save. -->
<template>
	<Dialog v-model:open="open" :title="rule ? 'Change price rule' : 'New price rule'" size="lg">
		<div class="space-y-3">
			<div class="grid grid-cols-2 gap-3">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Prices on <span class="text-ink-red-6">*</span></span>
					<Choice v-model="v.price_list" :options="sellingLists" label="Price list" placeholder="Price list" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">From</span>
					<Choice v-model="v.based_on" :options="[{ value: 'Cost', label: 'Cost (when stock comes in)' }, { value: 'Price List', label: 'Another price list' }]" label="Based on" />
				</label>
			</div>
			<template v-if="v.based_on === 'Price List'">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Based on the list <span class="text-ink-red-6">*</span></span>
					<Choice v-model="v.base_price_list" :options="lists.filter((l) => l !== v.price_list)" label="Base price list" placeholder="Price list" />
				</label>
			</template>
			<template v-else>
				<div>
					<span class="mb-1.5 block text-xs font-medium text-ink-gray-6">When stock comes in by</span>
					<div class="flex flex-wrap gap-x-4 gap-y-2">
						<Checkbox v-model="v.on_purchase" size="sm" label="Purchase" />
						<Checkbox v-model="v.on_transfer" size="sm" label="Transfer in" />
						<Checkbox v-model="v.on_material_receipt" size="sm" label="Material receipt" />
						<Checkbox v-model="v.on_landed_cost" size="sm" label="Landed cost" />
					</div>
				</div>
				<div class="grid grid-cols-2 gap-3">
					<label class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Into</span>
						<Choice v-model="v.inbound_to" :options="['Anywhere', 'Branch Warehouse', 'Warehouse', 'Branch'].map((x) => ({ value: x, label: x }))" label="Into" />
					</label>
					<label v-if="v.inbound_to === 'Branch Warehouse'" class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Which branch warehouse</span>
						<Choice v-model="v.warehouse_kind" :options="kinds" label="Branch warehouse" placeholder="e.g. Retail" />
					</label>
					<label v-if="v.inbound_to === 'Warehouse'" class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Warehouse</span>
						<input v-model="v.warehouse" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="Warehouse name" />
					</label>
				</div>
				<label v-if="['Branch', 'Branch Warehouse'].includes(v.inbound_to)" class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Branch{{ v.inbound_to === "Branch Warehouse" ? " (empty: every branch)" : "" }}</span>
					<input v-model="v.branch" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="Branch" />
				</label>
			</template>
			<div class="grid grid-cols-3 gap-3">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Markup (× cost)</span>
					<input v-model.number="v.markup" type="number" step="0.01" min="1" max="10" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm tabular-nums" placeholder="Default" />
					<span v-if="v.markup >= 1" class="mt-0.5 block text-xs text-ink-gray-5">{{ Math.round((1 - 1 / v.markup) * 1000) / 10 }}% gross profit</span>
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Round up to</span>
					<input v-model.number="v.round_to" type="number" step="0.01" min="0" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm tabular-nums" placeholder="Default" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Update</span>
					<Choice v-model="v.update" :options="[{ value: '', label: 'Default' }, 'Max', 'Min', 'Average', 'New'].map((x) => (typeof x === 'string' ? { value: x, label: x } : x))" label="Update" />
				</label>
			</div>
			<div class="flex flex-wrap gap-x-4 gap-y-2">
				<Checkbox v-model="v.exclude_vat" size="sm" label="Without VAT" />
				<Checkbox v-model="v.disabled" size="sm" label="Turned off" />
			</div>
		</div>
		<ErrorNote v-if="error" :text="error" class="mt-3" />
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="open = false">Cancel</Button>
				<Button variant="solid" icon-left="lucide-check" :loading="busy" :disabled="!v.price_list" @click="save">Save rule</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, reactive, ref, watch } from "vue";
import { Button, Checkbox, Dialog, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import { api, errorText } from "@/api";

const open = defineModel("open", { type: Boolean, default: false });
const props = defineProps({ rule: Object, priceLists: { type: Array, default: () => [] }, kinds: { type: Array, default: () => [] } });
const emit = defineEmits(["saved"]);
const error = ref("");
const busy = ref(false);
const blank = { price_list: null, based_on: "Cost", base_price_list: null, inbound_to: "Anywhere", warehouse_kind: null, warehouse: "", branch: "", on_purchase: true, on_transfer: false, on_material_receipt: false, on_landed_cost: true, markup: "", round_to: "", update: "", exclude_vat: false, disabled: false };
const v = reactive({ ...blank });
const lists = computed(() => props.priceLists.filter((l) => l.enabled).map((l) => l.name));
const sellingLists = computed(() => props.priceLists.filter((l) => l.enabled && l.selling).map((l) => l.name));

watch(
	open,
	(o) => {
		if (!o) return;
		error.value = "";
		Object.assign(v, blank, props.rule ? Object.fromEntries(Object.entries(props.rule).map(([k, x]) => [k, ["on_purchase", "on_transfer", "on_material_receipt", "on_landed_cost", "exclude_vat", "disabled"].includes(k) ? !!x : x ?? ""])) : {});
	},
	{ immediate: true },
);

async function save() {
	busy.value = true;
	error.value = "";
	try {
		const vals = { ...v };
		for (const k of ["on_purchase", "on_transfer", "on_material_receipt", "on_landed_cost", "exclude_vat", "disabled"]) vals[k] = vals[k] ? 1 : 0;
		const r = await api("rx_ui.api.pricing.save_rule", { values: vals, idx: props.rule?.idx || null });
		toast.success("Price rule saved");
		open.value = false;
		emit("saved", r);
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}
</script>
