<!-- A new stock count (rx_stock.ui_api.new_session), set up in Draft: the warehouse (and one of
     its areas, where it's counted by area), full / partial / spot, how many items a spot
     check draws, blind (counters don't see the stock) and the date. Made, its page opens to
     list the items (partial) and start counting. -->
<template>
	<Dialog v-model:open="open" title="New stock count" size="md">
		<LinesSkeleton v-if="!ctx && !error" look="form" :rows="4" :delay="200" />
		<div v-else-if="ctx" class="space-y-3">
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Warehouse <span class="text-ink-red-6">*</span></span>
				<Choice v-model="v.warehouse" :options="ctx.warehouses.map((w) => ({ value: w.name, label: w.label, description: w.label !== w.name ? w.name : '' }))" label="Warehouse" placeholder="Choose the warehouse" />
				<span v-if="!ctx.warehouses.length" class="mt-1 block text-xs text-ink-amber-7">No warehouse you can count.</span>
			</label>
			<label v-if="wh?.by_area" class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Area</span>
				<Choice v-model="v.area" :options="[{ value: '', label: 'Every area' }, ...wh.areas]" label="Area" />
			</label>
			<div>
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">What to count</span>
				<div class="grid grid-cols-3 gap-1 rounded-6 bg-surface-gray-2 p-1" role="radiogroup" aria-label="What to count">
					<button v-for="t in TYPES" :key="t.value" type="button" role="radio" :aria-checked="v.count_type === t.value" class="rounded-4 py-1.5 text-sm" :class="v.count_type === t.value ? 'bg-surface-base text-ink-gray-9 shadow-sm' : 'text-ink-gray-6'" @click="v.count_type = t.value">{{ t.label }}</button>
				</div>
				<p class="mt-1 text-xs text-ink-gray-5">{{ TYPES.find((t) => t.value === v.count_type)?.hint }}<template v-if="v.count_type === 'Partial'">: you list them next.</template></p>
			</div>
			<label v-if="v.count_type === 'Spot'" class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">How many items</span>
				<input v-model.number="v.spot_size" type="text" inputmode="numeric" class="h-9 w-28 rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm tabular-nums" aria-label="How many items to spot-check" />
			</label>
			<div class="grid grid-cols-2 gap-3">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Count date</span>
					<DateField v-model="v.posting_date" :max="ctx.today" height="9" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Title</span>
					<input v-model="v.title" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" :placeholder="autoTitle" />
				</label>
			</div>
			<label class="flex items-start gap-2.5 rounded-6 border border-outline-gray-1 px-3 py-2.5">
				<Checkbox v-model="v.blind" size="md" class="mt-0.5" />
				<span class="text-sm">
					<span class="block text-ink-gray-9">Blind count</span>
					<span class="block text-xs text-ink-gray-5">Counters don't see what the system holds, so they count what's on the shelf.</span>
				</span>
			</label>
		</div>
		<ErrorNote v-if="error" :text="error" class="mt-3" />
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="open = false">Cancel</Button>
				<Button variant="solid" icon-left="lucide-check" :loading="busy" :disabled="!ctx || !v.warehouse || (v.count_type === 'Spot' && !(v.spot_size > 0))" @click="save">Set up the count</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, reactive, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { Button, Checkbox, Dialog, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import DateField from "@/components/DateField.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import LinesSkeleton from "@/components/skeletons/LinesSkeleton.vue";
import { api, errorText } from "@/api";
import { TYPES } from "./countStatus";

const open = defineModel("open", { type: Boolean, default: false });
const router = useRouter();
const ctx = ref(null);
const error = ref("");
const busy = ref(false);
const v = reactive({ warehouse: null, area: "", count_type: "Partial", spot_size: 10, blind: true, posting_date: null, title: "" });
const wh = computed(() => ctx.value?.warehouses.find((w) => w.name === v.warehouse));
const autoTitle = computed(() => (wh.value ? `${TYPES.find((t) => t.value === v.count_type)?.value} count, ${wh.value.label}` : "Named for you"));

watch(
	open,
	async (o) => {
		if (!o) return;
		error.value = "";
		try {
			ctx.value = ctx.value || (await api("rx_stock.ui_api.count_warehouses"));
			const d = ctx.value.defaults;
			Object.assign(v, { area: "", count_type: "Partial", spot_size: d.spot_size || 10, blind: !!d.blind, posting_date: ctx.value.today, title: "" });
			if (!v.warehouse && ctx.value.warehouses.length === 1) v.warehouse = ctx.value.warehouses[0].name;
		} catch (e) {
			error.value = errorText(e);
		}
	},
	{ immediate: true },
);
watch(() => v.warehouse, () => (v.area = ""));

async function save() {
	busy.value = true;
	error.value = "";
	try {
		const name = await api("rx_stock.ui_api.new_session", {
			warehouse: v.warehouse,
			count_type: v.count_type,
			title: v.title || null,
			blind: v.blind ? 1 : 0,
			spot_size: v.count_type === "Spot" ? v.spot_size : null,
			area: v.area || null,
			posting_date: v.posting_date,
		});
		toast.success("Count set up");
		open.value = false;
		router.push(`/counts/${encodeURIComponent(name)}`);
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}
</script>
