<!-- /wecare/course/new?enrolment=…(&invoice=…) and /wecare/course/<name>: a short-term course in
     WeCare (Rx Care): malaria, typhoid, an infection. The condition, the medicines with their
     days (dose, how often), when it started; the last dose and the checks are worked out
     (change the checks if needed). Filled in from the sale when there is one. Closed by a
     follow-up (recovered, stopped early, referred), or here as lost to follow-up. -->
<template>
	<PageTop :desk="c?.name ? c.desk : ''" :title="c?.name ? `${c.values.condition} course` : 'Add a course'" :subtitle="subtitle" :crumbs="crumbs" />
	<div class="@container mx-auto w-full max-w-[860px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<LinesSkeleton v-if="!c && !error" look="form" :rows="6" />
		<template v-else-if="c">
			<section v-if="c.name" class="mb-4 flex flex-wrap items-center gap-2 rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3 text-sm">
				<Badge :theme="tone[c.status] || 'gray'" :label="c.status === 'Active' ? 'On the course' : c.status" />
				<span v-if="c.status === 'Active'" class="text-ink-gray-6">Last dose {{ date(c.end_date) }}<span v-if="c.next_check"> · next check {{ date(c.next_check) }}</span><span v-if="c.last_check"> · last checked {{ date(c.last_check) }}</span></span>
				<span v-else class="text-ink-gray-6">Closed {{ date(c.outcome_date) }}<span v-if="c.closed_by"> at <RouterLink :to="`/wecare/follow-up/${encodeURIComponent(c.closed_by)}`" class="underline">a follow-up</RouterLink></span><span v-if="c.referral"> · referral {{ c.referral }}</span></span>
				<Button v-if="c.status === 'Active'" class="ms-auto" variant="subtle" size="sm" icon-left="lucide-user-x" @click="losing = true">Lost to follow-up</Button>
			</section>
			<p v-if="c.sales_invoice && !c.name" class="mb-4 text-sm text-ink-gray-6">Filled in from the sale {{ c.sales_invoice }}. Check the days, dose and how often.</p>

			<fieldset :disabled="!c.editable" class="space-y-5">
				<div class="grid grid-cols-1 gap-3 @lg:grid-cols-2">
					<div>
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Condition <span class="text-ink-red-6">*</span></span>
						<Choice v-model="v.condition" :options="c.conditions.map((x) => x.name)" label="Condition" placeholder="Malaria, typhoid…" :disabled="!c.editable" @update:model-value="condChanged" />
					</div>
					<label class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Started <span class="text-ink-red-6">*</span></span>
						<DateField v-model="v.start_date" :max="today" @update:model-value="moved" />
					</label>
				</div>

				<section>
					<h3 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Medicines</h3>
					<div class="space-y-2">
						<article v-for="(m, i) in meds" :key="i" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3">
							<div class="flex items-start gap-2">
								<div class="grid min-w-0 flex-1 grid-cols-2 gap-2 @xl:grid-cols-6">
									<div class="col-span-2 @xl:col-span-3">
										<LinkInput v-if="c.editable" class="w-full" :model-value="m.item" :display="m.medicine" :search="findItem" label="Medicine" placeholder="Search the medicine, or type it below" @update:model-value="(val, label) => { m.item = val; if (label) m.medicine = label; }" />
										<input v-if="!m.item || !c.editable" v-model="m.medicine" class="mt-1.5 h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="Medicine name" />
									</div>
									<input v-model="m.dose" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="Dose, e.g. 4 tabs" />
									<input v-model="m.frequency" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="How often" />
									<label class="col-span-2 flex items-center gap-2 @xl:col-span-1">
										<input v-model.number="m.days" type="number" inputmode="numeric" min="1" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm tabular-nums" :placeholder="usual ? String(usual) : 'Days'" @input="moved" />
										<span class="shrink-0 text-xs text-ink-gray-5">days</span>
									</label>
								</div>
								<button v-if="c.editable" type="button" class="text-ink-gray-4 hover:text-ink-red-7" aria-label="Remove" @click="meds.splice(i, 1); moved()"><span class="lucide-x size-4" /></button>
							</div>
						</article>
					</div>
					<Button v-if="c.editable" class="mt-2" variant="ghost" size="sm" icon-left="lucide-plus" @click="meds.push({ item: null, medicine: '', dose: '', frequency: '', days: usual || null })">Medicine</Button>
				</section>

				<section class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3">
					<div class="text-sm text-ink-gray-8">Last dose <b>{{ lastDose ? date(lastDose) : "-" }}</b> <span class="text-xs text-ink-gray-5">(the longest medicine)</span></div>
					<div class="mt-3 grid grid-cols-1 gap-3 @lg:grid-cols-2">
						<label class="block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">First check <span class="font-normal text-ink-gray-5">· is it working, side effects</span></span>
							<DateField v-model="v.first_check" />
						</label>
						<label class="block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">End check <span class="font-normal text-ink-gray-5">· finished it, recovered</span></span>
							<DateField v-model="v.end_check" />
						</label>
					</div>
					<p class="mt-2 text-xs text-ink-gray-5">Left empty, they're worked out from the condition when saved. Moving the start or the days moves them.</p>
				</section>

				<label v-if="c.name" class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Note</span>
					<textarea v-model="v.outcome_note" rows="2" class="w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 py-2 text-sm" placeholder="Optional" />
				</label>
			</fieldset>

			<div v-if="c.editable" class="mt-5 flex justify-end gap-2 border-t border-outline-gray-1 pt-4">
				<p v-if="why" class="me-auto self-center text-sm text-ink-gray-5">{{ why }}</p>
				<Button variant="solid" size="md" icon-left="lucide-check" :loading="busy" :disabled="!!why" @click="save">{{ c.name ? "Save changes" : "Add the course" }}</Button>
			</div>
		</template>
	</div>
	<ReasonDialog
		v-if="c?.name"
		v-model:open="losing"
		:title="`${c.values.condition}: lost to follow-up`"
		text="The course closes. If it was their only treatment in WeCare, WeCare ends too."
		action="Close the course"
		icon="lucide-user-x"
		:required="false"
		placeholder="e.g. no answer after three calls"
		method="rx_ui.api.wecare.lost_course"
		:args="{ name: c.name }"
		@done="(r) => { show(r); toast.success('Course closed'); }"
	/>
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
import ReasonDialog from "@/components/ReasonDialog.vue";
import LinesSkeleton from "@/components/skeletons/LinesSkeleton.vue";
import { api, errorText } from "@/api";
import { date } from "@/format";
import { useLeaveGuard } from "@/leave";

