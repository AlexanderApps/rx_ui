<!-- Add or change a credit customer (rx_ui.api.credit.save, on rx_setup's Rx Credit Customer):
     an existing customer or a new organization / person, its group, TIN, may buy on account,
     limit and days to pay (blank: the group's). Rx Setup makes or updates the customer. -->
<template>
	<Dialog v-model:open="open" :title="row ? row.customer_name : 'New credit customer'" size="md">
		<div class="space-y-3">
			<template v-if="!row">
				<div class="flex gap-1 rounded-6 bg-surface-gray-2 p-1" role="radiogroup" aria-label="Who">
					<button v-for="k in [['existing', 'A customer we have'], ['new', 'Someone new']]" :key="k[0]" type="button" role="radio" :aria-checked="who === k[0]" class="flex-1 rounded-4 py-1.5 text-sm" :class="who === k[0] ? 'bg-surface-base text-ink-gray-9 shadow-sm' : 'text-ink-gray-6'" @click="who = k[0]">{{ k[1] }}</button>
				</div>
				<div v-if="who === 'existing'">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Customer <span class="text-ink-red-6">*</span></span>
					<LinkInput v-model="v.customer" class="w-full" :display="picked" :search="findCustomer" label="Customer" placeholder="Find the customer" />
				</div>
				<template v-else>
					<label class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Name <span class="text-ink-red-6">*</span></span>
						<input v-model="v.customer_name" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="e.g. Ghana Water Ltd" />
					</label>
					<div class="flex gap-4">
						<label v-for="t in ['Company', 'Individual']" :key="t" class="flex items-center gap-2 text-sm text-ink-gray-8"><input v-model="v.customer_type" type="radio" :value="t" class="text-ink-gray-9" />{{ t === "Company" ? "Organization" : "Person" }}</label>
					</div>
				</template>
			</template>
			<div class="grid grid-cols-2 gap-3">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Group</span>
					<Choice v-model="v.customer_group" :options="[{ value: '', label: row ? 'Unchanged' : 'The default' }, ...groups]" label="Group" :searchable="true" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Tax ID (TIN)</span>
					<input v-model="v.tax_id" maxlength="30" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm uppercase placeholder:normal-case" placeholder="e.g. C0012345678" />
				</label>
			</div>
			<Checkbox v-model="v.allow_credit" size="md" label="May buy on account" />
			<div class="grid grid-cols-2 gap-3" :class="v.allow_credit ? '' : 'opacity-50'">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Credit limit ({{ currency }})</span>
					<input v-model.number="v.credit_limit" type="number" inputmode="decimal" min="0" step="0.01" placeholder="The group's" :disabled="!v.allow_credit" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-end text-sm tabular-nums" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Days to pay</span>
					<input v-model.number="v.payment_days" type="number" inputmode="numeric" min="0" max="365" step="1" placeholder="The group's" :disabled="!v.allow_credit" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-end text-sm tabular-nums" />
				</label>
			</div>
			<Checkbox v-if="row" v-model="v.enabled" size="sm" label="Customer turned on (off: the customer is disabled; nothing is deleted)" />
			<p class="text-xs text-ink-gray-5">Approval counts at the till straight away; Rx Setup brings the customer record up to date a minute later.</p>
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
import LinkInput from "@/components/form/LinkInput.vue";
import { api, errorText } from "@/api";

const open = defineModel("open", { type: Boolean, default: false });
const props = defineProps({ row: Object, groups: { type: Array, default: () => [] }, currency: String });
const emit = defineEmits(["saved"]);
const who = ref("existing");
const picked = ref("");
const v = reactive({});
const error = ref("");
const busy = ref(false);

const ready = computed(() => props.row || (who.value === "existing" ? !!v.customer : !!(v.customer_name || "").trim()));

watch(open, (o) => {
	if (!o) return;
	error.value = "";
	picked.value = "";
	const r = props.row;
	Object.assign(v, {
		customer: null,
		customer_name: "",
		customer_type: "Company",
		customer_group: r?.customer_group || "",
		tax_id: r?.tax_id || "",
		allow_credit: r ? !!r.allow_credit : true,
		credit_limit: r?.credit_limit || null,
		payment_days: r?.payment_days || null,
		enabled: r ? !!r.enabled : true,
	});
});

async function findCustomer(t) {
	const r = await api("rx_ui.api.customers.search", { txt: t });
	return r.filter((c) => !c.walk_in).map((c) => ({ value: c.name, label: c.customer_name, description: c.mobile_no }));
}

async function save() {
	busy.value = true;
	error.value = "";
	const values = {
		customer_group: v.customer_group || "",
		tax_id: (v.tax_id || "").trim().toUpperCase(),
		allow_credit: v.allow_credit ? 1 : 0,
		credit_limit: v.credit_limit || 0,
		payment_days: v.payment_days || 0,
	};
	if (props.row) values.enabled = v.enabled ? 1 : 0;
	else if (who.value === "existing") values.customer = v.customer;
	else Object.assign(values, { customer_name: v.customer_name.trim(), customer_type: v.customer_type });
	if (!props.row && !values.customer_group) delete values.customer_group;
	try {
		const r = await api("rx_ui.api.credit.save", { values, name: props.row?.name || null });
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
