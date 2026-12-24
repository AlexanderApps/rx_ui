<!-- /vitals/<patient> (and /vitals to choose the patient first): a health check, saved as
     Rx Care's (its ranges, flags and rules apply). Vitals as numbers, tests added from the
     enabled test types (a result to tap, or a value with its normal range), a note.
     Confidential tests show only to pharmacists, and need the patient's consent. -->
<template>
	<PageTop desk="/app/rx-health-check" :title="ctx ? (isMobile ? `Vitals: ${ctx.patient_name}` : 'Vitals') : 'Record vitals'" :crumbs="crumbs" />
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />

		<!-- who: a patient search when none was given -->
		<template v-if="!patient">
			<StickyBar>
				<label class="flex h-10 items-center gap-2 rounded-4 border border-outline-gray-2 bg-surface-base px-3 focus-within:border-outline-gray-4">
					<span class="lucide-search size-4 shrink-0 text-ink-gray-5" />
					<input v-model="txt" type="search" class="min-w-0 flex-1 border-0 bg-transparent p-0 text-base shadow-none focus:ring-0 sm:text-sm" placeholder="Patient's name or phone number" aria-label="Find the patient" autocomplete="off" @input="later" />
				</label>
			</StickyBar>
			<ul v-if="found.length" class="mt-3 divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<li v-for="c in found" :key="c.name">
					<RouterLink :to="`/vitals/${encodeURIComponent(c.name)}`" class="flex items-center gap-3 px-4 py-2.5 hover:bg-surface-gray-1">
						<span class="min-w-0 flex-1">
							<span class="block truncate text-sm text-ink-gray-9">{{ c.customer_name }}</span>
							<span class="block truncate text-xs text-ink-gray-5">{{ c.mobile_no || c.customer_group }}</span>
						</span>
						<span class="lucide-chevron-right size-4 text-ink-gray-4" />
					</RouterLink>
				</li>
			</ul>
		</template>

		<LinesSkeleton v-else-if="!ctx && !error" look="form" :rows="5" />

		<!-- saved -->
		<section v-else-if="done" class="mx-auto max-w-md pt-4 text-center">
			<div class="mx-auto mb-4 size-14 grid place-items-center rounded-full bg-surface-green-2"><span class="lucide-activity size-6 text-ink-green-7" /></div>
			<h2 class="text-lg font-semibold text-ink-gray-9">{{ done.submitted ? "Recorded" : "Saved for a pharmacist" }}</h2>
			<p class="mt-1 text-sm text-ink-gray-6">{{ done.name }} for {{ ctx.patient_name }}.</p>
			<ul v-if="readings.length" class="mt-4 divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base text-left text-sm">
				<li v-for="r in readings" :key="r.label" class="flex items-center gap-3 px-4 py-2">
					<span class="flex-1 text-ink-gray-7">{{ r.label }}</span>
					<span class="tabular-nums text-ink-gray-9">{{ r.value }}</span>
					<span v-if="r.flag" class="text-xs" :class="normal(r.flag) ? 'text-ink-gray-5' : 'text-ink-red-7'">{{ r.flag }}</span>
				</li>
			</ul>
			<div class="mt-6 flex flex-col gap-2">
				<RouterLink :to="`/customers/${encodeURIComponent(patient)}`"><Button variant="solid" size="md" class="w-full" icon-left="lucide-user">{{ ctx.patient_name }}'s card</Button></RouterLink>
				<a :href="`/app/rx-health-check/${encodeURIComponent(done.name)}`" class="inline-flex items-center justify-center gap-1.5 py-2 text-sm text-ink-gray-6 hover:text-ink-gray-9"><span class="lucide-external-link size-4" />Open {{ done.name }} in the desk</a>
			</div>
		</section>

		<!-- the form -->
		<template v-else-if="ctx">
			<div class="mb-4 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-ink-gray-6">
				<span v-if="ctx.allergies" class="inline-flex items-center gap-1 text-ink-red-7"><span class="lucide-triangle-alert size-4" />Allergies: {{ ctx.allergies }}</span>
				<span v-if="ctx.last">Last check {{ date(ctx.last.date) }}{{ ctx.last.bp ? ` · BP ${ctx.last.bp}` : "" }}{{ ctx.last.bp_flag ? ` (${ctx.last.bp_flag})` : "" }}</span>
			</div>

			<div class="grid items-start gap-x-6 gap-y-5 @3xl:grid-cols-2">
				<section>
					<h3 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Vitals</h3>
					<div class="grid grid-cols-2 gap-3">
						<label class="col-span-2 block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">Blood pressure <span class="font-normal text-ink-gray-5">mmHg</span></span>
							<div class="flex items-center gap-2">
								<input v-model="v.bp_systolic" v-bind="num" placeholder="120" aria-label="Systolic" class="h-10 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-3 text-base tabular-nums" />
								<span class="text-ink-gray-5">/</span>
								<input v-model="v.bp_diastolic" v-bind="num" placeholder="80" aria-label="Diastolic" class="h-10 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-3 text-base tabular-nums" />
							</div>
						</label>
						<label v-for="f in FIELDS" :key="f.k" class="block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">{{ f.l }} <span class="font-normal text-ink-gray-5">{{ f.u }}</span></span>
							<input v-model="v[f.k]" v-bind="f.dec ? dec : num" :placeholder="f.p" :aria-label="f.l" class="h-10 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-3 text-base tabular-nums" />
						</label>
					</div>
					<div v-if="bmi" class="mt-2 text-sm text-ink-gray-6">BMI {{ bmi }}</div>

					<div v-if="!ctx.date_of_birth || !ctx.sex" class="mt-4 grid grid-cols-2 gap-3">
						<label v-if="!ctx.date_of_birth" class="block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">Date of birth</span>
							<DateField v-model="dob" :max="today" height="10" />
						</label>
						<label v-if="!ctx.sex" class="block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">Sex</span>
							<Choice v-model="sex" :options="[{ value: '', label: 'Not given' }, ...ctx.genders]" label="Sex" height="10" />
						</label>
					</div>
				</section>

				<section>
					<h3 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Tests</h3>
					<div v-for="(t, i) in tests" :key="t.test" class="mb-2 rounded-6 border border-outline-gray-1 bg-surface-base p-3">
						<div class="flex items-center gap-2">
							<span class="flex-1 text-sm font-medium text-ink-gray-9">{{ t.test }}<span v-if="t.confidential" class="ms-2 text-xs font-normal text-ink-amber-7">confidential</span></span>
							<Button variant="ghost" size="sm" icon="lucide-x" :label="`Remove ${t.test}`" @click="tests.splice(i, 1)" />
						</div>
						<div v-if="t.result_type === 'Numeric'" class="mt-2 flex items-center gap-2">
							<input v-model="t.value" v-bind="dec" :aria-label="`${t.test} value`" class="h-9 w-32 rounded-4 border border-outline-gray-2 bg-surface-base px-3 text-sm tabular-nums" />
							<span class="text-sm text-ink-gray-6">{{ t.unit }}</span>
							<span v-if="t.normal_low || t.normal_high" class="text-xs text-ink-gray-5">normal {{ range(t) }}</span>
						</div>
						<div v-else class="mt-2 flex gap-1.5" role="radiogroup" :aria-label="t.test">
							<button
								v-for="r in RESULTS"
								:key="r"
								role="radio"
								:aria-checked="t.result === r"
								class="rounded-4 border px-3 py-1.5 text-sm"
								:class="t.result === r ? 'border-outline-gray-5 bg-surface-gray-3 text-ink-gray-9' : 'border-outline-gray-2 text-ink-gray-6'"
								@click="t.result = r"
							>{{ r }}</button>
						</div>
					</div>
					<Choice
						v-if="left.length"
						:model-value="null"
						:options="left.map((t) => ({ value: t.name, label: t.name, description: t.confidential ? 'confidential' : t.unit || '' }))"
						placeholder="+ Add a test"
						label="Add a test"
						:searchable="true"
						@change="add"
					/>
					<Checkbox v-if="tests.some((t) => t.confidential)" v-model="consent" size="md" class="mt-3" label="The patient agreed to the confidential test" />

					<label class="mt-4 block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Note</span>
						<textarea v-model="note" rows="2" class="w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 py-2 text-sm" placeholder="Optional" />
					</label>
				</section>
			</div>

			<div v-if="!isMobile" class="mt-5 flex justify-end border-t border-outline-gray-1 pt-4">
				<Button variant="solid" size="md" icon-left="lucide-check" :loading="busy" :disabled="!ready" @click="save">{{ ctx.can_submit ? "Record" : "Save" }}</Button>
			</div>
		</template>
	</div>
	<ActionBar v-if="ctx && !done && patient">
		<Button class="w-full" variant="solid" size="md" icon-left="lucide-check" :loading="busy" :disabled="!ready" @click="save">{{ ctx.can_submit ? "Record" : "Save" }}</Button>
	</ActionBar>
