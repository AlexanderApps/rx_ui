<!-- Close a till for its cashier (rx_ui.api.shifts.close, POS Next's own closing): what's
     expected by way of payment (opening float + sales + payments in − expenses), what was
     counted, the difference as it's typed. Mounted open; closes itself when done. -->
<template>
	<Dialog v-model:open="open" :title="d ? `Close ${d.till}` : 'Close the till'" size="md">
		<LinesSkeleton v-if="!d && !error" look="rows" :rows="4" :delay="200" />
		<div v-else-if="d" class="space-y-3">
			<p class="text-sm text-ink-gray-6">{{ d.cashier }}'s shift since {{ dateTime(d.since) }}: {{ d.sales }} {{ d.sales === 1 ? "sale" : "sales" }}, {{ money(d.grand_total, d.currency) }}. Count what's in the till and type it below.</p>
			<table class="w-full text-sm">
				<thead>
					<tr class="text-xs text-ink-gray-5">
						<th class="pb-1 text-start font-normal">Payment</th>
						<th class="pb-1 text-end font-normal">Expected</th>
						<th class="pb-1 text-end font-normal">Counted</th>
						<th class="pb-1 text-end font-normal">Difference</th>
					</tr>
				</thead>
				<tbody class="divide-y divide-outline-gray-1">
					<tr v-for="p in d.payments" :key="p.mode">
						<td class="py-1.5 text-ink-gray-8">{{ p.mode }}</td>
						<td class="py-1.5 text-end tabular-nums text-ink-gray-7">{{ money(p.expected, d.currency) }}</td>
						<td class="py-1.5 text-end">
							<input v-model="counted[p.mode]" type="number" inputmode="decimal" min="0" step="0.01" class="h-8 w-28 rounded-4 border border-outline-gray-2 bg-surface-base px-2 text-end text-sm tabular-nums" :aria-label="`Counted ${p.mode}`" :placeholder="String(p.expected)" />
						</td>
						<td class="py-1.5 text-end tabular-nums" :class="diffClass(p)">{{ counted[p.mode] === "" ? "" : signed(diff(p)) }}</td>
					</tr>
				</tbody>
			</table>
			<p v-if="d.held" class="text-sm text-ink-amber-7">{{ d.held }} {{ d.held === 1 ? "sale is" : "sales are" }} held as drafts on this till: closing deletes them, as when the cashier closes.</p>
			<p class="text-xs text-ink-gray-5">Close a till only when its cashier can't: sales still waiting on that till (offline) go in when it next syncs.</p>
		</div>
		<ErrorNote v-if="error" :text="error" class="mt-3" />
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="open = false">Cancel</Button>
				<Button variant="solid" icon-left="lucide-lock" :loading="busy" :disabled="!ready" @click="save">Close the till</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, reactive, ref, watch } from "vue";
import { Button, Dialog, toast } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import LinesSkeleton from "@/components/skeletons/LinesSkeleton.vue";
import { api, errorText } from "@/api";
import { dateTime, money } from "@/format";

const props = defineProps({ openingShift: String });
const emit = defineEmits(["update:open", "closed"]);
const open = ref(true);
const d = ref(null);
const counted = reactive({});
const error = ref("");
const busy = ref(false);

watch(open, (v) => emit("update:open", v));

const diff = (p) => Math.round((Number(counted[p.mode]) - p.expected) * 100) / 100;
const signed = (n) => (n > 0 ? "+" : n < 0 ? "−" : "") + money(Math.abs(n), d.value.currency);
const diffClass = (p) => (counted[p.mode] === "" ? "" : diff(p) < 0 ? "text-ink-red-7" : diff(p) > 0 ? "text-ink-amber-7" : "text-ink-green-7");
const ready = computed(() => d.value && d.value.payments.every((p) => counted[p.mode] !== "" && counted[p.mode] !== null && Number(counted[p.mode]) >= 0) && !busy.value);

(async () => {
	try {
		d.value = await api("rx_ui.api.shifts.close_context", { opening_shift: props.openingShift });
		for (const p of d.value.payments) counted[p.mode] = "";
	} catch (e) {
		error.value = errorText(e);
	}
})();

async function save() {
	busy.value = true;
	error.value = "";
	try {
		const r = await api("rx_ui.api.shifts.close", { opening_shift: props.openingShift, counted: { ...counted } });
		toast.success(`${d.value.till} closed`);
		open.value = false;
		emit("closed", r);
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}
</script>
