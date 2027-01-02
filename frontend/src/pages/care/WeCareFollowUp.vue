<!-- /wecare/follow-up/new?enrolment=… and /wecare/follow-up/<name>: a WeCare follow-up (Rx
     Care), at the counter or on the phone. Opens filled in: the patient's medicines (taking
     each?), their open courses (finished?, doses missed, symptoms: what happens to each), the
     doses missed and adherence (suggested), problems, interventions (pending ones carried
     over), the plan and the next review. Save a draft or Submit; then Print, Report ADR (the
     /rx/adr form, filled in) and Refer. -->
<template>
	<PageTop :desk="f?.desk || ''" :title="f ? (f.name ? v.follow_up_type || 'Follow-up' : 'New follow-up') : 'Follow-up'" :subtitle="subtitle" :crumbs="crumbs">
		<template v-if="f?.editable" #actions>
			<Button variant="subtle" size="sm" icon-left="lucide-save" :loading="busy === 'draft'" :disabled="!!busy" @click="save(0)">Save draft</Button>
			<Button variant="solid" size="sm" icon-left="lucide-check" :loading="busy === 'submit'" :disabled="!!busy || !!why" @click="save(1)">Submit</Button>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[900px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<LinesSkeleton v-if="!f && !error" look="form" :rows="8" />
		<template v-else-if="f">
			<!-- submitted: what's next -->
			<section v-if="f.docstatus === 1" class="mb-4 rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3">
				<div class="flex flex-wrap items-center gap-2">
					<Badge theme="green" label="Submitted" />
					<Badge v-if="v.adherence_result" :theme="resultTone[v.adherence_result]" :label="`Adherence ${v.adherence_result}`" />
					<span v-if="f.referral" class="text-sm text-ink-gray-6">Referred · {{ f.referral }}</span>
				</div>
				<div class="mt-3 flex flex-wrap gap-2">
					<a :href="f.print.plan" target="_blank" rel="noopener"><Button variant="solid" size="sm" icon-left="lucide-printer">Medication plan</Button></a>
					<a :href="f.print.summary" target="_blank" rel="noopener"><Button variant="subtle" size="sm" icon-left="lucide-file-text">Prescriber summary</Button></a>
					<Button v-for="p in reactions" :key="p.name" variant="subtle" size="sm" icon-left="lucide-shield-alert" :loading="busy === p.name" @click="adr(p)">Report ADR{{ reactions.length > 1 ? `: ${p.medicine || p.details || ""}` : "" }}</Button>
					<Button v-if="!f.referral" variant="subtle" size="sm" icon-left="lucide-send" @click="referring = true">Refer</Button>
					<a v-else :href="f.referral_print" target="_blank" rel="noopener"><Button variant="subtle" size="sm" icon-left="lucide-send">Referral letter</Button></a>
					<RouterLink :to="`/wecare/${encodeURIComponent(f.enrolment)}`"><Button variant="ghost" size="sm" icon-left="lucide-arrow-left">Back to {{ f.patient_name }}</Button></RouterLink>
				</div>
			</section>

			<div v-if="!f.consent && f.editable" class="mb-4 flex flex-wrap items-center gap-2 rounded-6 border border-outline-red-2 bg-surface-red-1 px-4 py-2.5 text-sm text-ink-red-7">
				<span class="lucide-circle-alert size-4 shrink-0" />No consent recorded yet: you can save a draft, but record it before submitting.
				<RouterLink :to="`/wecare/${encodeURIComponent(f.enrolment)}/edit`" class="font-medium underline">Record consent</RouterLink>
			</div>
			<div v-if="interactions && f.editable" class="mb-4 flex items-start gap-2 rounded-6 border border-outline-amber-2 bg-surface-amber-1 px-4 py-2.5 text-sm text-ink-amber-8">
				<span class="lucide-triangle-alert mt-0.5 size-4 shrink-0" />A course alongside long-term medicines: check for interactions.
			</div>

			<fieldset :disabled="!f.editable" class="space-y-6">
				<!-- the contact -->
				<section class="grid grid-cols-1 gap-3 @lg:grid-cols-3">
					<div>
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Type</span>
						<Choice v-model="v.follow_up_type" :options="o.types" label="Type" :disabled="!f.editable" />
					</div>
					<label class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Date</span>
						<DateField v-model="v.follow_up_date" :max="today" />
					</label>
					<div>
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">How</span>
						<ChipPick v-model="v.channel" :options="o.channels" label="How" :disabled="!f.editable" />
					</div>
				</section>

				<!-- medicines -->
				<section>
					<h3 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Medicines</h3>
					<ul class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
						<li v-for="(m, i) in rows.medications" :key="i" class="px-4 py-3">
							<div class="flex items-start gap-2">
								<span class="mt-0.5 size-4 shrink-0" :class="m.source === 'Course' ? 'lucide-pill text-ink-blue-7' : 'lucide-pill-bottle text-ink-gray-5'" />
								<div class="min-w-0 flex-1">
									<input v-if="!m.item && !m.chronic_medication && !m.course && f.editable" v-model="m.medicine" class="h-8 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2 text-sm" placeholder="Medicine" />
									<div v-else class="text-sm text-ink-gray-9">{{ m.medicine }}</div>
									<div class="text-xs text-ink-gray-5">{{ [m.source, [m.dose, m.frequency].filter(Boolean).join(" "), m.adherence ? `${m.adherence} of days covered` : null, m.source === "Course" ? m.issue : null].filter(Boolean).join(" · ") }}</div>
								</div>
								<button v-if="f.editable && !m.chronic_medication && !m.course" type="button" class="text-ink-gray-4 hover:text-ink-red-7" aria-label="Remove" @click="rows.medications.splice(i, 1)"><span class="lucide-x size-4" /></button>
							</div>
							<div class="mt-2 ps-6">
								<ChipPick v-model="m.taking" :options="o.taking" :tones="{ 'As prescribed': 'green', 'Sometimes missed': 'amber', 'Not taking': 'red', Stopped: 'red' }" label="Taking it" clearable :disabled="!f.editable" />
								<input v-if="m.source !== 'Course' && (f.editable || m.issue)" v-model="m.issue" class="mt-2 h-8 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2 text-xs" placeholder="Any issue with it (optional)" />
							</div>
						</li>
					</ul>
					<div v-if="f.editable" class="mt-2 flex flex-wrap gap-1.5">
						<Button v-for="s in ['Other pharmacy', 'Herbal']" :key="s" variant="ghost" size="sm" icon-left="lucide-plus" @click="rows.medications.push({ medicine: '', source: s })">{{ s }}</Button>
					</div>
				</section>

				<!-- courses -->
				<section v-if="rows.courses.length">
					<h3 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Courses</h3>
					<div class="space-y-3">
						<article v-for="c in rows.courses" :key="c.course" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3">
							<div class="flex flex-wrap items-center gap-2">
								<span class="lucide-pill size-4 text-ink-blue-7" />
								<span class="text-sm font-medium text-ink-gray-9">{{ c.condition }}</span>
								<span v-if="c.check" class="text-xs text-ink-gray-5">{{ c.check }}</span>
								<Badge v-if="outcome(c)" class="ms-auto" :theme="outcomeTone[outcome(c)] || 'gray'" :label="outcome(c)" />
							</div>
							<div class="mt-3 grid grid-cols-1 gap-3 @xl:grid-cols-2">
								<div>
									<span class="mb-1 block text-xs font-medium text-ink-gray-6">Finished the course?</span>
									<ChipPick v-model="c.finished" :options="o.finished" label="Finished the course" :disabled="!f.editable" @update:model-value="suggest" />
								</div>
								<div>
									<span class="mb-1 block text-xs font-medium text-ink-gray-6">Symptoms</span>
									<ChipPick v-model="c.symptoms" :options="o.symptoms" :tones="{ Resolved: 'green', Improving: 'blue', Same: 'amber', Worse: 'red' }" label="Symptoms" clearable :disabled="!f.editable" />
								</div>
								<div>
									<span class="mb-1 block text-xs font-medium text-ink-gray-6">Doses missed</span>
									<QtyStepper v-model="c.doses_missed" label="Doses missed" @update:model-value="suggest" />
								</div>
								<label class="block">
									<span class="mb-1 block text-xs font-medium text-ink-gray-6">Side effects</span>
									<input v-model="c.side_effects" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="Anything new since starting" />
								</label>
							</div>
							<div v-if="['Check again', 'Not better: refer', 'Continue'].includes(outcome(c))" class="mt-3 flex flex-wrap items-center gap-2 text-sm">
								<span class="text-ink-gray-6">{{ outcome(c) === "Continue" ? "Check sooner than planned (optional)" : "Check again on" }}</span>
								<DateField v-model="c.check_again" class="w-44" />
								<span v-if="!c.check_again && outcome(c) !== 'Continue'" class="text-xs text-ink-gray-5">in {{ outcome(c) === "Not better: refer" || c.finished !== "Yes" ? 2 : 3 }} days if left empty</span>
							</div>
							<p v-if="outcome(c) === 'Not better: refer'" class="mt-2 text-xs text-ink-amber-8">Not better after the course: a "Drug not working" problem is added on save. Refer them once submitted.</p>
							<p v-else-if="c.finished === 'Yes' && !c.symptoms" class="mt-2 text-xs text-ink-gray-5">Say how the symptoms are now.</p>
						</article>
					</div>
				</section>

				<!-- adherence -->
				<section>
					<h3 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Adherence</h3>
					<div class="grid grid-cols-1 gap-3 rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3 @xl:grid-cols-2">
						<template v-if="!f.course_only">
							<div class="text-sm">
								<span class="block text-xs font-medium text-ink-gray-6">Days covered by refills</span>
								<span :class="f.refill_adherence !== null && f.refill_adherence < 80 ? 'text-ink-amber-8' : 'text-ink-gray-9'">{{ f.refill_adherence !== null ? `${f.refill_adherence}%` : "No refills yet" }}</span>
								<span class="block text-xs text-ink-gray-5">The last 90 days, over the long-term medicines</span>
							</div>
							<div>
								<span class="mb-1 block text-xs font-medium text-ink-gray-6">Doses missed in the last 7 days</span>
								<QtyStepper v-model="v.missed_doses" label="Doses missed" @update:model-value="suggest" />
								<div v-if="Number(v.missed_doses) > 0" class="mt-2">
									<Choice v-model="v.missed_reason" :options="o.missed_reasons" label="Main reason" placeholder="Main reason" :disabled="!f.editable" />
								</div>
							</div>
						</template>
						<div class="@xl:col-span-2">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">Adherence <span class="font-normal text-ink-gray-5">· suggested; change it if you judge otherwise</span></span>
							<ChipPick v-model="v.adherence_result" :options="o.results" :tones="resultTone" label="Adherence" :disabled="!f.editable" @update:model-value="touched = true" />
						</div>
					</div>
				</section>

				<!-- problems -->
				<section>
					<h3 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Problems</h3>
					<div v-if="!rows.problems.length && !f.editable" class="text-sm text-ink-gray-5">None.</div>
					<div class="space-y-2">
						<article v-for="(p, i) in rows.problems" :key="i" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3">
							<div class="flex items-start gap-2">
								<div class="grid min-w-0 flex-1 grid-cols-1 gap-2 @xl:grid-cols-2">
									<Choice v-model="p.category" :options="o.categories" label="Problem" placeholder="What kind of problem" :disabled="!f.editable" />
									<input v-model="p.medicine" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="Medicine" />
									<input v-model="p.details" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm @xl:col-span-2" placeholder="What happened" />
									<ChipPick v-model="p.severity" :options="o.severities" :tones="{ Low: 'blue', Moderate: 'amber', High: 'red' }" label="Severity" clearable :disabled="!f.editable" />
								</div>
								<button v-if="f.editable && !p.adr_report" type="button" class="text-ink-gray-4 hover:text-ink-red-7" aria-label="Remove" @click="rows.problems.splice(i, 1)"><span class="lucide-x size-4" /></button>
							</div>
							<RouterLink v-if="p.adr_report" :to="`/adr/${encodeURIComponent(p.adr_report)}`" class="mt-2 inline-block text-xs font-medium text-ink-gray-6 hover:text-ink-gray-9">ADR report {{ p.adr_report }} →</RouterLink>
							<p v-else-if="p.category === 'Adverse reaction' && f.editable" class="mt-2 text-xs text-ink-gray-5">Report it to the FDA once the follow-up is submitted.</p>
						</article>
					</div>
					<Button v-if="f.editable" class="mt-2" variant="ghost" size="sm" icon-left="lucide-plus" @click="rows.problems.push({ category: null, medicine: '', details: '', severity: null })">Problem</Button>
				</section>

				<!-- interventions -->
				<section>
					<h3 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Interventions</h3>
					<div v-if="!rows.interventions.length && !f.editable" class="text-sm text-ink-gray-5">None.</div>
					<div class="space-y-2">
						<article v-for="(n, i) in rows.interventions" :key="i" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3">
							<div v-if="n.from_follow_up" class="mb-2 text-xs text-ink-amber-8">From before: settle it now</div>
							<div class="flex items-start gap-2">
								<div class="grid min-w-0 flex-1 grid-cols-1 gap-2 @xl:grid-cols-2">
									<Choice v-model="n.intervention" :options="o.interventions" label="Intervention" placeholder="What you did or recommend" :disabled="!f.editable || !!n.from_follow_up" />
									<ChipPick v-model="n.addressed_to" :options="o.addressed_to" label="To" :disabled="!f.editable || !!n.from_follow_up" />
									<input v-model="n.detail" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm @xl:col-span-2" placeholder="Detail" />
									<ChipPick v-model="n.outcome" :options="o.outcomes" :tones="{ Accepted: 'green', Declined: 'red', Pending: 'amber' }" label="Outcome" :disabled="!f.editable" />
								</div>
								<button v-if="f.editable && !n.from_follow_up" type="button" class="text-ink-gray-4 hover:text-ink-red-7" aria-label="Remove" @click="rows.interventions.splice(i, 1)"><span class="lucide-x size-4" /></button>
							</div>
						</article>
					</div>
					<Button v-if="f.editable" class="mt-2" variant="ghost" size="sm" icon-left="lucide-plus" @click="rows.interventions.push({ intervention: null, addressed_to: 'Patient', detail: '', outcome: 'Pending' })">Intervention</Button>
				</section>

				<!-- plan -->
				<section class="grid grid-cols-1 gap-3 @xl:grid-cols-3">
					<label class="block @xl:col-span-2">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Plan</span>
						<textarea v-model="v.plan" rows="3" class="w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 py-2 text-sm" placeholder="What happens next (printed for the patient)" />
					</label>
					<label v-if="!f.course_only" class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Next review</span>
						<DateField v-model="v.next_follow_up" :min="v.follow_up_date" />
					</label>
				</section>
			</fieldset>

			<div v-if="f.editable && !isMobile" class="mt-6 flex justify-end gap-2 border-t border-outline-gray-1 pt-4">
				<p v-if="why" class="me-auto self-center text-sm text-ink-gray-5">{{ why }}</p>
				<Button variant="subtle" size="md" icon-left="lucide-save" :loading="busy === 'draft'" :disabled="!!busy" @click="save(0)">Save draft</Button>
				<Button variant="solid" size="md" icon-left="lucide-check" :loading="busy === 'submit'" :disabled="!!busy || !!why" @click="save(1)">Submit</Button>
			</div>
		</template>
	</div>
	<ActionBar v-if="f?.editable">
		<p v-if="why" class="mb-2 text-center text-xs text-ink-gray-5">{{ why }}</p>
		<div class="flex gap-2">
			<Button class="flex-1" variant="subtle" size="lg" :loading="busy === 'draft'" :disabled="!!busy" @click="save(0)">Save draft</Button>
			<Button class="flex-1" variant="solid" size="lg" :loading="busy === 'submit'" :disabled="!!busy || !!why" @click="save(1)">Submit</Button>
		</div>
	</ActionBar>
	<Dialog v-if="f" v-model:open="referring" :title="`Refer ${f.patient_name}`" size="sm">
		<div class="space-y-3">
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Referred to <span class="text-ink-red-6">*</span></span>
				<input v-model="ref_.to" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="Facility or doctor" />
			</label>
			<div>
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Urgency</span>
				<ChipPick v-model="ref_.urgency" :options="['Routine', 'Urgent', 'Emergency']" :tones="{ Urgent: 'amber', Emergency: 'red' }" label="Urgency" />
			</div>
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Reason</span>
				<textarea v-model="ref_.reason" rows="3" class="w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 py-2 text-sm" />
			</label>
			<p class="text-xs text-ink-gray-5">The patient's medicines go with it. Courses not better are closed as referred.</p>
			<ErrorNote v-if="refError" :text="refError" />
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="referring = false">Cancel</Button>
				<Button variant="solid" icon-left="lucide-send" :loading="busy === 'refer'" :disabled="!ref_.to.trim()" @click="refer">Make the referral</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Badge, Button, Dialog, toast } from "frappe-ui";
