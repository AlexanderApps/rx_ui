<!-- /wecare/new?patient=…(&invoice=…) and /wecare/<enrolment>/edit: enrol a patient in WeCare
     (Rx Care), or change an enrolment: their long-term conditions, how often they're reviewed
     and when next, consent (needed before the first follow-up), confidential. A patient with
     only a short-term course needs no condition: their course is added next. -->
<template>
	<PageTop :desk="ctx?.name ? `/app/rx-wecare-enrolment/${encodeURIComponent(ctx.name)}` : '/app/rx-wecare-enrolment/new'" :title="ctx?.name ? 'Change WeCare' : 'Enrol in WeCare'" :subtitle="ctx?.patient_name || ''" :crumbs="crumbs" />
	<div class="@container mx-auto w-full max-w-[760px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<LinesSkeleton v-if="!ctx && !error" look="form" :rows="5" />
		<template v-else-if="ctx">
			<div v-if="ctx.enrolled" class="mb-4 rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3 text-sm text-ink-gray-7">
				{{ ctx.patient_name }} is already in WeCare. <RouterLink :to="`/wecare/${encodeURIComponent(ctx.enrolled)}`" class="font-medium text-ink-gray-9 underline">Open their WeCare</RouterLink>
			</div>
			<div class="space-y-5">
				<div v-if="!ctx.name && !ctx.patient">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Patient <span class="text-ink-red-6">*</span></span>
					<LinkInput class="w-full" v-model="patientPick" :search="findPatient" label="Patient" placeholder="Find the patient by name or phone" />
				</div>

				<section>
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Long-term conditions</span>
					<div class="flex flex-wrap gap-1.5">
						<button v-for="c in ctx.conditions" :key="c" type="button" class="rounded-full border px-2.5 py-1 text-sm" :class="v.conditions.includes(c) ? 'border-outline-gray-5 bg-surface-gray-3 text-ink-gray-9' : 'border-outline-gray-2 bg-surface-base text-ink-gray-6'" :aria-pressed="v.conditions.includes(c)" @click="toggle(c)">
							<span v-if="v.conditions.includes(c)" class="lucide-check me-1 inline-block size-3.5 align-[-2px]" />{{ c }}
						</button>
					</div>
					<p class="mt-1.5 text-xs text-ink-gray-5">{{ (route.query.invoice || route.query.course) && !v.conditions.length ? "None for a patient who only has the course: WeCare ends when it closes." : "Short-term treatments (malaria, an infection) are added as courses." }}</p>
				</section>

				<div v-if="v.conditions.length || ctx.name" class="grid grid-cols-2 gap-3">
					<label class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Review every (days)</span>
						<input v-model.number="v.follow_up_every" type="number" inputmode="numeric" min="1" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm tabular-nums" />
					</label>
					<label class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Next review</span>
						<DateField v-model="v.next_review" />
					</label>
				</div>

				<section class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3">
					<Checkbox v-model="consent" size="md" label="The patient agrees to be followed up" />
					<p class="mt-1 ps-6 text-xs text-ink-gray-5">And to their medicines and health details being kept for it (Data Protection Act, 2012). Needed before the first follow-up.</p>
					<div v-if="consent" class="mt-3 grid grid-cols-2 gap-3 ps-6">
						<div>
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">How <span class="text-ink-red-6">*</span></span>
							<Choice v-model="v.consent_type" :options="ctx.consent_types" label="How" placeholder="Verbal or written" />
						</div>
						<label class="block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">When</span>
							<DateField v-model="v.consent_date" />
						</label>
					</div>
				</section>

				<Checkbox v-model="confidential" size="md" label="Confidential: only pharmacists can find it" />

				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Note</span>
					<textarea v-model="v.note" rows="2" class="w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 py-2 text-sm" placeholder="Optional" />
				</label>
			</div>

			<div class="mt-5 flex justify-end gap-2 border-t border-outline-gray-1 pt-4">
				<p v-if="why" class="me-auto self-center text-sm text-ink-gray-5">{{ why }}</p>
				<Button variant="solid" size="md" icon-left="lucide-check" :loading="busy" :disabled="!!why" @click="save">{{ ctx.name ? "Save changes" : route.query.invoice || route.query.course ? "Enrol, then the course" : "Enrol" }}</Button>
			</div>
		</template>
	</div>
