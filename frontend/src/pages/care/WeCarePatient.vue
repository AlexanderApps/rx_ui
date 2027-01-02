<!-- /wecare/<enrolment>: a patient's WeCare (Rx Care). What's next and why, their short-term
     courses (medicines, last dose, the next check, how each ended), their long-term conditions
     and schedule, consent, and their follow-ups. New follow-up, Add course, Call, Print the
     last plan, Edit, Pause / End / Restart. -->
<template>
	<PageTop :desk="e?.desk || ''" :title="e?.patient_name || 'WeCare'" :subtitle="subtitle" :crumbs="[{ label: 'WeCare', to: '/wecare' }]">
		<template v-if="e?.editable" #actions>
			<a v-if="e.phone" :href="`tel:${e.phone}`"><Button variant="subtle" size="sm" icon-left="lucide-phone">Call</Button></a>
			<RouterLink :to="`/wecare/${encodeURIComponent(e.name)}/edit`"><Button variant="subtle" size="sm" icon-left="lucide-pencil">Edit</Button></RouterLink>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<LinesSkeleton v-if="!e && !error" look="form" :rows="6" />
		<template v-else-if="e">
			<section class="mb-4 rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3">
				<div class="flex flex-wrap items-center gap-2">
					<Badge :theme="{ Active: 'green', Paused: 'amber', Ended: 'gray' }[e.status]" :label="e.status" />
					<Badge v-if="e.course_only" theme="blue" label="Courses only" />
					<Badge v-if="!e.consent" theme="red" label="No consent yet" />
					<Badge v-if="e.confidential" theme="gray" label="Confidential" />
					<span v-if="e.status === 'Active' && e.next_follow_up" class="text-sm" :class="e.days < 0 ? 'text-ink-red-7' : 'text-ink-gray-7'">Next follow-up {{ when(e.days, e.next_follow_up) }}<span v-if="nextFor" class="text-ink-gray-5"> · {{ nextFor }}</span></span>
					<span v-else-if="e.status === 'Ended' && e.end_reason" class="text-sm text-ink-gray-6">{{ e.end_reason }}</span>
				</div>
				<div v-if="e.editable" class="mt-3 flex flex-wrap gap-2">
					<template v-if="e.status === 'Active'">
						<RouterLink :to="followUpHref"><Button variant="solid" size="sm" icon-left="lucide-clipboard-plus">{{ e.draft ? "Finish the follow-up" : "New follow-up" }}</Button></RouterLink>
					</template>
					<RouterLink :to="courseHref"><Button variant="subtle" size="sm" icon-left="lucide-pill">Add course</Button></RouterLink>
					<a v-if="e.print" :href="e.print.plan" target="_blank" rel="noopener"><Button variant="subtle" size="sm" icon-left="lucide-printer">Medication plan</Button></a>
					<div class="ms-auto flex flex-wrap gap-2">
						<Button v-if="e.status !== 'Active'" variant="subtle" size="sm" icon-left="lucide-play" :loading="busy === 'Active'" @click="status('Active')">Restart</Button>
						<Button v-if="e.status === 'Active'" variant="subtle" size="sm" icon-left="lucide-pause" :loading="busy === 'Paused'" @click="status('Paused')">Pause</Button>
						<Button v-if="e.status !== 'Ended'" variant="subtle" size="sm" icon-left="lucide-square" @click="ending = true">End</Button>
					</div>
				</div>
			</section>

			<div class="grid grid-cols-1 items-start gap-x-6 gap-y-5 @3xl:grid-cols-2">
				<section class="min-w-0">
					<h3 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Courses</h3>
					<div v-if="!e.courses.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-5 text-center text-sm text-ink-gray-5">No short-term course. Add one for malaria, typhoid or an infection.</div>
					<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
						<li v-for="c in e.courses" :key="c.name" class="relative px-4 py-3 hover:bg-surface-gray-1" :class="c.open ? '' : 'bg-surface-gray-1'">
							<RouterLink :to="`/wecare/course/${encodeURIComponent(c.name)}`" class="absolute inset-0" :aria-label="`Open the ${c.condition} course`" />
							<div class="flex items-center gap-2">
								<span class="lucide-pill size-4 shrink-0" :class="c.open ? 'text-ink-blue-7' : 'text-ink-gray-4'" />
								<span class="min-w-0 flex-1 truncate text-sm font-medium text-ink-gray-9">{{ c.condition }}</span>
								<Badge :theme="tone[c.status] || 'gray'" :label="c.status === 'Active' ? 'On the course' : c.status" />
							</div>
							<div v-for="(m, i) in c.medicines" :key="i" class="mt-1 truncate ps-6 text-xs text-ink-gray-6">{{ m.medicine }}<span v-if="m.detail" class="text-ink-gray-5"> · {{ m.detail }}</span></div>
							<div class="mt-1.5 ps-6 text-xs text-ink-gray-5">
								<template v-if="c.open">
									Started {{ date(c.start_date) }} · last dose {{ date(c.end_date) }}<span v-if="c.next_check"> · next check <span :class="c.days_to_check < 0 ? 'text-ink-red-7' : ''">{{ date(c.next_check) }}</span></span>
								</template>
								<template v-else>{{ date(c.start_date) }} – {{ date(c.outcome_date) }}</template>
							</div>
						</li>
					</ul>
				</section>

				<section class="min-w-0">
					<div class="mb-2 flex items-center justify-between">
						<h3 class="text-xs font-medium uppercase tracking-wide text-ink-gray-5">Long-term</h3>
						<RouterLink v-if="e.editable && e.conditions.length" :to="`/wecare/${encodeURIComponent(e.name)}/edit`" class="inline-flex items-center gap-1 text-xs font-medium text-ink-gray-6 hover:text-ink-gray-9"><span class="lucide-pencil size-3.5" />Change</RouterLink>
					</div>
					<div class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3 text-sm">
						<div v-if="e.conditions.length" class="flex flex-wrap gap-1.5">
							<span v-for="c in e.conditions" :key="c" class="rounded-full bg-surface-gray-2 px-2 py-0.5 text-xs text-ink-gray-8">{{ c }}</span>
						</div>
						<div v-else class="flex flex-wrap items-center justify-between gap-2">
							<span class="text-ink-gray-5">No long-term condition{{ e.course_only ? ": WeCare ends when the last course closes" : "" }}.</span>
							<RouterLink v-if="e.editable" :to="`/wecare/${encodeURIComponent(e.name)}/edit`"><Button variant="subtle" size="sm" icon-left="lucide-plus">Add a condition</Button></RouterLink>
						</div>
						<dl class="mt-3 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5 text-xs">
							<template v-if="!e.course_only">
								<dt class="text-ink-gray-5">Reviews</dt><dd class="text-ink-gray-8">Every {{ e.follow_up_every }} days<span v-if="e.next_review"> · next {{ date(e.next_review) }}</span></dd>
							</template>
							<dt class="text-ink-gray-5">Last follow-up</dt><dd class="text-ink-gray-8">{{ e.last_follow_up ? date(e.last_follow_up) : "None yet" }}<span v-if="e.last_adherence"> · adherence {{ e.last_adherence }}</span></dd>
							<dt class="text-ink-gray-5">Consent</dt><dd class="text-ink-gray-8">{{ e.consent ? `${e.consent_type || "Yes"}${e.consent_date ? ", " + date(e.consent_date) : ""}` : "Not yet" }}</dd>
							<dt class="text-ink-gray-5">Pharmacist</dt><dd class="text-ink-gray-8">{{ e.pharmacist_name || e.pharmacist || "-" }}<span v-if="e.branch"> · {{ e.branch }}</span></dd>
							<template v-if="e.note"><dt class="text-ink-gray-5">Note</dt><dd class="whitespace-pre-wrap text-ink-gray-8">{{ e.note }}</dd></template>
						</dl>
						<RouterLink :to="`/customers/${encodeURIComponent(e.patient)}`" class="mt-3 inline-block text-xs font-medium text-ink-gray-6 hover:text-ink-gray-9">The patient's card →</RouterLink>
					</div>
				</section>
			</div>

			<section class="mt-5">
				<h3 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Follow-ups</h3>
				<div v-if="!e.follow_ups.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-5 text-center text-sm text-ink-gray-5">No follow-up yet.</div>
				<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
					<li v-for="f in e.follow_ups" :key="f.name" class="flex flex-wrap items-center gap-x-3 gap-y-1 px-4 py-2.5">
						<div class="min-w-0 flex-1">
							<RouterLink :to="followUpPage(f.name)" class="text-sm text-ink-gray-9 hover:underline">{{ date(f.date) }} · {{ f.type }}</RouterLink>
							<div class="truncate text-xs text-ink-gray-5">{{ [f.channel, ...f.courses, f.problems.length ? `${f.problems.length} ${f.problems.length === 1 ? "problem" : "problems"}` : null, f.referral ? "referred" : null].filter(Boolean).join(" · ") }}</div>
						</div>
						<Badge v-if="f.draft" theme="amber" label="Draft" />
						<Badge v-else-if="f.adherence" :theme="{ Good: 'green', Partial: 'amber', Poor: 'red' }[f.adherence] || 'gray'" :label="f.adherence" />
						<a v-if="f.print" :href="f.print" target="_blank" rel="noopener" class="text-ink-gray-5 hover:text-ink-gray-8" aria-label="Print the plan"><span class="lucide-printer size-4" /></a>
					</li>
				</ul>
			</section>
		</template>
	</div>
	<ReasonDialog
		v-if="e"
		v-model:open="ending"
		:title="`End WeCare for ${e.patient_name}`"
		text="They come off the queue. Restart any time; a new course restarts it too."
		action="End WeCare"
		icon="lucide-square"
		placeholder="e.g. moved away, doesn't want follow-up"
		method="rx_ui.api.wecare.set_status"
		:args="{ name: e.name, status: 'Ended' }"
		@done="(r) => { e = r; toast.success('WeCare ended'); }"
	/>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { Badge, Button, toast } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import ReasonDialog from "@/components/ReasonDialog.vue";