const props = defineProps({ name: String });
const route = useRoute();
const router = useRouter();
const today = new Date().toISOString().slice(0, 10);
const c = ref(null);
const error = ref("");
const busy = ref(false);
const losing = ref(false);
const v = reactive({ condition: null, start_date: today, first_check: null, end_check: null, outcome_note: "" });
const meds = ref([]);
const saved = ref("");
const snap = () => JSON.stringify([v, meds.value]);
const dirty = computed(() => !!c.value?.editable && snap() !== saved.value);
const tone = { Active: "blue", Recovered: "green", Referred: "amber", "Stopped early": "red", "Lost to follow-up": "gray" };
const usual = computed(() => c.value?.conditions.find((x) => x.name === v.condition)?.usual_days || 0);
const lastDose = computed(() => {
	if (!v.start_date) return null;
	const days = Math.max(1, ...meds.value.map((m) => Number(m.days) || usual.value || 0));
	const d = new Date(`${v.start_date}T00:00:00`);
	d.setDate(d.getDate() + days - 1);
	return d.toISOString().slice(0, 10);
});
const crumbs = computed(() => [{ label: "WeCare", to: "/wecare" }, ...(c.value ? [{ label: c.value.patient_name, to: `/wecare/${encodeURIComponent(c.value.enrolment)}` }] : [])]);
const subtitle = computed(() => (c.value ? [c.value.name, c.value.patient_name].filter(Boolean).join(" · ") : ""));
const why = computed(() => {
	if (!c.value || busy.value) return "";
	if (!v.condition) return "Choose the condition.";
	if (!v.start_date) return "Say when it started.";
	if (!meds.value.some((m) => (m.medicine || "").trim())) return "Add the medicines.";
	if (c.value.name && !dirty.value) return "No changes.";
	return "";
});

const findItem = (t) => api("rx_ui.api.items.search", { kind: "component", txt: t });
function moved() {
	v.first_check = null;
	v.end_check = null;
}
function condChanged() {
	for (const m of meds.value) if (!m.days && usual.value) m.days = usual.value;
	moved();
}
function show(x) {
	c.value = x;
	Object.assign(v, { condition: null, start_date: today, first_check: null, end_check: null, outcome_note: "" }, Object.fromEntries(Object.entries(x.values).filter(([, y]) => y !== null && y !== undefined)));
	meds.value = x.medicines.length ? x.medicines.map((m) => ({ ...m })) : [{ item: null, medicine: "", dose: "", frequency: "", days: null }];
	saved.value = snap();
}
async function save() {
	busy.value = true;
	error.value = "";
	try {
		const x = await api("rx_ui.api.wecare.save_course", { data: JSON.stringify({ values: v, medicines: meds.value, sales_invoice: c.value.sales_invoice }), name: c.value.name, enrolment: c.value.enrolment });
		const first = !c.value.name;
		show(x);
		toast.success(first ? `${x.values.condition} course added` : "Saved");
		if (first) router.replace(`/wecare/${encodeURIComponent(x.enrolment)}`);
	} catch (e) {
		error.value = errorText(e);
		window.scrollTo({ top: 0 });
	} finally {
		busy.value = false;
	}
}
useLeaveGuard(() => dirty.value && !busy.value);

watch(
	() => [props.name, route.query.enrolment, route.query.invoice],
	async () => {
		if (c.value?.name && c.value.name === props.name) return;
		error.value = "";
		try {
			show(await api("rx_ui.api.wecare.course", props.name && props.name !== "new" ? { name: props.name } : { enrolment: route.query.enrolment, invoice: route.query.invoice || null }));
		} catch (e) {
			error.value = errorText(e);
		}
	},
	{ immediate: true },
);
</script>
