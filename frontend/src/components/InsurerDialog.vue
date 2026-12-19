<!-- Add or change an insurer (rx_ui.api.insurers.save, on rx_setup's Rx Insurer): its price
     list (what it pays per item), co-pay, what the Manager POS asks for. Rx Setup makes its
     customer, receivable account and the POS's other price list. -->
<template>
	<Dialog v-model:open="open" :title="row ? row.insurer_name : 'New insurer'" size="md">
		<div class="space-y-3">
			<label v-if="!row" class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Name <span class="text-ink-red-6">*</span></span>
				<input v-model="v.insurer_name" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="e.g. NHIS, Acacia Health" />
			</label>
			<div class="grid grid-cols-2 gap-3">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Price list <span class="text-ink-red-6">*</span></span>
					<Choice v-model="v.price_list" :options="priceLists" label="Price list" placeholder="What it pays" :searchable="true" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Co-pay per sale ({{ currency }})</span>
					<input v-model.number="v.copay" type="number" inputmode="decimal" min="0" step="0.01" placeholder="None" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-end text-sm tabular-nums" />
				</label>
			</div>
			<p class="text-xs text-ink-gray-5">Items not in the price list aren't covered. Add a list in Pricing → Price lists.</p>
			<div class="rounded-6 border border-outline-gray-1 p-3">
				<span class="mb-2 block text-xs font-medium text-ink-gray-6">The POS asks for</span>
				<div class="grid grid-cols-2 gap-3">
					<label class="block">
						<span class="mb-1 block text-xs text-ink-gray-5">Member number, called <span class="text-ink-red-6">*</span></span>
						<input v-model="v.member_label" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="e.g. NHIS Number" />
					</label>
					<label class="block">
						<span class="mb-1 block text-xs text-ink-gray-5">Claim code, called <span class="text-ink-red-6">*</span></span>
						<input v-model="v.claim_code_label" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="e.g. CCC" />
					</label>
				</div>
				<div class="mt-3 flex flex-wrap gap-x-5 gap-y-2">
					<Checkbox v-model="v.require_claim_code" size="sm" label="Claim code required" />
					<Checkbox v-model="v.require_prescriber" size="sm" label="Prescriber required" />
				</div>
			</div>
			<Checkbox v-if="row" v-model="v.enabled" size="sm" label="Offered at the POS (off: its prices stop applying; nothing is deleted)" />
			<ErrorNote v-if="error" :text="error" />
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="open = false">Cancel</Button>
				<Button variant="solid" icon-left="lucide-check" :loading="busy" :disabled="!ready" @click="save">Save</Button>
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
const props = defineProps({ row: Object, priceLists: { type: Array, default: () => [] }, currency: String });
const emit = defineEmits(["saved"]);
const v = reactive({});
const error = ref("");
const busy = ref(false);

const ready = computed(() => (props.row || (v.insurer_name || "").trim()) && v.price_list && (v.member_label || "").trim() && (v.claim_code_label || "").trim());

watch(open, (o) => {
	if (!o) return;
	error.value = "";
	const r = props.row || {};
	Object.assign(v, {
		insurer_name: "",
		price_list: r.price_list || null,
		copay: r.copay || null,
		member_label: props.row ? r.member_label || "" : "Member Number",
		claim_code_label: props.row ? r.claim_code_label || "" : "Claim Code",
		require_claim_code: props.row ? !!r.require_claim_code : true,
		require_prescriber: !!r.require_prescriber,
		enabled: props.row ? !!r.enabled : true,
	});
});

async function save() {
	busy.value = true;
	error.value = "";
	const values = {
		price_list: v.price_list,
		copay: v.copay || 0,
		member_label: v.member_label.trim(),
		claim_code_label: v.claim_code_label.trim(),
		require_claim_code: v.require_claim_code ? 1 : 0,
		require_prescriber: v.require_prescriber ? 1 : 0,
	};
	if (props.row) values.enabled = v.enabled ? 1 : 0;
	else values.insurer_name = v.insurer_name.trim();
	try {
		const r = await api("rx_ui.api.insurers.save", { values, name: props.row?.name || null });
		toast.success(props.row ? "Saved" : `${r.name} added`);
		open.value = false;
		emit("saved", r);
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}
</script>
