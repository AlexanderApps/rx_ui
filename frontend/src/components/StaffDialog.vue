<!-- Add or change a staff member (rx_ui.api.staff.save, on rx_setup's Rx Staff): name, email
     (how they sign in), mobile, role and other roles, branches (the first is their default),
     credit sales, vitals, sales team, and optionally an ERPNext Employee (gender, date of birth,
     joining date). Rx Setup makes their login, access and employee record. Turn off / on and
     the first sign-in link sit at the bottom. -->
<template>
	<Dialog v-model:open="open" :title="row ? row.full_name : 'New staff member'" size="lg">
		<div class="space-y-3">
			<div class="grid gap-3 sm:grid-cols-2">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Full name <span class="text-ink-red-6">*</span></span>
					<input v-model="v.full_name" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="e.g. Ekow Mensah" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Email <span v-if="!row" class="text-ink-red-6">*</span></span>
					<input v-if="!row" v-model="v.email" type="email" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="They sign in with it" />
					<div v-else class="flex h-9 items-center truncate text-sm text-ink-gray-7">{{ row.email }}</div>
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Mobile</span>
					<input v-model="v.mobile" type="tel" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="e.g. 024 555 1234" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Role <span class="text-ink-red-6">*</span></span>
					<Choice v-model="v.role" :options="templates" label="Role" placeholder="Their main role" />
				</label>
			</div>
			<div>
				<span class="mb-1.5 block text-xs font-medium text-ink-gray-6">Also covers</span>
				<div class="flex flex-wrap gap-x-4 gap-y-2">
					<Checkbox v-for="t in templates.filter((x) => x.value !== v.role)" :key="t.value" :model-value="v.additional_roles.includes(t.value)" size="sm" :label="t.label" @update:model-value="(on) => tick(v.additional_roles, t.value, on)" />
				</div>
			</div>
			<div class="rounded-6 border border-outline-gray-1 p-3">
				<div class="mb-2 flex items-center justify-between gap-2">
					<span class="text-xs font-medium text-ink-gray-6">Branches <span v-if="needsBranch && !v.all_branches" class="text-ink-red-6">*</span></span>
					<Checkbox v-if="allOk" v-model="v.all_branches" size="sm" label="All branches" />
				</div>
				<div v-if="!v.all_branches" class="flex flex-wrap gap-x-4 gap-y-2">
					<Checkbox v-for="b in branches" :key="b" :model-value="v.branches.includes(b)" size="sm" :label="b + (v.branches[0] === b && v.branches.length > 1 ? ' (default)' : '')" @update:model-value="(on) => tick(v.branches, b, on)" />
				</div>
				<p v-if="!v.all_branches && v.branches.length > 1" class="mt-2 text-xs text-ink-gray-5">The first ticked is their default branch.</p>
			</div>
			<div class="flex flex-wrap gap-x-5 gap-y-2">
				<Checkbox v-model="v.credit_sales" size="sm" label="May sell on account" />
				<Checkbox v-model="v.vitals" size="sm" label="May record vitals and tests" />
				<Checkbox v-model="v.sales_team" size="sm" label="In the sales team" />
			</div>
			<div v-if="v.sales_team" class="grid grid-cols-2 gap-3">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Sales team of</span>
					<Choice v-model="v.home_branch" :options="[{ value: '', label: 'Their first branch' }, ...(v.all_branches ? branches : v.branches)]" label="Home branch" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Commission (%)</span>
					<input v-model.number="v.commission_rate" type="number" min="0" max="100" step="0.1" placeholder="None" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-end text-sm tabular-nums" />
				</label>
			</div>
			<div class="rounded-6 border border-outline-gray-1 p-3">
				<div v-if="row?.employee" class="flex items-center gap-2 text-sm">
					<span class="lucide-id-card size-4 text-ink-gray-5" />
					<span class="text-ink-gray-7">Employee</span>
					<a :href="`/app/employee/${encodeURIComponent(row.employee)}`" class="font-medium text-ink-gray-9 underline-offset-2 hover:underline">{{ row.employee }}</a>
				</div>
				<template v-else>
					<Checkbox v-model="v.create_employee" size="sm" label="Also make an employee record" />
					<p class="mt-1 text-xs text-ink-gray-5">An ERPNext Employee linked to their login, for HR and payroll.</p>
					<div v-if="v.create_employee" class="mt-3 grid gap-3 sm:grid-cols-3">
						<label class="block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">Gender <span class="text-ink-red-6">*</span></span>
							<Choice v-model="v.gender" :options="genders.map((g) => ({ value: g, label: g }))" label="Gender" placeholder="Choose" />
						</label>
						<div>
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">Date of birth <span class="text-ink-red-6">*</span></span>
							<DateField v-model="v.date_of_birth" :max="today" />
						</div>
						<div>
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">Joined <span class="text-ink-red-6">*</span></span>
							<DateField v-model="v.date_of_joining" />
						</div>
					</div>
				</template>
			</div>
			<p class="text-xs text-ink-gray-5">Rx Setup makes or updates their login, roles, branch access and tills a minute after saving.<template v-if="!row"> Then send them their first sign-in link from the list.</template></p>
			<div v-if="row" class="flex flex-wrap items-center gap-2 border-t border-outline-gray-1 pt-3">
				<Button v-if="row.ready && !row.signed_in && row.enabled" variant="subtle" size="sm" icon-left="lucide-link" @click="emit('link', row)">First sign-in link</Button>
				<Button variant="subtle" size="sm" :theme="row.enabled ? 'red' : 'gray'" :icon-left="row.enabled ? 'lucide-user-x' : 'lucide-user-check'" :loading="busy === 'toggle'" @click="toggle">{{ row.enabled ? "Turn off" : "Turn back on" }}</Button>
				<a :href="`/app/rx-staff/${encodeURIComponent(row.name)}`" class="ms-auto inline-flex items-center gap-1 text-xs text-ink-gray-5 hover:text-ink-gray-8"><span class="lucide-external-link size-3.5" />More in the desk</a>
			</div>
			<ErrorNote v-if="error" :text="error" />
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="open = false">Cancel</Button>
				<Button variant="solid" icon-left="lucide-check" :loading="busy === 'save'" :disabled="!ready" @click="save">Save</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, reactive, ref, watch } from "vue";