</template>

<script setup>
import { computed, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Button, Checkbox, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import DateField from "@/components/DateField.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import LinkInput from "@/components/form/LinkInput.vue";
import PageTop from "@/components/PageTop.vue";
import LinesSkeleton from "@/components/skeletons/LinesSkeleton.vue";
import { api, errorText } from "@/api";
import { useLeaveGuard } from "@/leave";

const props = defineProps({ name: String });
const route = useRoute();
const router = useRouter();
const ctx = ref(null);
const error = ref("");
const busy = ref(false);
const patientPick = ref(null);
const v = reactive({ conditions: [], follow_up_every: 30, next_review: null, consent_type: null, consent_date: null, note: "", pharmacist: null, branch: null });
const consent = ref(false);
const confidential = ref(false);
const saved = ref("");
const snap = () => JSON.stringify([v, consent.value, confidential.value, patientPick.value]);
const dirty = computed(() => !!ctx.value && snap() !== saved.value);
const crumbs = computed(() => (ctx.value?.name ? [{ label: "WeCare", to: "/wecare" }, { label: ctx.value.patient_name, to: `/wecare/${encodeURIComponent(ctx.value.name)}` }] : [{ label: "WeCare", to: "/wecare" }]));
const why = computed(() => {
	if (!ctx.value || busy.value) return "";
	if (!ctx.value.name && !(ctx.value.patient || patientPick.value)) return "Choose the patient.";
	if (ctx.value.enrolled) return "Already in WeCare.";
	if (consent.value && !v.consent_type) return "Say how the patient agreed.";
	if (v.conditions.length && !(Number(v.follow_up_every) > 0)) return "Say how often to review.";
	if (ctx.value.name && !dirty.value) return "No changes.";
	return "";
});

function toggle(c) {
	const i = v.conditions.indexOf(c);
	i < 0 ? v.conditions.push(c) : v.conditions.splice(i, 1);
}
async function findPatient(t) {
	const r = await api("rx_ui.api.customers.search", { txt: t });
	return r.filter((c) => !c.walk_in).map((c) => ({ value: c.name, label: c.customer_name, description: c.mobile_no }));
}
function show(c) {
	ctx.value = c;
	const x = c.values || {};
	Object.assign(v, { conditions: [...(x.conditions || [])], follow_up_every: x.follow_up_every || 30, next_review: x.next_review || null, consent_type: x.consent_type || null,
		consent_date: x.consent_date || null, note: x.note || "", pharmacist: x.pharmacist || null, branch: x.branch || null });
	consent.value = !!x.consent;
	confidential.value = !!x.confidential;
	saved.value = snap();
}
async function save() {
	busy.value = true;
	error.value = "";
	try {
		const r = await api("rx_ui.api.wecare.enrol", { values: { ...v, consent: consent.value ? 1 : 0, confidential: confidential.value ? 1 : 0 }, patient: ctx.value.patient || patientPick.value, name: ctx.value.name });
		saved.value = snap();
		toast.success(ctx.value.name ? "Saved" : `${r.patient_name} enrolled in WeCare`);
		// with a sale of a course medicine: the course next, filled in from it
		if (!ctx.value.name && (route.query.invoice || route.query.course))
			router.replace({ path: "/wecare/course/new", query: { enrolment: r.name, ...(route.query.invoice ? { invoice: route.query.invoice } : {}) } });
		else router.replace(`/wecare/${encodeURIComponent(r.name)}`);
	} catch (e) {
		error.value = errorText(e);
		window.scrollTo({ top: 0 });
	} finally {
		busy.value = false;
	}
}
useLeaveGuard(() => dirty.value && !busy.value);

watch(
	() => [props.name, route.query.patient],
	async () => {
		error.value = "";
		try {
			show(await api("rx_ui.api.wecare.enrol_context", props.name ? { name: props.name } : { patient: route.query.patient || null }));
		} catch (e) {
			error.value = errorText(e);
		}
	},
	{ immediate: true },
);
</script>
