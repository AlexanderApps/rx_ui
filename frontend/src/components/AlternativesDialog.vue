<!-- What can be given instead of an item, here and now (rx_ui.api.stock.alternatives, on
     rx_setup's alternatives engine, as the desk's Alternatives button): stock in one of the
     person's warehouses, the quantity needed, each suggestion's match (same medicine, listed,
     other form, other strength, same class: the last two to confirm), stock, soonest expiry,
     the till price, other branches; Pin puts one on the item's Alternatives list. -->
<template>
	<Dialog v-model:open="open" :title="`Alternatives to ${itemName}`" size="4xl">
		<div class="space-y-3">
			<div class="grid gap-3 sm:grid-cols-2">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Stock in</span>
					<Choice v-model="warehouse" :options="r?.warehouses || []" label="Warehouse" @change="load" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Quantity needed</span>
					<input v-model.number="need" type="number" min="0" step="1" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm tabular-nums" placeholder="Any" @change="load" />
				</label>
			</div>
			<ErrorNote v-if="error" :text="error" />
			<RxLoader v-if="busy && !r" compact />
			<template v-else-if="r">
				<p v-if="!r.rows.length" class="rounded-6 border border-outline-gray-1 px-4 py-6 text-center text-sm text-ink-gray-5">Nothing found. Alternatives come from the item's generic, its Alternatives list and its ATC code: set those on the item.</p>
				<div v-else class="relative overflow-x-auto rounded-6 border border-outline-gray-1">
					<RxLoader cover :show="busy" compact />
					<table class="w-full min-w-[44rem] text-sm">
						<thead class="text-xs text-ink-gray-5">
							<tr class="border-b border-outline-gray-1">
								<th class="px-3 py-2 text-start font-medium">Match</th>
								<th class="px-2 py-2 text-start font-medium">Item</th>
								<th class="px-2 py-2 text-end font-medium">In stock</th>
								<th class="px-2 py-2 text-start font-medium">Expiry</th>
								<th class="px-2 py-2 text-end font-medium">Price</th>
								<th class="px-2 py-2 text-start font-medium">Other branches</th>
								<th class="w-16" />
							</tr>
						</thead>
						<tbody class="divide-y divide-outline-gray-1">
							<tr v-for="a in r.rows" :key="a.item_code">
								<td class="px-3 py-2"><Badge :theme="a.confirm ? 'amber' : a.level <= 2 ? 'green' : 'blue'" :label="`${a.level} · ${a.label}${a.confirm ? ' (confirm)' : ''}`" /></td>
								<td class="max-w-[16rem] px-2 py-2">
									<button type="button" class="block truncate text-start text-ink-gray-9 hover:underline" @click="emit('open', a.item_code)">{{ a.item_name }}</button>
									<div class="text-xs text-ink-gray-5">{{ [a.form, a.picked ? `given instead ${a.picked}× lately` : null].filter(Boolean).join(" · ") }}</div>
								</td>
								<td class="px-2 py-2 text-end tabular-nums" :class="a.enough ? 'text-ink-green-7' : a.qty_here > 0 ? 'text-ink-amber-7' : 'text-ink-gray-5'">{{ a.qty_here > 0 ? `${qty(a.qty_here)} ${a.stock_uom}` : "none" }}</td>
								<td class="px-2 py-2 text-ink-gray-7">{{ a.expiry ? date(a.expiry) : "" }}</td>
								<td class="px-2 py-2 text-end tabular-nums text-ink-gray-8">{{ a.price != null ? money(a.price, r.currency) : "" }}</td>
								<td class="px-2 py-2 text-xs text-ink-gray-6">{{ (a.elsewhere || []).map((e) => `${e.label} ${qty(e.qty)}`).join(", ") }}</td>
								<td class="pe-3 text-end">
									<Badge v-if="a.listed || pinned.has(a.item_code)" theme="gray" label="Listed" />
									<Button v-else-if="r.can_pin" variant="subtle" size="sm" :loading="pinning === a.item_code" @click="pin(a)">Pin</Button>
								</td>
							</tr>
						</tbody>
					</table>
				</div>
				<p v-if="r.rows.length && r.can_pin" class="text-xs text-ink-gray-5">Pin adds it to this item's Alternatives list (shown as a listed alternative from then on).</p>
				<p class="text-xs text-ink-amber-7">{{ r.disclaimer }}</p>
			</template>
		</div>
	</Dialog>
</template>

<script setup>
import { reactive, ref, watch } from "vue";
import { Badge, Button, Dialog, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import RxLoader from "@/components/RxLoader.vue";
import { api, errorText } from "@/api";
import { date, money, qty } from "@/format";

const open = defineModel("open", { type: Boolean, default: false });
const props = defineProps({ itemCode: String, itemName: String });
const emit = defineEmits(["open"]);
const r = ref(null);
const warehouse = ref(null);
const need = ref(null);
const busy = ref(false);
const error = ref("");
const pinning = ref("");
const pinned = reactive(new Set());

watch(open, (o) => {
	if (!o) return;
	r.value = null;
	need.value = null;
	pinned.clear();
	load();
});

async function load() {
	busy.value = true;
	error.value = "";
	try {
		r.value = await api("rx_ui.api.stock.alternatives", { item_code: props.itemCode, warehouse: warehouse.value || null, qty: need.value || 0 });
		warehouse.value = r.value.warehouse;
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}

async function pin(a) {
	pinning.value = a.item_code;
	try {
		await api("rx_setup.ui_api.alternatives.pin", { item_code: props.itemCode, alternative: a.item_code });
		pinned.add(a.item_code);
		toast.success(`${a.item_name} pinned`);
	} catch (e) {
		error.value = errorText(e);
	} finally {
		pinning.value = "";
	}
}
</script>