import { Button, Checkbox, Dialog, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import DateField from "@/components/DateField.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import { api, errorText } from "@/api";
import { confirmAction } from "@/leave";

const open = defineModel("open", { type: Boolean, default: false });
const props = defineProps({ row: Object, templates: { type: Array, default: () => [] }, branches: { type: Array, default: () => [] }, allOk: Boolean, genders: { type: Array, default: () => [] } });
const today = new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
const emit = defineEmits(["saved", "link"]);
const v = reactive({ additional_roles: [], branches: [] });
const error = ref("");
const busy = ref("");

const tick = (list, x, on) => (on ? list.includes(x) || list.push(x) : list.splice(list.indexOf(x), 1));
const needsBranch = computed(() => !!props.templates.find((t) => t.value === v.role)?.needs_branch);
const employeeReady = computed(() => !v.create_employee || props.row?.employee || (v.gender && v.date_of_birth && v.date_of_joining));
const ready = computed(() => (v.full_name || "").trim() && v.role && (props.row || /.+@.+\..+/.test((v.email || "").trim())) && (!needsBranch.value || v.all_branches || v.branches.length) && employeeReady.value);

watch(open, (o) => {
	if (!o) return;
	error.value = "";
	const r = props.row || {};
	Object.assign(v, {
		email: "",
		full_name: r.full_name || "",
		mobile: r.mobile || "",
		role: r.role || null,
		additional_roles: [...(r.additional_roles || [])],
		all_branches: !!r.all_branches,
		branches: [...(r.branches || (props.branches.length === 1 ? props.branches : []))],
		credit_sales: !!r.credit_sales,
		vitals: !!r.vitals,
		sales_team: !!r.sales_team,
		home_branch: r.home_branch || "",
		commission_rate: r.commission_rate || null,
		create_employee: !!r.create_employee,
		gender: r.gender || null,
		date_of_birth: r.date_of_birth || null,
		date_of_joining: r.date_of_joining || (props.row ? null : today),
	});
});

async function save() {
	busy.value = "save";
	error.value = "";
	const values = {
		full_name: v.full_name.trim(),
		mobile: v.mobile,
		role: v.role,
		additional_roles: v.additional_roles.filter((t) => t !== v.role),
		all_branches: v.all_branches ? 1 : 0,
		branches: v.all_branches ? [] : v.branches,
		credit_sales: v.credit_sales ? 1 : 0,
		vitals: v.vitals ? 1 : 0,
		sales_team: v.sales_team ? 1 : 0,
		home_branch: v.sales_team ? v.home_branch || "" : "",
		commission_rate: v.sales_team ? v.commission_rate || 0 : 0,
	};
	if (!props.row?.employee) {
		values.create_employee = v.create_employee ? 1 : 0;
		if (v.create_employee) Object.assign(values, { gender: v.gender || "", date_of_birth: v.date_of_birth || "", date_of_joining: v.date_of_joining || "" });
	}
	if (!props.row) values.email = v.email.trim().toLowerCase();
	try {
		const r = await api("rx_ui.api.staff.save", { values, name: props.row?.name || null });
		toast.success(props.row ? "Saved" : `${values.full_name} added`);
		open.value = false;
		emit("saved", r);
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = "";
	}
}

async function toggle() {
	const off = !!props.row.enabled;
	if (off && !(await confirmAction(`Turn off ${props.row.full_name}?`, "They can't sign in any more and lose their branch access. Nothing is deleted; you can turn them back on.", "Turn off"))) return;
	busy.value = "toggle";
	error.value = "";
	try {
		await api("rx_ui.api.staff.set_enabled", { name: props.row.name, enabled: off ? 0 : 1 });
		toast.success(off ? `${props.row.full_name} turned off` : `${props.row.full_name} turned back on`);
		open.value = false;
		emit("saved");
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = "";
	}
}
</script>
