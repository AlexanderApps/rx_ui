<!-- Change an item's selling price (rx_ui.api.items): each price on the person's tills'
     lists, per unit. The pricing rule's figure from the last cost is offered where a rule
     prices that list; Keep this price marks it fixed (automatic pricing leaves it alone). -->
<template>
	<Dialog v-model:open="open" :title="`Price: ${d?.item_name || ''}`" size="lg">
		<LinesSkeleton v-if="!d && !error" look="form" :rows="3" :delay="200" />
		<ul v-else-if="d" class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1">
			<li v-for="r in d.rows" :key="r.price_list + r.uom" class="px-4 py-3">
				<div class="flex items-center gap-3">
					<div class="min-w-0 flex-1">
						<div class="text-sm text-ink-gray-9">per {{ r.uom }}</div>
						<div class="truncate text-xs text-ink-gray-5">{{ r.price_list }}{{ r.rate != null ? ` · now ${money(r.rate, r.currency)}` : " · no price yet" }}</div>
					</div>
					<input v-model.number="edit[key(r)]" type="number" inputmode="decimal" min="0" step="0.01" class="h-9 w-28 rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-right text-sm tabular-nums" :aria-label="`New price per ${r.uom} on ${r.price_list}`" />
				</div>
				<button v-if="r.suggest" class="mt-1.5 text-xs text-ink-blue-7 hover:underline" @click="edit[key(r)] = r.suggest.price">
					Use {{ money(r.suggest.price, r.currency) }}: last cost {{ money(r.suggest.cost, r.currency) }} × {{ r.suggest.markup }}{{ r.suggest.vat ? " + VAT" : "" }}
				</button>
				<Checkbox v-if="d.fixed" v-model="fixed[key(r)]" size="sm" class="mt-2" label="Keep this price (automatic pricing leaves it alone)" />
			</li>
		</ul>
		<ErrorNote v-if="error" :text="error" class="mt-3" />
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="open = false">Cancel</Button>
				<Button variant="solid" icon-left="lucide-check" :loading="busy" :disabled="!changes.length" @click="save">Save {{ changes.length > 1 ? `${changes.length} prices` : "" }}</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, reactive, ref, watch } from "vue";
import { Button, Checkbox, Dialog, toast } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import LinesSkeleton from "@/components/skeletons/LinesSkeleton.vue";
import { api, errorText } from "@/api";
import { money } from "@/format";

const open = defineModel("open", { type: Boolean, default: false });
const props = defineProps({ itemCode: String });
const emit = defineEmits(["saved"]);
const d = ref(null);
const error = ref("");
const busy = ref(false);
const edit = reactive({});
const fixed = reactive({});
const key = (r) => `${r.price_list}|${r.uom}`;

const changes = computed(() =>
	(d.value?.rows || []).filter((r) => {
		const v = Number(edit[key(r)]);
		return (v > 0 && Math.abs(v - (r.rate || 0)) > 0.0049) || (v > 0 && !!fixed[key(r)] !== r.fixed);
	}),
);

watch(open, async (o) => {
	if (!o) return;
	d.value = null;
	error.value = "";
	try {
		const got = await api("rx_ui.api.items.price_context", { item_code: props.itemCode });
		for (const r of got.rows) {
			edit[key(r)] = r.rate ?? "";
			fixed[key(r)] = r.fixed;
		}
		d.value = got;
	} catch (e) {
		error.value = errorText(e);
	}
});

async function save() {
	busy.value = true;
	error.value = "";
	try {
		for (const r of changes.value) {
			await api("rx_ui.api.items.set_price", { item_code: props.itemCode, price_list: r.price_list, uom: r.uom, rate: edit[key(r)], fixed: fixed[key(r)] ? 1 : 0 });
		}
		toast.success(changes.value.length > 1 ? "Prices saved" : "Price saved");
		open.value = false;
		emit("saved");
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}
</script>
