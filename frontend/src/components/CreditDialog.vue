<!-- Who may buy on account (rx_setup's Rx Credit Customer, through rx_ui.api.customers):
     approve or stop credit for one customer, with an optional limit and days to pay. -->
<template>
	<Dialog v-model:open="open" :title="`Credit for ${label || ''}`" size="sm">
		<LinesSkeleton v-if="!d && !error" look="form" :rows="3" :delay="200" />
		<div v-else-if="d" class="space-y-4">
			<Checkbox v-model="allow" size="md" label="May buy on account" />
			<p v-if="!d.approved_only" class="text-xs text-ink-gray-5">Anyone may buy on account at the moment ("Credit only for approved customers" is off in Rx Setup); this record counts once it's on.</p>
			<div class="grid grid-cols-2 gap-3" :class="allow ? '' : 'opacity-50'">
				<label class="block">
					<span class="mb-1 block text-xs text-ink-gray-5">Credit limit ({{ d.currency }})</span>
					<input v-model.number="limit" type="number" inputmode="decimal" min="0" step="0.01" placeholder="No limit" :disabled="!allow" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-right text-sm tabular-nums" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs text-ink-gray-5">Days to pay</span>
					<input v-model.number="days" type="number" inputmode="numeric" min="0" step="1" placeholder="Group's" :disabled="!allow" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-right text-sm tabular-nums" />
				</label>
			</div>
			<p class="text-xs text-ink-gray-5">Approval counts at the till straight away; the limit and days reach the customer record a minute later.</p>
		</div>
		<ErrorNote v-if="error" :text="error" class="mt-3" />
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="open = false">Cancel</Button>
				<Button variant="solid" icon-left="lucide-check" :loading="busy" :disabled="!d" @click="save">Save</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { ref, watch } from "vue";
import { Button, Checkbox, Dialog, toast } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import LinesSkeleton from "@/components/skeletons/LinesSkeleton.vue";
import { api, errorText } from "@/api";

const open = defineModel("open", { type: Boolean, default: false });
const props = defineProps({ customer: String, label: String });
const emit = defineEmits(["saved"]);
const d = ref(null);
const allow = ref(false);
const limit = ref(null);
const days = ref(null);
const error = ref("");
const busy = ref(false);

watch(open, async (o) => {
	if (!o) return;
	d.value = null;
	error.value = "";
	try {
		d.value = await api("rx_ui.api.customers.credit_context", { customer: props.customer });
		allow.value = d.value.allow;
		limit.value = d.value.credit_limit || null;
		days.value = d.value.payment_days || null;
	} catch (e) {
		error.value = errorText(e);
	}
}, { immediate: true });

async function save() {
	busy.value = true;
	error.value = "";
	try {
		const r = await api("rx_ui.api.customers.set_credit", { customer: props.customer, allow: allow.value ? 1 : 0, credit_limit: limit.value || 0, payment_days: days.value || 0 });
		toast.success(r.allow ? "Approved for credit" : "Credit stopped");
		open.value = false;
		emit("saved", { allow: r.allow, credit_limit: allow.value ? limit.value || 0 : 0 });
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}
</script>