import LinesSkeleton from "@/components/skeletons/LinesSkeleton.vue";
import { api, errorText } from "@/api";
import { date } from "@/format";

const props = defineProps({ name: String });
const e = ref(null);
const error = ref("");
const busy = ref("");
const ending = ref(false);
const tone = { Active: "blue", Recovered: "green", Referred: "amber", "Stopped early": "red", "Lost to follow-up": "gray" };

const subtitle = computed(() => (e.value ? ["WeCare", e.value.phone].filter(Boolean).join(" · ") : ""));
const nextFor = computed(() => {
	const d = e.value?.next_follow_up;
	const due = (e.value?.courses || []).filter((c) => c.open && c.next_check === d).map((c) => `${c.condition} course check`);
	return due.length ? due.join(", ") : e.value && !e.value.course_only ? "regular review" : "";
});
function when(days, d) {
	if (days < 0) return `overdue ${-days} ${-days === 1 ? "day" : "days"}`;
	if (days === 0) return "today";
	if (days === 1) return "tomorrow";
	return date(d);
}
const followUpPage = (n) => `/wecare/follow-up/${encodeURIComponent(n)}`;
const followUpHref = computed(() => (e.value?.draft ? followUpPage(e.value.draft) : `/wecare/follow-up/new?enrolment=${encodeURIComponent(e.value?.name || "")}`));
const courseHref = computed(() => `/wecare/course/new?enrolment=${encodeURIComponent(e.value?.name || "")}`);

async function status(s) {
	busy.value = s;
	error.value = "";
	try {
		e.value = await api("rx_ui.api.wecare.set_status", { name: e.value.name, status: s });
		toast.success({ Active: "WeCare restarted", Paused: "WeCare paused" }[s]);
	} catch (err) {
		error.value = errorText(err);
	} finally {
		busy.value = "";
	}
}
async function load() {
	error.value = "";
	try {
		e.value = await api("rx_ui.api.wecare.enrolment", { name: props.name });
	} catch (err) {
		error.value = errorText(err);
	}
}
watch(() => props.name, load, { immediate: true });
</script>
