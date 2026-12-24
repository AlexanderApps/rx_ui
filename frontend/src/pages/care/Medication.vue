<!-- /medication/new?patient=… and /medication/<name>: a patient's long-term medicine (Rx Care's
     Rx Chronic Medication): what it's for, the medicine, dose and how often, what a refill
     holds and how many days it lasts, who prescribed it. Saved: its refills (sales of it to
     the patient add them), when the next is due, and Pause / Stop / Restart. -->
<template>
	<PageTop :title="ctx?.name ? ctx.item_name || ctx.name : 'Start a medicine'" :subtitle="ctx?.patient_name || ''" :crumbs="[{ label: 'Patients\' medication', to: '/medication' }]">
		<template v-if="ctx?.desk_url" #actions>
			<a :href="ctx.desk_url"><Button variant="ghost" size="sm" icon="lucide-external-link" label="Open in the desk" /></a>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<LinesSkeleton v-if="!ctx && !error" look="form" :rows="5" />
		<template v-else-if="ctx">
			<section v-if="ctx.name" class="mb-4 flex flex-wrap items-center gap-2 rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3">
				<Badge :theme="{ Active: 'green', Paused: 'amber', Stopped: 'gray' }[ctx.status]" :label="ctx.status" />
				<span v-if="ctx.next_due && ctx.status === 'Active'" class="text-sm text-ink-gray-6">Next refill {{ date(ctx.next_due) }}</span>
				<span v-if="ctx.adherence !== null" class="text-sm text-ink-gray-6">· {{ Math.round(ctx.adherence) }}% of days covered</span>
				<div v-if="ctx.editable" class="ms-auto flex gap-2">
					<Button v-if="ctx.status !== 'Active'" variant="subtle" size="sm" icon-left="lucide-play" :loading="busy === 'Active'" @click="status('Active')">Restart</Button>
					<Button v-if="ctx.status === 'Active'" variant="subtle" size="sm" icon-left="lucide-pause" :loading="busy === 'Paused'" @click="status('Paused')">Pause</Button>
					<Button v-if="ctx.status !== 'Stopped'" variant="subtle" size="sm" icon-left="lucide-square" :loading="busy === 'Stopped'" @click="status('Stopped')">Stop</Button>
				</div>
			</section>

			<div class="grid items-start gap-x-6 gap-y-4 @3xl:grid-cols-2">
				<section class="space-y-3">
					<div v-if="!ctx.name && !ctx.patient">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Patient <span class="text-ink-red-6">*</span></span>
						<LinkInput class="w-full" v-model="patientPick" :search="findPatient" label="Patient" placeholder="Find the patient" />
					</div>
					<div>
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">For (condition) <span class="text-ink-red-6">*</span></span>
						<Choice v-model="v.condition" :options="ctx.conditions" label="Condition" placeholder="e.g. Hypertension" :searchable="true" :disabled="!ctx.editable" />
					</div>
					<div>
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Medicine <span class="text-ink-red-6">*</span></span>
						<LinkInput class="w-full" v-model="v.item" :display="ctx.item_name" :search="findItem" label="Medicine" placeholder="Search the medicine" />
					</div>
					<div class="grid grid-cols-2 gap-3">
						<label class="block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">Dose</span>
							<input v-model="v.dose" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="e.g. 1 tab" />
						</label>
						<label class="block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">How often</span>
							<input v-model="v.frequency" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="e.g. Once daily" />
						</label>
					</div>
				</section>
				<section class="space-y-3">
					<div class="grid grid-cols-2 gap-3">
						<label class="block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">A refill holds</span>
							<input v-model.number="v.qty_per_refill" type="number" inputmode="decimal" min="0" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm tabular-nums" placeholder="e.g. 30 (tabs)" />
						</label>
						<label class="block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">And lasts (days) <span class="text-ink-red-6">*</span></span>
							<input v-model.number="v.days_supply" type="number" inputmode="numeric" min="1" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm tabular-nums" placeholder="30" />
						</label>
					</div>
					<div class="grid grid-cols-2 gap-3">
						<label class="block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">Prescribed by</span>
							<input v-model="v.prescriber" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="Dr …" />
						</label>
						<label class="block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">Started</span>
							<DateField v-model="v.start_date" :max="today" />
						</label>
					</div>
					<label class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Note</span>
						<input v-model="v.note" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="Optional" />
					</label>
				</section>
			</div>

			<section v-if="ctx.refills?.length" class="mt-5">
				<h3 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Refills</h3>
				<ul class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
					<li v-for="(r, i) in ctx.refills" :key="i" class="flex items-center gap-3 px-4 py-2 text-sm">
						<span class="flex-1 text-ink-gray-8">{{ date(r.date) }}</span>
						<span class="tabular-nums text-ink-gray-6">{{ r.qty }} · {{ r.days }} days</span>
						<RouterLink v-if="r.invoice" :to="`/doc/sales-invoice/${encodeURIComponent(r.invoice)}`" class="text-xs text-ink-gray-5 hover:underline">{{ r.invoice }}</RouterLink>
					</li>
				</ul>
			</section>

			<div v-if="ctx.editable" class="mt-5 flex justify-end gap-2 border-t border-outline-gray-1 pt-4">
				<p v-if="why" class="me-auto self-center text-sm text-ink-gray-5">{{ why }}</p>
				<Button variant="solid" size="md" icon-left="lucide-check" :loading="busy === 'save'" :disabled="!!why" @click="save">{{ ctx.name ? "Save changes" : "Start the medicine" }}</Button>
			</div>
		</template>
	</div>
