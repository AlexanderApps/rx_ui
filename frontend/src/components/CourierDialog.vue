<!-- Add or change a courier (rx_ui.api.couriers.save_courier, on rx_delivery's Rx Courier):
     who they are (employee, rider, third party, subcontractor), phone and WhatsApp, how they
     record a run (their driver page, or a handover note by WhatsApp), vehicle, how they're
     paid. rx_delivery keeps their Driver and Vehicle in step. -->
<template>
	<Dialog v-model:open="open" :title="row ? row.courier_name : 'New courier'" size="lg">
		<div class="space-y-3">
			<div class="grid gap-3 sm:grid-cols-2">
				<label v-if="!row" class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Name <span class="text-ink-red-6">*</span></span>
					<input v-model="v.courier_name" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="e.g. Kwame Mensah, Bolt" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Who</span>
					<Choice v-model="v.kind" :options="kinds" label="Kind" />
				</label>
				<label v-if="v.kind === 'Employee'" class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Employee</span>
					<LinkInput v-model="v.employee" class="w-full" :display="labels.employee" :search="(t) => find('employee', t)" label="Employee" placeholder="Find the employee" @update:model-value="(x, l) => (labels.employee = l)" />
				</label>
				<label v-if="['Third party', 'Subcontractor'].includes(v.kind)" class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Company</span>
					<input v-model="v.company_name" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="e.g. Bolt, Yango" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Phone</span>
					<input v-model="v.phone" type="tel" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="e.g. 024 555 1234" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">WhatsApp</span>
					<input v-model="v.whatsapp" type="tel" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="The phone number" />
				</label>
			</div>
			<div class="rounded-6 border border-outline-gray-1 p-3">
				<span class="mb-2 block text-xs font-medium text-ink-gray-6">How they record a run</span>
				<div class="flex gap-1 rounded-4 bg-surface-gray-2 p-0.5 text-sm" role="radiogroup" aria-label="Records">
					<button v-for="r in RECORDS" :key="r.v" type="button" role="radio" :aria-checked="v.records === r.v" class="flex-1 rounded-3 px-2 py-1" :class="v.records === r.v ? 'bg-surface-base text-ink-gray-9 shadow-sm' : 'text-ink-gray-6'" @click="v.records = r.v">{{ r.l }}</button>
				</div>
				<p class="mt-1.5 text-xs text-ink-gray-5">{{ v.records === "Handover note" ? "The run goes to them by WhatsApp; staff record what happened." : "They tick stops off on their phone, signed in (or with a run link)." }}</p>
				<label v-if="v.records !== 'Handover note'" class="mt-2 block">
					<span class="mb-1 block text-xs text-ink-gray-5">Their login (optional: a run link works without one)</span>
					<LinkInput v-model="v.user" class="w-full" :display="labels.user" :search="(t) => find('user', t)" label="User" placeholder="Find the user" @update:model-value="(x, l) => (labels.user = l)" />
				</label>
			</div>
			<div class="grid grid-cols-2 gap-3">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Vehicle</span>
					<Choice v-model="v.vehicle_type" :options="vehicles" label="Vehicle type" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Plate</span>
					<input v-model="v.plate" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm uppercase placeholder:normal-case" placeholder="Optional" />
				</label>
			</div>
			<div class="rounded-6 border border-outline-gray-1 p-3">
				<span class="mb-2 block text-xs font-medium text-ink-gray-6">Pay</span>
				<div class="grid grid-cols-2 gap-3">
					<Choice v-model="v.pay_basis" :options="[{ value: '', label: 'Not per run (e.g. salary)' }, ...payBases]" label="Pay basis" />
					<input v-if="v.pay_basis" v-model.number="v.pay_rate" type="number" min="0" step="0.01" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-end text-sm tabular-nums" :placeholder="v.pay_basis === 'Share of fee' ? '% of the fee' : `${currency} each`" :aria-label="v.pay_basis === 'Share of fee' ? 'Percent of the fee' : 'Rate'" />
				</div>
				<label v-if="v.kind !== 'Employee'" class="mt-3 block">
					<span class="mb-1 block text-xs text-ink-gray-5">Paid as supplier <span v-if="v.pay_basis" class="text-ink-red-6">*</span></span>
					<LinkInput v-model="v.supplier" class="w-full" :display="labels.supplier" :search="(t) => find('supplier', t)" label="Supplier" placeholder="A purchase invoice per period" @update:model-value="(x, l) => (labels.supplier = l)" />
				</label>
				<Checkbox v-if="v.kind !== 'Employee' && v.pay_basis" v-model="v.net_at_cashup" size="sm" class="mt-2" label="Take what they earned from the cash they hand in" />
			</div>
			<Checkbox v-if="row" v-model="v.disabled" size="sm" label="Turned off" />
			<ErrorNote v-if="error" :text="error" />
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="open = false">Cancel</Button>
				<Button variant="solid" icon-left="lucide-check" :loading="busy" :disabled="!row && !(v.courier_name || '').trim()" @click="save">Save</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { reactive, ref, watch } from "vue";
import { Button, Checkbox, Dialog, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import LinkInput from "@/components/form/LinkInput.vue";
import { api, errorText } from "@/api";

const RECORDS = [
	{ v: "Driver page", l: "Driver page" },
	{ v: "Handover note", l: "Handover note" },
];
const DEFAULT_RECORDS = { Employee: "Driver page", "External rider": "Driver page", "Third party": "Handover note", Subcontractor: "Handover note" };
const open = defineModel("open", { type: Boolean, default: false });
const props = defineProps({ row: Object, kinds: Array, vehicles: Array, payBases: Array, currency: String });
const emit = defineEmits(["saved"]);
const v = reactive({});
const labels = reactive({});
const error = ref("");
const busy = ref(false);

watch(open, (o) => {
	if (!o) return;
	error.value = "";
	const r = props.row || {};
	Object.assign(v, {
		courier_name: "",
		kind: r.kind || "External rider",
		employee: r.employee || null,
		supplier: r.supplier || null,
		company_name: r.company_name || "",
		phone: r.phone || "",
		whatsapp: r.whatsapp || "",
		records: r.records || "Driver page",
		user: r.user || null,
		plate: r.plate || "",
		vehicle_type: r.vehicle_type || "Motorbike",
		pay_basis: r.pay_basis || "",
		pay_rate: r.pay_rate || null,
		net_at_cashup: !!r.net_at_cashup,
		disabled: !!r.disabled,
	});
	Object.assign(labels, { employee: r.employee_label || r.employee, supplier: r.supplier_label || r.supplier, user: r.user_label || r.user });
});
watch(() => v.kind, (k, old) => {
	if (old && !props.row) v.records = DEFAULT_RECORDS[k] || "Driver page";
});

const find = (field, txt) => api("rx_ui.api.couriers.search_link", { field, txt });

async function save() {
	busy.value = true;
	error.value = "";
	const values = { ...v, net_at_cashup: v.net_at_cashup ? 1 : 0, disabled: v.disabled ? 1 : 0, pay_rate: v.pay_basis ? v.pay_rate || 0 : 0 };
	if (props.row) delete values.courier_name;
	if (v.kind === "Employee") values.supplier = "";
	if (v.records === "Handover note") values.user = "";
	try {
		const r = await api("rx_ui.api.couriers.save_courier", { values, name: props.row?.name || null });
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
