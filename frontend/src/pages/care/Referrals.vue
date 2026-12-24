<!-- /referrals (and ?patient=… to start one): referrals of patients to a facility or doctor
     (Rx Care's Rx Referral). New: the patient, who to, how urgent, why, and what of their
     record goes with it (readings, tests, notes, medication of the last six months); saved, it
     opens printed with Rx Care's health record. The list: each printable again. -->
<template>
	<PageTop title="Referrals" subtitle="Refer a patient, with their record" back="/">
		<template #actions>
			<Button v-if="!form" variant="solid" size="sm" icon-left="lucide-plus" @click="start()">New referral</Button>
		</template>
		<template #mobile>
			<Button v-if="!form" variant="ghost" size="md" icon="lucide-plus" label="New referral" @click="start()" />
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />

		<section v-if="form" class="mb-5 rounded-6 border border-outline-gray-1 bg-surface-base p-4">
			<RxLoader v-if="!ctx" compact />
			<div v-else class="grid items-start gap-x-6 gap-y-3 @3xl:grid-cols-2">
				<div class="space-y-3">
					<div>
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Patient <span class="text-ink-red-6">*</span></span>
						<LinkInput class="w-full" v-model="f.patient" :display="ctx.patient_name" :search="findPatient" label="Patient" placeholder="Find the patient" />
					</div>
					<label class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Referred to <span class="text-ink-red-6">*</span></span>
						<input v-model="f.referred_to" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="e.g. Ridge Hospital, OPD" />
					</label>
					<div class="flex gap-1 rounded-6 bg-surface-gray-2 p-1" role="radiogroup" aria-label="Urgency">
						<button v-for="u in ['Routine', 'Urgent', 'Emergency']" :key="u" type="button" role="radio" :aria-checked="f.urgency === u" class="flex-1 rounded-4 py-1.5 text-sm" :class="f.urgency === u ? (u === 'Routine' ? 'bg-surface-base text-ink-gray-9 shadow-sm' : 'bg-surface-base text-ink-red-7 shadow-sm') : 'text-ink-gray-6'" @click="f.urgency = u">{{ u }}</button>
					</div>
					<label class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Why</span>
						<textarea v-model="f.reason" rows="3" class="w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 py-2 text-sm" placeholder="e.g. BP above 160/100 on three checks this month" />
					</label>
				</div>
				<div class="space-y-3">
					<div>
						<span class="mb-1.5 block text-xs font-medium text-ink-gray-6">With their readings (last six months)</span>
						<div class="flex flex-wrap gap-x-4 gap-y-2"><Checkbox v-for="mm in ctx.measures" :key="mm.value" :model-value="f.measures.includes(mm.value)" size="sm" :label="mm.label" @update:model-value="(on) => toggle(f.measures, mm.value, on)" /></div>
					</div>
					<div v-if="ctx.tests.length">
						<span class="mb-1.5 block text-xs font-medium text-ink-gray-6">Tests</span>
						<div class="flex flex-wrap gap-x-4 gap-y-2"><Checkbox v-for="t in ctx.tests" :key="t" :model-value="f.tests.includes(t)" size="sm" :label="t" @update:model-value="(on) => toggle(f.tests, t, on)" /></div>
					</div>
					<div class="flex flex-wrap gap-x-4 gap-y-2">
						<Checkbox v-model="f.include_medications" size="sm" label="Their medication" />
						<Checkbox v-model="f.include_notes" size="sm" label="The pharmacist's notes" />
					</div>
				</div>
				<div class="flex justify-end gap-2 border-t border-outline-gray-1 pt-3 @3xl:col-span-2">
					<Button variant="ghost" size="md" @click="form = false">Cancel</Button>
					<Button variant="solid" size="md" icon-left="lucide-printer" :loading="busy" :disabled="!f.patient || !f.referred_to.trim()" @click="save">Refer and print</Button>
				</div>
			</div>
		</section>

		<ListSkeleton v-if="!data && !error" class="mt-2" />
		<template v-else-if="data">
			<div v-if="!data.rows.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">No referrals yet.</div>
			<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<li v-for="r in data.rows" :key="r.name" class="flex items-center gap-3 px-4 py-2.5">
					<div class="min-w-0 flex-1">
						<div class="flex items-center gap-2">
							<RouterLink :to="`/customers/${encodeURIComponent(r.patient)}`" class="truncate text-sm text-ink-gray-9 hover:underline">{{ r.patient_name }}</RouterLink>
							<Badge v-if="r.urgency && r.urgency !== 'Routine'" theme="red" :label="r.urgency" />
						</div>
						<div class="truncate text-xs text-ink-gray-5">{{ [date(r.referral_date), `to ${r.referred_to}`, r.reason].filter(Boolean).join(" · ") }}</div>
					</div>
					<a :href="r.print_url" target="_blank" rel="noopener" class="size-8 grid shrink-0 place-items-center rounded-4 text-ink-gray-5 hover:text-ink-gray-9" :aria-label="`Print ${r.name}`"><span class="lucide-printer size-4" /></a>
				</li>
			</ul>
			<a :href="data.desk_list_url" class="mt-4 inline-flex items-center gap-1.5 text-sm text-ink-gray-6 hover:text-ink-gray-9"><span class="lucide-external-link size-4" />All referrals in the desk</a>
		</template>
	</div>
</template>

<script setup>
import { reactive, ref } from "vue";
import { useRoute } from "vue-router";
import { Badge, Button, Checkbox, toast } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import LinkInput from "@/components/form/LinkInput.vue";
import PageTop from "@/components/PageTop.vue";
import RxLoader from "@/components/RxLoader.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { api, errorText } from "@/api";
import { date } from "@/format";

const route = useRoute();
const data = ref(null);
const ctx = ref(null);
const error = ref("");
const busy = ref(false);
const form = ref(false);
const f = reactive({ patient: null, referred_to: "", urgency: "Routine", reason: "", measures: ["bp"], tests: [], include_medications: true, include_notes: false });

const toggle = (list, x, on) => (on ? list.includes(x) || list.push(x) : list.splice(list.indexOf(x), 1));
async function findPatient(t) {
	const r = await api("rx_ui.api.customers.search", { txt: t });
	return r.filter((c) => !c.walk_in).map((c) => ({ value: c.name, label: c.customer_name, description: c.mobile_no }));
}

async function start(patient = null) {
	form.value = true;
	Object.assign(f, { patient, referred_to: "", urgency: "Routine", reason: "", measures: ["bp"], tests: [], include_medications: true, include_notes: false });
	try {
		ctx.value = await api("rx_ui.api.care_more.referral_context", { patient });
	} catch (e) {
		error.value = errorText(e);
	}
}

async function save() {
	busy.value = true;
	error.value = "";
	const w = window.open("", "_blank"); // opened on the click, so the browser doesn't block it
	try {
		const r = await api("rx_ui.api.care_more.save_referral", { values: { ...f, include_medications: f.include_medications ? 1 : 0, include_notes: f.include_notes ? 1 : 0 } });
		if (w) w.location.href = r.print_url;
		toast.success(`${r.name} saved`);
		form.value = false;
		load();
	} catch (e) {
		w?.close();
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}

async function load() {
	try {
		data.value = await api("rx_ui.api.care_more.referral_list");
	} catch (e) {
		error.value = errorText(e);
	}
}
load();
if (route.query.patient) start(route.query.patient);
</script>