</template>

<script setup>
import { computed, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Badge, Button, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import DateField from "@/components/DateField.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import LinkInput from "@/components/form/LinkInput.vue";
import PageTop from "@/components/PageTop.vue";
import LinesSkeleton from "@/components/skeletons/LinesSkeleton.vue";
import { api, errorText } from "@/api";
import { date } from "@/format";
import { useLeaveGuard } from "@/leave";

const props = defineProps({ name: String });
const route = useRoute();
const router = useRouter();
const today = new Date().toISOString().slice(0, 10);
const ctx = ref(null);
const error = ref("");
const busy = ref("");
const patientPick = ref(null);
const v = reactive({ condition: null, item: null, dose: "", frequency: "", qty_per_refill: "", days_supply: 30, prescriber: "", facility: "", start_date: today, note: "" });
const saved = ref("");
const snap = () => JSON.stringify(v);
const dirty = computed(() => !!ctx.value && snap() !== saved.value);
const why = computed(() => {
	if (!ctx.value || busy.value) return "";
	if (!ctx.value.name && !(ctx.value.patient || patientPick.value)) return "Choose the patient.";
	if (!v.condition) return "Choose what it's for.";
	if (!v.item) return "Choose the medicine.";
	if (!(Number(v.days_supply) > 0)) return "Say how many days a refill lasts.";
	if (ctx.value.name && !dirty.value) return "No changes.";
	return "";
});

const findItem = (t) => api("rx_ui.api.items.search", { kind: "component", txt: t });
async function findPatient(t) {
	const r = await api("rx_ui.api.customers.search", { txt: t });
	return r.filter((c) => !c.walk_in).map((c) => ({ value: c.name, label: c.customer_name, description: c.mobile_no }));
}

function show(c) {
	ctx.value = c;
	Object.assign(v, { condition: null, item: null, dose: "", frequency: "", qty_per_refill: "", days_supply: 30, prescriber: "", facility: "", start_date: today, note: "" }, Object.fromEntries(Object.entries(c.values || {}).filter(([, x]) => x !== null && x !== undefined)));
	saved.value = snap();
}

async function save() {
	busy.value = "save";
	error.value = "";
	try {
		const c = await api("rx_ui.api.care_more.save_medication", { values: { ...v }, patient: ctx.value.patient || patientPick.value, name: ctx.value.name });
		const first = !ctx.value.name;
		show(c);
		toast.success(first ? `${c.item_name} started for ${c.patient_name}` : "Saved");
		if (first) router.replace(`/medication/${encodeURIComponent(c.name)}`);
	} catch (e) {
		error.value = errorText(e);
		window.scrollTo({ top: 0 });
	} finally {
		busy.value = "";
	}
}

async function status(s) {
	busy.value = s;
	error.value = "";
	try {
		show(await api("rx_ui.api.care_more.set_medication_status", { name: ctx.value.name, status: s }));
		toast.success({ Active: "Restarted", Paused: "Paused", Stopped: "Stopped" }[s]);
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = "";
	}
}

useLeaveGuard(() => dirty.value && !busy.value);

watch(
	() => props.name,
	async (n) => {
		if (ctx.value?.name && ctx.value.name === n) return;
		error.value = "";
		try {
			show(await api("rx_ui.api.care_more.medication", n === "new" ? { patient: route.query.patient || null } : { name: n }));
		} catch (e) {
			error.value = errorText(e);
		}
	},
	{ immediate: true },
);
</script>
