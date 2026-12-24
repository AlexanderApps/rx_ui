<!-- /adr/new and /adr/<name>: an adverse reaction report (Rx Care's Rx ADR Report, the
     FDA's Blue Form) in short: what happened and how serious, the patient (their age,
     gender and weight filled from their record), the suspected products (picked from one
     of their sales, with batch and expiry, or typed), the reporter (the pharmacist).
     Saved, it shows when it's due and what the FDA's minimum still lacks, then Ready /
     Sent to FDA / Closed, the FDA print and PDF. The rest of the form, and emailing the
     FDA, are in the desk. -->
<template>
	<PageTop :title="view ? view.name : 'New report'" :subtitle="view ? view.values.patient_name : 'Adverse reaction, product problem, medication error'" :crumbs="[{ label: 'Adverse reactions', to: '/adr' }]">
		<template v-if="view" #actions>
			<a :href="view.pdf_url"><Button variant="subtle" size="sm" icon-left="lucide-file-down">PDF</Button></a>
			<a :href="view.print_url" target="_blank" rel="noopener"><Button variant="subtle" size="sm" icon-left="lucide-printer">Print</Button></a>
			<a :href="view.desk_url" title="The whole form, follow-ups and emailing the FDA"><Button variant="ghost" size="sm" icon="lucide-external-link" label="Open in the desk" /></a>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<LinesSkeleton v-if="!v && !error" look="form" :rows="6" />
		<template v-else-if="v">
			<!-- where it stands -->
			<section v-if="view" class="mb-4 rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3">
				<div class="flex flex-wrap items-center gap-2">
					<Badge :theme="STATUS[view.status]" :label="view.status" />
					<Badge v-if="view.serious" theme="red" label="Serious" />
					<span v-if="view.sent_on" class="text-sm text-ink-gray-6">Sent {{ date(view.sent_on) }}{{ view.sent_method ? ` by ${view.sent_method}` : "" }}{{ view.fda_reference ? ` · FDA ref ${view.fda_reference}` : "" }}</span>
					<span v-else-if="view.due_date" class="text-sm" :class="late ? 'text-ink-red-7' : 'text-ink-gray-6'">Due to the FDA {{ date(view.due_date) }}{{ late ? " (late)" : "" }}</span>
					<div class="ms-auto flex flex-wrap gap-2">
						<Button v-if="view.status === 'Draft'" variant="subtle" size="sm" icon-left="lucide-check" :disabled="!!view.missing.length || dirty" :loading="busy === 'Ready'" @click="setStatus('Ready')">Ready</Button>
						<Button v-if="view.status === 'Draft' || view.status === 'Ready'" variant="solid" size="sm" icon-left="lucide-send" :disabled="!!view.missing.length || dirty" @click="sentOpen = true">Sent to FDA</Button>
						<Button v-if="view.status === 'Sent to FDA'" variant="subtle" size="sm" icon-left="lucide-archive" :loading="busy === 'Closed'" @click="setStatus('Closed')">Close</Button>
					</div>
				</div>
				<p v-if="view.missing.length && view.editable" class="mt-2 text-sm text-ink-amber-7">The FDA needs {{ view.missing.join(", ") }}.</p>
				<p v-else-if="dirty" class="mt-2 text-sm text-ink-gray-6">Save your changes first.</p>
				<p v-if="view.status === 'Draft' || view.status === 'Ready'" class="mt-1 text-xs text-ink-gray-5">Email it to the FDA from the desk (it's marked sent by itself), or send it another way and mark it here.</p>
			</section>

			<fieldset :disabled="!editable" class="grid items-start gap-x-6 gap-y-5 @3xl:grid-cols-2" :class="editable ? '' : 'rx-readonly'">
				<!-- what happened -->
				<section class="space-y-3">
					<h3 class="text-xs font-medium uppercase tracking-wide text-ink-gray-5">What happened</h3>
					<div class="grid grid-cols-2 gap-3">
						<label class="block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">Kind</span>
							<Choice v-model="v.report_type" :options="opts.report_type" label="Kind of report" :disabled="!editable" />
						</label>
						<label class="block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">We learned of it <span class="text-ink-red-6">*</span></span>
							<DateField v-model="v.learned_on" :max="today" :disabled="!editable" />
						</label>
					</div>
					<label class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">What happened <span class="text-ink-red-6">*</span></span>
						<textarea v-model="v.reaction" rows="3" class="w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 py-2 text-sm" placeholder="e.g. Itchy rash on arms and face two days after starting" />
					</label>
					<div class="grid grid-cols-2 gap-3">
						<label class="block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">It started</span>
							<DateField v-model="v.reaction_start" :max="today" :disabled="!editable" />
						</label>
						<label class="block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">Outcome</span>
							<Choice v-model="v.outcome" :options="opts.outcome" label="Outcome" placeholder="—" :disabled="!editable" />
						</label>
					</div>

					<h3 class="pt-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">How serious</h3>
					<div class="flex flex-col items-start gap-2">
						<Checkbox v-for="s in SERIOUS" :key="s.k" v-model="v[s.k]" size="md" :label="s.l" :disabled="!editable" />
						<input v-if="v.disability" v-model="v.disability_detail" class="h-9 w-full self-stretch rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="What disability or incapacity" />
						<input v-if="v.other_serious" v-model="v.other_serious_detail" class="h-9 w-full self-stretch rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="What made it serious" />
						<p class="text-xs" :class="serious ? 'text-ink-red-7' : 'text-ink-gray-5'">{{ serious ? "Serious: due to the FDA within 7 days." : "Not serious: due within 28 days." }}</p>
					</div>
				</section>

				<!-- the patient, the products, the reporter -->
				<section class="space-y-3">
					<h3 class="text-xs font-medium uppercase tracking-wide text-ink-gray-5">Patient</h3>
					<div v-if="editable">
						<LinkInput v-model="v.patient" :display="v.patient_name" :search="findPatient" label="Patient" placeholder="Find the customer (optional)" @update:model-value="pickPatient" />
					</div>
					<label class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Name or initials <span class="text-ink-red-6">*</span></span>
						<input v-model="v.patient_name" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="As on the form" />
					</label>
					<div class="grid grid-cols-3 gap-3">
						<label class="block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">Gender</span>
							<Choice v-model="v.sex" :options="[{ value: 'M', label: 'Male' }, { value: 'F', label: 'Female' }]" label="Gender" placeholder="—" :disabled="!editable" />
						</label>
						<label class="block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">Age</span>
							<input v-model="v.age" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" :placeholder="v.date_of_birth ? `born ${date(v.date_of_birth)}` : 'e.g. 34'" />
						</label>
						<label class="block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">Weight <span class="font-normal text-ink-gray-5">kg</span></span>
							<input v-model.number="v.weight" type="number" inputmode="decimal" min="0" step="0.1" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm tabular-nums" placeholder="—" />
						</label>
					</div>
					<label v-if="v.sex === 'F'" class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Pregnant</span>
						<Choice v-model="v.pregnant" :options="opts.pregnant" label="Pregnant" placeholder="—" :disabled="!editable" />
					</label>

					<h3 class="pt-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Suspected products <span class="text-ink-red-6">*</span></h3>
					<div v-if="editable && sales.length" class="flex items-center gap-2">
						<Choice v-model="sale" :options="sales.map((s) => ({ value: s.name, label: `${date(s.posting_date)} · ${s.name}`, description: money(s.grand_total) }))" label="From a sale" placeholder="Add from one of their sales" class="flex-1" @change="fromSale" />
					</div>
					<ul v-if="rows.length" class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
						<li v-for="(r, i) in rows" :key="i" class="space-y-2 px-3 py-2.5">
							<div class="flex items-center gap-2">
								<input v-model="r.brand" class="h-9 min-w-0 flex-1 rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="Brand name" :aria-label="`Product ${i + 1}: brand`" />
								<Button v-if="editable" variant="ghost" size="sm" icon="lucide-x" :label="`Remove ${r.brand || 'product'}`" @click="rows.splice(i, 1)" />
							</div>
							<div class="grid grid-cols-3 gap-2">
								<input v-model="r.batch_no" class="h-8 rounded-4 border border-outline-gray-2 bg-surface-base px-2 text-xs" placeholder="Batch" aria-label="Batch" />
								<input v-model="r.dosage" class="h-8 rounded-4 border border-outline-gray-2 bg-surface-base px-2 text-xs" placeholder="Dose, e.g. 1 tab bd" aria-label="Dose" />
								<input v-model="r.indication" class="h-8 rounded-4 border border-outline-gray-2 bg-surface-base px-2 text-xs" placeholder="Taken for" aria-label="Taken for" />
							</div>
							<div v-if="r.generic || r.expiry_date || r.manufacturer" class="text-xs text-ink-gray-5">{{ [r.generic, r.expiry_date ? `exp ${date(r.expiry_date)}` : null, r.manufacturer].filter(Boolean).join(" · ") }}</div>
						</li>
					</ul>
					<Button v-if="editable" variant="subtle" size="sm" icon-left="lucide-plus" @click="rows.push({ brand: '' })">Type a product</Button>
					<p v-if="view?.other_medicines" class="text-xs text-ink-gray-5">{{ view.other_medicines }} other {{ view.other_medicines === 1 ? "medicine" : "medicines" }} filled from their record (in the desk).</p>

					<h3 class="pt-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Reporter</h3>
					<div v-if="!reporterOpen" class="flex items-start gap-2 text-sm text-ink-gray-7">
						<div class="min-w-0 flex-1">
							<div>{{ v.reporter_name || "No name" }}{{ v.profession ? `, ${v.profession}` : "" }}</div>
							<div class="text-xs text-ink-gray-5">{{ [v.reporter_phone, v.reporter_email].filter(Boolean).join(" · ") || "No phone or email" }}</div>
						</div>
						<Button v-if="editable" variant="ghost" size="sm" @click="reporterOpen = true">Change</Button>
					</div>
					<div v-else class="grid grid-cols-2 gap-3">
						<input v-model="v.reporter_name" class="h-9 rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="Name" aria-label="Reporter's name" />
						<input v-model="v.profession" class="h-9 rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="Profession" aria-label="Profession" />
						<input v-model="v.reporter_phone" inputmode="tel" class="h-9 rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="Phone" aria-label="Reporter's phone" />
						<input v-model="v.reporter_email" type="email" class="h-9 rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="Email" aria-label="Reporter's email" />
					</div>
				</section>
			</fieldset>

			<div v-if="editable" class="mt-5 flex justify-end gap-2 border-t border-outline-gray-1 pt-4">
				<Button variant="solid" size="md" icon-left="lucide-check" :loading="busy === 'save'" :disabled="!ready" @click="save">{{ view ? "Save changes" : "Save report" }}</Button>
			</div>
		</template>

		<Dialog v-model:open="sentOpen" title="Sent to the FDA" size="sm">
			<div class="space-y-3">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">On</span>
					<DateField v-model="sent.on" :max="today" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">How</span>
					<Choice v-model="sent.method" :options="METHODS" label="How it was sent" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">FDA reference</span>
					<input v-model="sent.reference" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="If they gave one" />
				</label>
			</div>
			<template #actions>
				<div class="flex justify-end gap-2">
					<Button variant="ghost" @click="sentOpen = false">Cancel</Button>
					<Button variant="solid" icon-left="lucide-send" :loading="busy === 'Sent to FDA'" :disabled="!sent.on" @click="setStatus('Sent to FDA')">Mark sent</Button>
				</div>
			</template>
		</Dialog>
	</div>
</template>

<script setup>
import { computed, reactive, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { Badge, Button, Checkbox, Dialog, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import DateField from "@/components/DateField.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import LinkInput from "@/components/form/LinkInput.vue";
import PageTop from "@/components/PageTop.vue";
import LinesSkeleton from "@/components/skeletons/LinesSkeleton.vue";
import { api, errorText } from "@/api";
import { date, money } from "@/format";
import { useLeaveGuard } from "@/leave";

const props = defineProps({ name: String });
const router = useRouter();
const SERIOUS = [
	{ k: "death", l: "Death" },
	{ k: "life_threatening", l: "Life-threatening" },
	{ k: "hospitalisation", l: "Hospitalisation, or a longer stay" },
	{ k: "disability", l: "Disability or incapacity" },
	{ k: "other_serious", l: "Other medically important" },
];
const STATUS = { Draft: "gray", Ready: "blue", "Sent to FDA": "green", Closed: "gray" };
const METHODS = ["Email", "Post", "Hand delivery", "SafetyWatch (online)", "Med Safety app", "Phone"];
const today = new Date().toISOString().slice(0, 10);

const v = ref(null);
const rows = ref([]);
const view = ref(null);
const opts = ref({});
const sales = ref([]);
const sale = ref(null);
const error = ref("");
const busy = ref("");
const reporterOpen = ref(false);
const sentOpen = ref(false);
const sent = reactive({ on: today, method: "Email", reference: "" });
const saved = ref("");

const editable = computed(() => !view.value || view.value.editable);
const serious = computed(() => SERIOUS.some((s) => v.value?.[s.k]));
const late = computed(() => view.value?.due_date && view.value.due_date < today && !view.value.sent_on);
const snapshot = () => JSON.stringify([v.value, rows.value]);
const dirty = computed(() => !!v.value && editable.value && snapshot() !== saved.value);
const ready = computed(() => v.value && v.value.learned_on && (v.value.reaction || "").trim() && (v.value.patient_name || "").trim() && !busy.value && dirty.value);

async function findPatient(txt) {
	const r = await api("rx_ui.api.customers.search", { txt });
	return r.map((c) => ({ value: c.name, label: c.customer_name, description: c.mobile_no || c.customer_group }));
}

async function pickPatient(customer) {
	sales.value = [];
	if (!customer) return;
	try {
		const p = await api("rx_ui.api.adr.patient", { customer, learned_on: v.value.learned_on });
		v.value.patient_name = p.patient_name;
		if (p.sex) v.value.sex = p.sex;
		if (p.date_of_birth) v.value.date_of_birth = p.date_of_birth;
		if (p.weight) v.value.weight = p.weight;
		sales.value = p.sales;
	} catch (e) {
		error.value = errorText(e);
	}
}

async function fromSale(invoice) {
	if (!invoice) return;
	try {
		const got = await api("rx_ui.api.adr.products", { invoice, patient: v.value.patient });
		const have = new Set(rows.value.map((r) => `${r.sales_invoice}|${r.item}`));
		rows.value = rows.value.filter((r) => (r.brand || "").trim()).concat(got.filter((r) => !have.has(`${r.sales_invoice}|${r.item}`)));
		toast.success(`${got.length} ${got.length === 1 ? "product" : "products"} from ${invoice}: remove any not suspected`);
	} catch (e) {
		error.value = errorText(e);
	}
	sale.value = null;
}

function load(d) {
	view.value = d;
	v.value = { ...d.values };
	rows.value = d.products.map((r) => ({ ...r }));
	opts.value = d.options;
	saved.value = snapshot();
}

async function save() {
	busy.value = "save";
	error.value = "";
	try {
		const d = await api("rx_ui.api.adr.save", { values: v.value, products: rows.value, name: view.value?.name, modified: view.value?.modified });
		const first = !view.value;
		load(d);
		toast.success(first ? `${d.name} saved` : "Saved");
		if (first) router.replace(`/adr/${encodeURIComponent(d.name)}`);
	} catch (e) {
		error.value = errorText(e);
		window.scrollTo({ top: 0 });
	} finally {
		busy.value = "";
	}
}

async function setStatus(status) {
	busy.value = status;
	error.value = "";
	try {
		load(await api("rx_ui.api.adr.status", { name: view.value.name, status, sent_on: sent.on, method: sent.method, reference: sent.reference }));
		sentOpen.value = false;
		toast.success(status === "Sent to FDA" ? "Marked sent to the FDA" : status);
	} catch (e) {
		error.value = errorText(e);
		sentOpen.value = false;
	} finally {
		busy.value = "";
	}
}

useLeaveGuard(() => dirty.value && !busy.value);

async function open(name) {
	error.value = "";
	try {
		if (name) {
			load(await api("rx_ui.api.adr.get", { name }));
			if (v.value.patient && editable.value) pickPatientSales();
		} else {
			const n = await api("rx_ui.api.adr.new");
			view.value = null;
			v.value = { ...n.values };
			rows.value = [];
			opts.value = n.options;
			saved.value = snapshot();
		}
	} catch (e) {
		error.value = errorText(e);
	}
}

async function pickPatientSales() {
	try {
		sales.value = (await api("rx_ui.api.adr.patient", { customer: v.value.patient, learned_on: v.value.learned_on })).sales;
	} catch {
		sales.value = [];
	}
}

watch(() => props.name, (n) => { if (!view.value || view.value.name !== n) open(n); }, { immediate: true });
</script>

<style scoped>
.rx-readonly :is(input, textarea) {
	border-color: transparent;
	background: transparent;
	padding-inline: 0;
}
</style>
