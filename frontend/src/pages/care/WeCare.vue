<!-- /wecare: WeCare (Rx Care's medication therapy management). Due: follow-ups overdue or due
     this week, most overdue first, each with what it's for (a course check or the regular
     review); Upcoming: later; Suggested: patients who bought a course medicine (Add course /
     Enrol) and patients on several chronic medicines or with low days covered (Enrol).
     Long-term / Courses narrows it; this branch or all of theirs. -->
<template>
	<PageTop :desk="data?.desk?.queue || '/app/query-report/WeCare Queue'" title="WeCare" :subtitle="subtitle" back="/" />
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<PageTabs v-model="show" :tabs="tabs" label="WeCare" />
		<div class="mb-3 flex flex-wrap items-center gap-2">
			<div class="flex rounded-4 bg-surface-gray-2 p-0.5 text-sm" role="tablist" aria-label="Kind">
				<button v-for="t in kinds" :key="t.k" role="tab" :aria-selected="kind === t.k" class="rounded-3 px-2.5 py-1" :class="kind === t.k ? 'bg-surface-base text-ink-gray-9 shadow-sm' : 'text-ink-gray-6'" @click="kind = t.k">{{ t.l }}</button>
			</div>
			<div v-if="data?.branches" class="flex rounded-4 bg-surface-gray-2 p-0.5 text-sm" role="tablist" aria-label="Where">
				<button v-for="t in [{ k: 'branch', l: b?.branch || 'This branch' }, { k: 'all', l: 'All my branches' }]" :key="t.k" role="tab" :aria-selected="where === t.k" class="rounded-3 px-2.5 py-1" :class="where === t.k ? 'bg-surface-base text-ink-gray-9 shadow-sm' : 'text-ink-gray-6'" @click="where = t.k">{{ t.l }}</button>
			</div>
		</div>

		<ErrorNote v-if="error" :text="error" />
		<ListSkeleton v-else-if="!data" class="mt-2" />
		<div v-else-if="!data.rows.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-10 text-center">
			<div class="mx-auto mb-3 grid size-12 place-items-center rounded-full bg-surface-green-2"><span class="lucide-check size-6 text-ink-green-7" /></div>
			<div class="text-base font-medium text-ink-gray-9">{{ empty }}</div>
		</div>
		<ul v-else class="relative divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
			<RxLoader cover :show="loading" compact />
			<template v-if="data.show !== 'Suggested'">
				<li v-for="r in data.rows" :key="r.name" class="flex flex-wrap items-center gap-x-3 gap-y-2 px-4 py-3">
					<span class="size-4 shrink-0" :class="r.kind === 'Courses' ? 'lucide-pill text-ink-blue-7' : 'lucide-heart-handshake text-ink-gray-5'" />
					<div class="min-w-0 flex-1">
						<RouterLink :to="open(r)" class="block truncate text-sm font-medium text-ink-gray-9 hover:underline">{{ r.patient_name }}</RouterLink>
						<div class="truncate text-xs text-ink-gray-5">{{ [r.for, r.phone, where === "all" ? r.branch : null].filter(Boolean).join(" · ") }}</div>
					</div>
					<div class="flex shrink-0 items-center gap-1.5">
						<Badge v-if="r.no_consent" theme="red" label="No consent" />
						<Badge v-if="r.last_adherence" :theme="{ Good: 'green', Partial: 'amber', Poor: 'red' }[r.last_adherence] || 'gray'" :label="r.last_adherence" />
						<Badge :theme="r.days < 0 ? 'red' : r.days === 0 ? 'amber' : 'gray'" :label="due(r.days)" />
					</div>
					<div class="flex w-full flex-wrap gap-1.5 @xl:w-auto">
						<a v-if="r.phone" :href="`tel:${r.phone}`"><Button variant="subtle" size="sm" icon-left="lucide-phone">Call</Button></a>
						<RouterLink :to="`/wecare/follow-up/new?enrolment=${encodeURIComponent(r.name)}`"><Button variant="subtle" size="sm" icon-left="lucide-clipboard-plus">Follow up</Button></RouterLink>
					</div>
				</li>
			</template>
			<template v-else>
				<li v-for="r in data.rows" :key="`${r.patient}|${r.invoice || ''}`" class="flex flex-wrap items-center gap-x-3 gap-y-2 px-4 py-3">
					<span class="size-4 shrink-0" :class="r.course ? 'lucide-pill text-ink-blue-7' : 'lucide-user-plus text-ink-gray-5'" />
					<div class="min-w-0 flex-1">
						<RouterLink :to="`/customers/${encodeURIComponent(r.patient)}`" class="block truncate text-sm font-medium text-ink-gray-9 hover:underline">{{ r.patient_name }}</RouterLink>
						<div class="truncate text-xs text-ink-gray-5">{{ [r.reason, r.phone, where === "all" ? r.branch : null].filter(Boolean).join(" · ") }}</div>
					</div>
					<div class="flex flex-wrap gap-1.5">
						<a v-if="r.phone" :href="`tel:${r.phone}`"><Button variant="subtle" size="sm" icon-left="lucide-phone">Call</Button></a>
						<a :href="enrol(r)"><Button variant="subtle" size="sm" :icon-left="r.course ? 'lucide-pill' : 'lucide-user-plus'">{{ r.course && r.enrolment ? "Add course" : "Enrol" }}</Button></a>
					</div>
				</li>
			</template>
		</ul>
	</div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from "vue";