import ActionBar from "@/components/ActionBar.vue";
import ChipPick from "@/components/care/ChipPick.vue";
import Choice from "@/components/Choice.vue";
import DateField from "@/components/DateField.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import QtyStepper from "@/components/QtyStepper.vue";
import LinesSkeleton from "@/components/skeletons/LinesSkeleton.vue";
import { api, errorText } from "@/api";
import { date } from "@/format";
import { useLeaveGuard } from "@/leave";
import { isMobile } from "@/screen";

const props = defineProps({ name: String });
const route = useRoute();
const router = useRouter();
const today = new Date().toISOString().slice(0, 10);
const f = ref(null);
const error = ref("");
const busy = ref("");
const touched = ref(false);
const referring = ref(false);
const refError = ref("");
const ref_ = reactive({ to: "", urgency: "Routine", reason: "" });
const v = reactive({});
const rows = reactive({ medications: [], courses: [], problems: [], interventions: [] });
const saved = ref("");
const snap = () => JSON.stringify([v, rows]);
const dirty = computed(() => !!f.value?.editable && snap() !== saved.value);
const o = computed(() => f.value?.options || {});
const resultTone = { Good: "green", Partial: "amber", Poor: "red" };
const outcomeTone = { Continue: "blue", "Check again": "blue", Recovered: "green", "Stopped early": "red", "Not better: refer": "amber", Referred: "amber" };

