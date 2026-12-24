<!-- A new supplier (rx_ui.api.suppliers.create_supplier): name, a company or a person, phone
     and email (the primary contact), group and tax ID. A name like one already there asks
     first. Saved, their card opens. -->
<template>
	<Dialog v-model:open="open" title="New supplier" size="md">
		<LinesSkeleton v-if="!ctx && !error" look="form" :rows="3" :delay="200" />
		<div v-else-if="ctx" class="space-y-3">
			<div class="grid grid-cols-2 gap-1 rounded-6 bg-surface-gray-2 p-1" role="radiogroup" aria-label="Supplier type">
				<button v-for="t in ['Company', 'Individual']" :key="t" type="button" role="radio" :aria-checked="v.supplier_type === t" class="rounded-4 py-1.5 text-sm" :class="v.supplier_type === t ? 'bg-surface-base text-ink-gray-9 shadow-sm' : 'text-ink-gray-6'" @click="v.supplier_type = t">{{ t === "Company" ? "A company" : "A person" }}</button>
			</div>
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Name <span class="text-ink-red-6">*</span></span>
				<input ref="first" v-model="v.supplier_name" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="e.g. Ernest Chemists Ltd" />
			</label>
			<div class="grid grid-cols-2 gap-3">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Phone</span>
					<input v-model="v.mobile_no" type="tel" inputmode="tel" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="030 000 0000" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Email</span>
					<input v-model="v.email_id" type="email" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="Optional" />
				</label>
			</div>
			<div class="grid grid-cols-2 gap-3">
				<label v-if="ctx.groups.length" class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Group</span>
					<Choice v-model="v.supplier_group" :options="ctx.groups" label="Supplier group" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Tax ID (TIN)</span>
					<input v-model="v.tax_id" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm uppercase" placeholder="Optional" />
				</label>
			</div>
			<div v-if="same" class="rounded-6 border border-outline-amber-2 bg-surface-amber-1 px-3 py-2.5 text-sm text-ink-amber-8">
				Already here:
				<template v-for="(s, i) in same" :key="s.name"><RouterLink :to="`/suppliers/${encodeURIComponent(s.name)}`" class="font-medium underline" @click="open = false">{{ s.supplier_name }}</RouterLink>{{ i < same.length - 1 ? ", " : "" }}</template>.
				The same one? Open it, or add a new one anyway.
			</div>
		</div>
		<ErrorNote v-if="error" :text="error" class="mt-3" />
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="open = false">Cancel</Button>
				<Button variant="solid" icon-left="lucide-plus" :loading="busy" :disabled="!ctx || !v.supplier_name.trim()" @click="save">{{ same ? "Add anyway" : "Add supplier" }}</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { nextTick, reactive, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { Button, Dialog, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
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
const v = reactive({ supplier_type: "Company", supplier_name: "", mobile_no: "", email_id: "", tax_id: "", supplier_group: null });

watch(
	open,
	async (o) => {
		if (!o) return;
		Object.assign(v, { supplier_type: "Company", supplier_name: props.initialName || "", mobile_no: "", email_id: "", tax_id: "" });
		same.value = null;
		error.value = "";
		try {
			ctx.value = ctx.value || (await api("rx_ui.api.suppliers.new_supplier_context"));
			v.supplier_group = ctx.value.group;
			await nextTick();
			first.value?.focus();
		} catch (e) {
			error.value = errorText(e);
		}
	},
	{ immediate: true },
);
watch(() => v.supplier_name, () => (same.value = null));

async function save() {
	busy.value = true;
	error.value = "";
	try {
		const r = await api("rx_ui.api.suppliers.create_supplier", { values: { ...v }, allow_same_name: same.value ? 1 : 0 });
		if (r.same_name) {
			same.value = r.same_name;
			return;
		}
		toast.success(`${r.supplier_name} added`);
		open.value = false;
		router.push(`/suppliers/${encodeURIComponent(r.name)}`);
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}
</script>