import { Badge, Button } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTabs from "@/components/PageTabs.vue";
import PageTop from "@/components/PageTop.vue";
import RxLoader from "@/components/RxLoader.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { api, errorText } from "@/api";
import { bootNow } from "@/boot";

const b = computed(() => bootNow());
const data = ref(null);
const loading = ref(false);
const error = ref("");
const show = ref("Due");
const kind = ref("");
const where = ref("branch");
const kinds = [{ k: "", l: "All" }, { k: "Long-term", l: "Long-term" }, { k: "Courses", l: "Courses" }];

const tabs = computed(() => {
	const c = data.value?.counts || {};
	return [
		{ k: "Due", l: "Due", n: c.Due, tone: data.value?.overdue ? "bg-surface-red-2 text-ink-red-7" : undefined },
		{ k: "Upcoming", l: "Upcoming", n: c.Upcoming },
		{ k: "Suggested", l: "Suggested", n: c.Suggested },
	];
});
const subtitle = computed(() => {
	if (!data.value || data.value.show === "Suggested") return "Follow patients up on their medicines";
	const n = data.value.rows.length;
	return `${n} ${n === 1 ? "patient" : "patients"}${data.value.overdue ? `, ${data.value.overdue} overdue` : ""}`;
});
const empty = computed(() => ({ Due: "No follow-up due this week", Upcoming: "Nothing later on", Suggested: "No one to suggest" })[show.value]);

function due(d) {
	if (d < 0) return `Overdue ${-d} ${-d === 1 ? "day" : "days"}`;
	if (d === 0) return "Today";
	return `In ${d} ${d === 1 ? "day" : "days"}`;
}
const open = (r) => `/wecare/${encodeURIComponent(r.name)}`;
// Add course: the course form comes in a later step (the desk meanwhile)
const enrol = (r) =>
	r.course && r.enrolment
		? `/app/rx-wecare-course/new?enrolment=${encodeURIComponent(r.enrolment)}`
		: `/rx/wecare/new?patient=${encodeURIComponent(r.patient)}${r.invoice ? `&invoice=${encodeURIComponent(r.invoice)}` : ""}`;

async function load() {
	loading.value = true;
	error.value = "";
	try {
		data.value = await api("rx_ui.api.wecare.queue", { show: show.value, kind: kind.value || null, scope_: where.value });
	} catch (e) {
		error.value = errorText(e);
	} finally {
		loading.value = false;
	}
}
onMounted(load);
watch([show, kind, where], load);
</script>
