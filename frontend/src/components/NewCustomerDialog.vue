<!-- A new customer (rx_ui.api.customers.create_customer): name, a person or a company, phone
     and email (ERPNext makes them the primary contact), group, and for a person gender, date
     of birth and allergies (Rx Care). A phone another customer has asks first: it may be
     them. Saved, their card opens. -->
<template>
	<Dialog v-model:open="open" title="New customer" size="md">
		<LinesSkeleton v-if="!ctx && !error" look="form" :rows="3" :delay="200" />
		<div v-else-if="ctx" class="space-y-3">
			<div class="grid grid-cols-2 gap-1 rounded-6 bg-surface-gray-2 p-1" role="radiogroup" aria-label="Customer type">
				<button v-for="t in ['Individual', 'Company']" :key="t" type="button" role="radio" :aria-checked="v.customer_type === t" class="rounded-4 py-1.5 text-sm" :class="v.customer_type === t ? 'bg-surface-base text-ink-gray-9 shadow-sm' : 'text-ink-gray-6'" @click="v.customer_type = t">{{ t === "Individual" ? "A person" : "A company" }}</button>
			</div>
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Name <span class="text-ink-red-6">*</span></span>
				<input ref="first" v-model="v.customer_name" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" :placeholder="v.customer_type === 'Company' ? 'e.g. Ghana Water Ltd' : 'e.g. Ama Mensah'" />
			</label>
			<div class="grid grid-cols-2 gap-3">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Phone</span>
					<input v-model="v.mobile_no" type="tel" inputmode="tel" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="024 000 0000" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Email</span>
					<input v-model="v.email_id" type="email" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="Optional" />
				</label>
			</div>
			<template v-if="v.customer_type === 'Individual'">
				<div class="grid grid-cols-2 gap-3">
					<label v-if="ctx.has.gender && ctx.genders.length" class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Gender</span>
						<Choice v-model="v.gender" :options="ctx.genders" label="Gender" placeholder="—" />
					</label>
					<label v-if="ctx.has.rx_date_of_birth" class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Date of birth</span>
						<DateField v-model="v.rx_date_of_birth" :max="today" />
					</label>
				</div>
				<label v-if="ctx.has.rx_allergies" class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Allergies</span>
					<input v-model="v.rx_allergies" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="e.g. Penicillin (or none known)" />
				</label>
			</template>
			<!-- the address: ERPNext keeps it as the customer's primary (and delivery) address -->
			<div class="grid gap-3 sm:grid-cols-[2fr_1fr]">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Address</span>
					<input v-model="v.address_line1" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="House no., street or landmark (optional)" autocomplete="street-address" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Town or city<span v-if="v.address_line1.trim()" class="text-ink-red-6"> *</span></span>
					<input v-model="v.city" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="e.g. Accra" autocomplete="address-level2" />
				</label>
			</div>
			<label v-if="ctx.groups.length > 1" class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Group</span>
				<Choice v-model="v.customer_group" :options="ctx.groups" label="Customer group" />
			</label>
			<div v-if="same" class="rounded-6 border border-outline-amber-2 bg-surface-amber-1 px-3 py-2.5 text-sm text-ink-amber-8">
				This phone number is already on
				<template v-for="(s, i) in same" :key="s.name"><RouterLink :to="`/customers/${encodeURIComponent(s.name)}`" class="font-medium underline" @click="open = false">{{ s.customer_name }}</RouterLink>{{ i < same.length - 1 ? ", " : "" }}</template>.
				Is it the same person? Open their card, or add them anyway.
			</div>
		</div>
		<ErrorNote v-if="error" :text="error" class="mt-3" />
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="open = false">Cancel</Button>
				<Button variant="solid" icon-left="lucide-user-plus" :loading="busy" :disabled="!ctx || !v.customer_name.trim() || (!!v.address_line1.trim() !== !!v.city.trim())" @click="save">{{ same ? "Add anyway" : "Add customer" }}</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { nextTick, reactive, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { Button, Dialog, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import DateField from "@/components/DateField.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import LinesSkeleton from "@/components/skeletons/LinesSkeleton.vue";
import { api, errorText } from "@/api";

const open = defineModel("open", { type: Boolean, default: false });
const props = defineProps({ initialName: String });
const router = useRouter();
const ctx = ref(null);
const error = ref("");
const busy = ref(false);
const same = ref(null);
const first = ref(null);
const today = new Date().toISOString().slice(0, 10);
const v = reactive({ customer_type: "Individual", customer_name: "", mobile_no: "", email_id: "", gender: null, rx_date_of_birth: null, rx_allergies: "", customer_group: null, address_line1: "", city: "" });

watch(
	open,
	async (o) => {
		if (!o) return;
		Object.assign(v, { customer_type: "Individual", customer_name: props.initialName || "", mobile_no: /^[\d+\s]{7,}$/.test(props.initialName || "") ? props.initialName : "", email_id: "", gender: null, rx_date_of_birth: null, rx_allergies: "", address_line1: "", city: "" });
		if (v.mobile_no) v.customer_name = "";
		same.value = null;
		error.value = "";
		try {
			ctx.value = ctx.value || (await api("rx_ui.api.customers.new_customer_context"));
			v.customer_group = ctx.value.group;
			await nextTick();
			first.value?.focus();
		} catch (e) {
			error.value = errorText(e);
		}
	},
	{ immediate: true },
);
watch(() => v.mobile_no, () => (same.value = null));

async function save() {
	busy.value = true;
	error.value = "";
	try {
		const r = await api("rx_ui.api.customers.create_customer", { values: { ...v }, allow_same_phone: same.value ? 1 : 0 });
		if (r.same_phone) {
			same.value = r.same_phone;
			return;
		}
		toast.success(`${r.customer_name} added`);
		open.value = false;
		router.push(`/customers/${encodeURIComponent(r.name)}`);
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}
</script>