const crumbs = computed(() => [{ label: "WeCare", to: "/wecare" }, ...(f.value ? [{ label: f.value.patient_name, to: `/wecare/${encodeURIComponent(f.value.enrolment)}` }] : [])]);
const subtitle = computed(() => (f.value ? [f.value.name, v.follow_up_date ? date(v.follow_up_date) : null, f.value.phone].filter(Boolean).join(" · ") : ""));
const interactions = computed(() => rows.medications.some((m) => m.source === "Course") && rows.medications.some((m) => m.source === "Chronic medication"));
const reactions = computed(() => (f.value?.docstatus === 1 ? f.value.problems.filter((p) => p.category === "Adverse reaction" && !p.adr_report) : []));
const why = computed(() => {
	if (!f.value || busy.value) return "";
	if (!f.value.consent) return "Record the patient's consent first.";
	if (!v.follow_up_date) return "Give the date.";
	const c = rows.courses.find((c) => c.finished === "Yes" && !c.symptoms);
	if (c) return `${c.condition}: say how the symptoms are.`;
	if (rows.problems.some((p) => !p.category)) return "Say what kind each problem is.";
	if (rows.interventions.some((n) => !n.intervention)) return "Say what each intervention is.";
	return "";
});

// what happens to a course, as Rx Care works it out on save
function outcome(c) {
	if (c.outcome === "Referred") return c.outcome;
	if (c.finished === "Yes") return { Resolved: "Recovered", Improving: "Check again" }[c.symptoms] || (c.symptoms ? "Not better: refer" : "");
	if (c.finished === "Stopped early") return "Stopped early";
	return c.symptoms === "Worse" ? "Check again" : "Continue";
}

