<!-- /medication: patients' long-term medication (Rx Care's Rx Chronic Medication), by
     patient: each medicine with its dose and when the next refill is due. Active, paused or
     stopped; search by patient or medicine. Start a medicine for a patient (find them first). -->
<template>
	<PageTop desk="/app/rx-chronic-medication" title="Patients' medication" subtitle="Who takes what long-term" back="/">
		<template #actions>
			<Button variant="solid" size="sm" icon-left="lucide-plus" @click="starting = !starting">Start a medicine</Button>
		</template>
		<template #mobile>
			<Button variant="ghost" size="md" icon="lucide-plus" label="Start a medicine" @click="starting = !starting" />
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<section v-if="starting" class="mb-4 rounded-6 border border-outline-gray-1 bg-surface-base p-4">
			<div class="mb-2 text-sm font-medium text-ink-gray-9">Start a medicine for</div>
			<LinkInput class="w-full" v-model="patient" :search="findPatient" label="Patient" placeholder="Find the patient by name or phone" @update:model-value="(p) => p && router.push({ path: '/medication/new', query: { patient: p } })" />
		</section>

		<StickyBar>
			<div class="mb-3 flex flex-wrap items-center gap-2">
				<label class="flex h-9 min-w-0 flex-1 items-center gap-2 rounded-4 border border-outline-gray-2 bg-surface-base px-3 focus-within:border-outline-gray-4">
					<span class="lucide-search size-4 shrink-0 text-ink-gray-5" />
					<input v-model="txt" type="search" class="min-w-0 flex-1 border-0 bg-transparent p-0 text-base shadow-none focus:ring-0 sm:text-sm" placeholder="Patient or medicine" aria-label="Find" @input="later" />
				</label>
				<div class="flex rounded-4 bg-surface-gray-2 p-0.5 text-sm" role="tablist" aria-label="Which">
					<button v-for="t in ['Active', 'Paused', 'Stopped']" :key="t" role="tab" :aria-selected="status === t" class="rounded-3 px-2.5 py-1" :class="status === t ? 'bg-surface-base text-ink-gray-9 shadow-sm' : 'text-ink-gray-6'" @click="status = t; load()">{{ t }}</button>
				</div>
			</div>
		</StickyBar>

		<ErrorNote v-if="error" :text="error" />
		<ListSkeleton v-else-if="!data" class="mt-2" end="none" />
		<div v-else-if="!data.patients.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-10 text-center text-sm text-ink-gray-5">
			{{ txt ? `Nothing matches “${txt}”.` : `No ${status.toLowerCase()} medication.` }}
		</div>
		<div v-else class="relative grid items-start gap-3 @3xl:grid-cols-2">
			<RxLoader cover :show="loading" compact />
			<article v-for="p in data.patients" :key="p.patient" class="rounded-6 border border-outline-gray-1 bg-surface-base">
				<div class="flex items-center gap-2 px-4 pt-3">
					<RouterLink :to="`/customers/${encodeURIComponent(p.patient)}`" class="min-w-0 flex-1 truncate text-sm font-medium text-ink-gray-9 hover:underline">{{ p.patient_name }}</RouterLink>
					<RouterLink :to="{ path: '/medication/new', query: { patient: p.patient } }" class="text-xs font-medium text-ink-gray-6 hover:text-ink-gray-9">+ Medicine</RouterLink>
				</div>
				<ul class="mt-2 divide-y divide-outline-gray-1 border-t border-outline-gray-1">
					<li v-for="m in p.meds" :key="m.name">
						<RouterLink :to="`/medication/${encodeURIComponent(m.name)}`" class="flex items-center gap-3 px-4 py-2 hover:bg-surface-gray-1">
							<span class="lucide-pill size-4 shrink-0 text-ink-gray-5" />
							<div class="min-w-0 flex-1">
								<div class="truncate text-sm text-ink-gray-8">{{ m.medicine }}</div>
								<div class="truncate text-xs text-ink-gray-5">{{ [m.dose, m.condition].filter(Boolean).join(" · ") }}</div>
							</div>
							<span v-if="m.status === 'Active' && m.days !== null" class="shrink-0 text-xs tabular-nums" :class="m.days < 0 ? 'text-ink-red-7' : m.days <= 3 ? 'text-ink-amber-7' : 'text-ink-gray-5'">{{ due(m.days) }}</span>
						</RouterLink>
					</li>
				</ul>
			</article>
		</div>
	</div>
</template>

<script setup>
import StickyBar from "@/components/StickyBar.vue";
import { ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Button } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import LinkInput from "@/components/form/LinkInput.vue";
import PageTop from "@/components/PageTop.vue";
import RxLoader from "@/components/RxLoader.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { api, errorText } from "@/api";

const route = useRoute();
const router = useRouter();
const data = ref(null);
const error = ref("");
const loading = ref(false);
const txt = ref("");
const status = ref("Active");
const starting = ref(!!route.query.start);
const patient = ref(null);

function due(d) {
	if (d < 0) return `${-d} ${-d === 1 ? "day" : "days"} late`;
	if (d === 0) return "Due today";
	return `Due in ${d} ${d === 1 ? "day" : "days"}`;
}
async function findPatient(t) {
	const r = await api("rx_ui.api.customers.search", { txt: t });
	return r.filter((c) => !c.walk_in).map((c) => ({ value: c.name, label: c.customer_name, description: c.mobile_no || c.customer_group }));
}
let timer = null;
function later() {
	clearTimeout(timer);
	timer = setTimeout(load, 300);
}
async function load() {
	loading.value = true;
	error.value = "";
	try {
		data.value = await api("rx_ui.api.care_more.medication_list", { txt: txt.value, status: status.value });
	} catch (e) {
		error.value = errorText(e);
	} finally {
		loading.value = false;
	}
}
load();
</script>
