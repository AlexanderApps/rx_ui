<!-- /refills: patients whose medication is overdue or due this week (Rx Care), most
     overdue first, for the branch they're working at or all their branches. Each patient:
     their medicines with when each is due, and Call / Sell at the till / Vitals / their
     card. -->
<template>
	<PageTop desk="/app/rx-chronic-medication" title="Refills due" :subtitle="subtitle" back="/" />
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<div class="mb-3 flex flex-wrap items-center gap-2">
			<div class="flex rounded-4 bg-surface-gray-2 p-0.5 text-sm" role="tablist" aria-label="Which refills">
				<button
					v-for="t in [{ k: 'all', l: 'Due this week' }, { k: 'overdue', l: 'Overdue' }]"
					:key="t.k"
					role="tab"
					:aria-selected="show === t.k"
					class="rounded-3 px-2.5 py-1"
					:class="show === t.k ? 'bg-surface-base text-ink-gray-9 shadow-sm' : 'text-ink-gray-6'"
					@click="show = t.k"
				>
					{{ t.l }}<span v-if="data && t.k === 'overdue' && data.overdue" class="ms-1.5 rounded-full bg-surface-red-2 px-1.5 text-xs tabular-nums text-ink-red-7">{{ data.overdue }}</span>
				</button>
			</div>
			<div v-if="data?.branches" class="flex rounded-4 bg-surface-gray-2 p-0.5 text-sm" role="tablist" aria-label="Where">
				<button
					v-for="t in [{ k: 'branch', l: b?.branch || 'This branch' }, { k: 'all', l: 'All my branches' }]"
					:key="t.k"
					role="tab"
					:aria-selected="where === t.k"
					class="rounded-3 px-2.5 py-1"
					:class="where === t.k ? 'bg-surface-base text-ink-gray-9 shadow-sm' : 'text-ink-gray-6'"
					@click="where = t.k"
				>{{ t.l }}</button>
			</div>
		</div>

		<ErrorNote v-if="error" :text="error" />
		<ListSkeleton v-else-if="!data" class="mt-2" />
		<div v-else-if="!people.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-10 text-center">
			<div class="mx-auto mb-3 size-12 grid place-items-center rounded-full bg-surface-green-2"><span class="lucide-check size-6 text-ink-green-7" /></div>
			<div class="text-base font-medium text-ink-gray-9">{{ show === "overdue" ? "No refill is overdue" : "No refill due this week" }}</div>
		</div>
		<div v-else class="relative grid items-start gap-3 @3xl:grid-cols-2">
			<RxLoader cover :show="loading" compact />
			<article v-for="p in people" :key="p.patient" class="rounded-6 border border-outline-gray-1 bg-surface-base">
				<div class="flex items-start gap-3 px-4 pt-3">
					<div class="min-w-0 flex-1">
						<RouterLink :to="`/customers/${encodeURIComponent(p.patient)}`" class="block truncate text-sm font-medium text-ink-gray-9 hover:underline">{{ p.patient_name }}</RouterLink>
						<div class="truncate text-xs text-ink-gray-5">{{ [p.phone, where === "all" ? p.branch : null].filter(Boolean).join(" · ") || "No phone number" }}</div>
					</div>
					<Badge :theme="p.worst < 0 ? 'red' : p.worst <= 2 ? 'amber' : 'gray'" :label="due(p.worst)" />
				</div>
				<ul class="mt-2 divide-y divide-outline-gray-1 border-y border-outline-gray-1">
					<li v-for="m in p.meds" :key="m.name" class="flex items-center gap-3 px-4 py-2">
						<span class="lucide-pill size-4 shrink-0 text-ink-gray-5" />
						<div class="min-w-0 flex-1">
							<div class="truncate text-sm text-ink-gray-8">{{ m.medicine }}</div>
							<div class="truncate text-xs text-ink-gray-5">
								{{ [m.dose, m.condition, m.last_brand ? `last: ${m.last_brand}` : null].filter(Boolean).join(" · ") }}
							</div>
						</div>
						<span class="shrink-0 text-xs tabular-nums" :class="m.days < 0 ? 'text-ink-red-7' : 'text-ink-gray-6'">{{ due(m.days) }}</span>
					</li>
				</ul>
				<div class="flex flex-wrap gap-1.5 px-3 py-2.5">
					<a v-if="p.phone" :href="`tel:${p.phone}`"><Button variant="subtle" size="sm" icon-left="lucide-phone">Call</Button></a>
					<a v-if="data.till" :href="`/pos?customer=${encodeURIComponent(p.patient)}`" target="_blank" rel="noopener">
						<Button variant="subtle" size="sm" icon-left="lucide-shopping-cart">Sell at the till</Button>
					</a>
					<RouterLink v-if="data.vitals" :to="`/vitals/${encodeURIComponent(p.patient)}`"><Button variant="subtle" size="sm" icon-left="lucide-activity">Vitals</Button></RouterLink>
				</div>
			</article>
		</div>
	</div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from "vue";
import { Badge, Button } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import RxLoader from "@/components/RxLoader.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { api, errorText } from "@/api";
import { bootNow } from "@/boot";

const b = computed(() => bootNow());
const data = ref(null);
const loading = ref(false);
const error = ref("");
const show = ref("all");
const where = ref("branch");

const people = computed(() => (data.value?.patients || []).filter((p) => show.value === "all" || p.worst < 0));
const subtitle = computed(() => (data.value ? `${data.value.patients.length} ${data.value.patients.length === 1 ? "patient" : "patients"}, ${data.value.overdue} overdue` : "Patients whose medication is due"));

function due(days) {
	if (days < 0) return `Overdue ${-days} ${-days === 1 ? "day" : "days"}`;
	if (days === 0) return "Due today";
	return `Due in ${days} ${days === 1 ? "day" : "days"}`;
}

async function load() {
	loading.value = true;
	error.value = "";
	try {
		data.value = await api("rx_ui.api.care.refills", { scope_: where.value });
	} catch (e) {
		error.value = errorText(e);
	} finally {
		loading.value = false;
	}
}
onMounted(load);
watch(where, load);
</script>