let timer = null;
function suggest() {
	if (!f.value?.editable || touched.value) return;
	clearTimeout(timer);
	timer = setTimeout(async () => {
		try {
			const s = await api("rx_ui.api.wecare.suggestion", {
				refill: f.value.refill_adherence,
				missed: v.missed_doses || 0,
				courses: JSON.stringify(rows.courses.map((c) => ({ finished: c.finished, doses_missed: c.doses_missed }))),
				course_only: f.value.course_only,
			});
			if (s && !touched.value) v.adherence_result = s;
		} catch {
			/* keep what's there */
		}
	}, 250);
}

function show(x) {
	f.value = x;
	for (const k of Object.keys(v)) delete v[k];
	Object.assign(v, x.values);
	for (const t of ["medications", "courses", "problems", "interventions"]) rows[t] = (x[t] || []).map((r) => ({ ...r }));
	touched.value = !!x.name && !!x.values.adherence_result;
	saved.value = snap();
	if (!x.values.adherence_result) suggest();
}

async function save(submit) {
	busy.value = submit ? "submit" : "draft";
	error.value = "";
	try {
		const x = await api("rx_ui.api.wecare.save_follow_up", { data: JSON.stringify({ values: v, ...rows }), name: f.value.name, enrolment: f.value.enrolment, submit });
		show(x);
		toast.success(submit ? "Follow-up submitted" : "Draft saved");
		if (route.params.name !== x.name) router.replace(`/wecare/follow-up/${encodeURIComponent(x.name)}`);
		window.scrollTo({ top: 0 });
	} catch (e) {
		error.value = errorText(e);
		window.scrollTo({ top: 0 });
	} finally {
		busy.value = "";
	}
}