</template>

<script setup>
import StickyBar from "@/components/StickyBar.vue";
import Choice from "@/components/Choice.vue";
import { computed, reactive, ref, watch } from "vue";
import { useRoute } from "vue-router";
import { Button, Checkbox, toast } from "frappe-ui";
import ActionBar from "@/components/ActionBar.vue";
import DateField from "@/components/DateField.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import LinesSkeleton from "@/components/skeletons/LinesSkeleton.vue";
import { api, errorText } from "@/api";
import { refreshCounts } from "@/boot";
import { date } from "@/format";
import { useLeaveGuard } from "@/leave";
import { isMobile } from "@/screen";

const FIELDS = [
	{ k: "pulse", l: "Pulse", u: "bpm", p: "72" },
	{ k: "spo2", l: "SpO₂", u: "%", p: "98" },
	{ k: "temperature", l: "Temperature", u: "°C", p: "36.8", dec: true },
	{ k: "weight", l: "Weight", u: "kg", p: "70", dec: true },
	{ k: "height", l: "Height", u: "cm", p: "170", dec: true },
];
const RESULTS = ["Positive", "Negative", "Invalid"];
const num = { type: "number", inputmode: "numeric", min: 0, step: 1 };
const dec = { type: "number", inputmode: "decimal", min: 0, step: "0.1" };
const today = new Date().toISOString().slice(0, 10);