async function adr(p) {
	busy.value = p.name;
	try {
		const r = await api("rx_ui.api.wecare.report_adr", { follow_up: f.value.name, problem: p.name });
		router.push(`/adr/${encodeURIComponent(r.name)}`);
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = "";
	}
}

async function refer() {
	busy.value = "refer";
	refError.value = "";
	try {
		show(await api("rx_ui.api.wecare.refer", { follow_up: f.value.name, referred_to: ref_.to.trim(), urgency: ref_.urgency, reason: ref_.reason || null }));
		referring.value = false;
		toast.success(`Referral ${f.value.referral} made`);
	} catch (e) {
		refError.value = errorText(e);
	} finally {
		busy.value = "";
	}
}
watch(referring, (on) => {
	if (on && !ref_.reason) ref_.reason = (f.value?.problems || []).map((p) => [p.category, p.medicine, p.details].filter(Boolean).join(" - ")).join("; ");
});

useLeaveGuard(() => dirty.value && !busy.value);

watch(
	() => [props.name, route.query.enrolment],
	async () => {
		if (f.value?.name && f.value.name === props.name) return;
		error.value = "";
		try {
			show(await api("rx_ui.api.wecare.follow_up", props.name && props.name !== "new" ? { name: props.name } : { enrolment: route.query.enrolment }));
		} catch (e) {
			error.value = errorText(e);
		}
	},
	{ immediate: true },
);
</script>