const route = useRoute();
const patient = computed(() => (route.params.patient ? decodeURIComponent(route.params.patient) : null));
// under the patient's card (desktop breadcrumbs; the phone's back when there's no screen before)
const crumbs = computed(() =>
	patient.value ? [{ label: "Customers", to: "/customers" }, { label: ctx.value?.patient_name || patient.value, to: `/customers/${encodeURIComponent(patient.value)}` }] : [],
);
const ctx = ref(null);
const error = ref("");
const v = reactive({});
const tests = ref([]);
const note = ref("");
const consent = ref(false);
const dob = ref("");
const sex = ref("");
const busy = ref(false);
const done = ref(null);

const left = computed(() => (ctx.value?.tests || []).filter((t) => !tests.value.some((x) => x.test === t.name)));
const bmi = computed(() => {
	const h = Number(v.height) / 100;
	const w = Number(v.weight);
	return h > 0 && w > 0 ? (w / (h * h)).toFixed(1) : null;
});
const filled = computed(() => Object.values(v).some((x) => x !== "" && x != null) || tests.value.length || note.value.trim());
const ready = computed(() => !busy.value && filled.value);
const range = (t) => [t.normal_low, t.normal_high].filter((x) => x != null && x !== 0).join("–") + (t.unit ? ` ${t.unit}` : "");
const normal = (f) => /^(normal|negative|ok)$/i.test(f);

function add(name) {
	const t = (ctx.value?.tests || []).find((x) => x.name === name);
	if (t) tests.value.push({ test: t.name, result_type: t.result_type, unit: t.unit, normal_low: t.normal_low, normal_high: t.normal_high, confidential: t.confidential, result: "", value: "" });
}

async function loadCtx() {
	ctx.value = null;
	done.value = null;
	error.value = "";
	if (!patient.value) return;
	try {
		ctx.value = await api("rx_ui.api.care.vitals_context", { patient: patient.value });
	} catch (e) {
		error.value = errorText(e);
	}
}
watch(patient, loadCtx, { immediate: true });

// the patient search (no patient in the address)
const txt = ref("");
const found = ref([]);
let timer = null;
function later() {
	clearTimeout(timer);
	timer = setTimeout(async () => {
		try {
			found.value = txt.value.trim() ? await api("rx_ui.api.customers.search", { txt: txt.value }) : [];
		} catch (e) {
			error.value = errorText(e);
		}
	}, 250);
}

const readings = computed(() => {
	if (!done.value) return [];
	const f = done.value.flags || {};
	const out = [];
	if (v.bp_systolic) out.push({ label: "Blood pressure", value: `${v.bp_systolic}/${v.bp_diastolic}`, flag: f.bp_flag });
	if (v.pulse) out.push({ label: "Pulse", value: `${v.pulse} bpm`, flag: f.pulse_flag });
	if (v.spo2) out.push({ label: "SpO₂", value: `${v.spo2}%`, flag: f.spo2_flag });
	if (v.temperature) out.push({ label: "Temperature", value: `${v.temperature} °C`, flag: f.temperature_flag });
	if (done.value.bmi) out.push({ label: "BMI", value: done.value.bmi, flag: f.bmi_flag });
	for (const t of done.value.tests || []) out.push({ label: t.test, value: t.result, flag: t.flag !== t.result ? t.flag : null });
	return out;
});

async function save() {
	busy.value = true;
	error.value = "";
	try {
		done.value = await api("rx_ui.api.care.record_vitals", {
			patient: patient.value,
			values: { ...v },
			tests: tests.value.map((t) => ({ test: t.test, result: t.result, value: t.value })),
			note: note.value,
			consent: consent.value ? 1 : 0,
			date_of_birth: dob.value || null,
			sex: sex.value || null,
		});
		toast.success(`${done.value.name}: ${done.value.submitted ? "recorded" : "saved"}`);
		refreshCounts();
	} catch (e) {
		error.value = errorText(e);
		window.scrollTo({ top: 0 });
	} finally {
		busy.value = false;
	}
}

useLeaveGuard(() => !done.value && !!filled.value);
</script>
