<!-- Write off → To destroy: what waits in a branch's Expired-Damaged warehouse (written off,
     not yet destroyed), ticked and recorded as destroyed with the date, the authority (FDA,
     EPA…), its reference / certificate number, who witnessed it and the certificate itself:
     rx_stock's "Destroyed" entry (rx_ui.api.stock.destroy). The stock's value leaves the books
     here, against the branch. -->
<template>
	<ErrorNote v-if="error" :text="error" class="mb-3" />
	<ListSkeleton v-if="!ctx && !error" :rows="6" end="amount" />
	<section v-else-if="done" class="mx-auto max-w-md pt-6 text-center">
		<div class="mx-auto mb-4 grid size-14 place-items-center rounded-full bg-surface-green-2"><span class="lucide-flame size-6 text-ink-green-7" /></div>
		<h2 class="text-lg font-semibold text-ink-gray-9">{{ done.submitted ? "Destruction recorded" : "Saved for a manager" }}</h2>
		<p class="mt-1 text-sm text-ink-gray-6">{{ done.name }}{{ done.submitted ? ": out of stock and off the books." : ": a manager submits it." }}</p>
		<div class="mt-6 flex flex-col gap-2">
			<Button variant="solid" size="md" icon-left="lucide-plus" @click="again">Record another</Button>
			<a :href="done.desk_url" class="inline-flex items-center justify-center gap-1.5 py-2 text-sm text-ink-gray-6 hover:text-ink-gray-9"><span class="lucide-external-link size-4" />Open {{ done.name }} in the desk</a>
		</div>
	</section>
	<template v-else-if="ctx">
		<div v-if="!ctx.warehouses.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-6 text-sm text-ink-gray-6">Your branches have no Expired-Damaged warehouse.</div>
		<div v-else class="grid items-start gap-x-6 gap-y-4 @3xl:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
			<div class="min-w-0 space-y-3">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">From</span>
					<Choice v-model="warehouse" :options="ctx.warehouses.map((w) => ({ value: w.name, label: w.label }))" label="From" @change="load" />
				</label>
				<div class="grid gap-3 @xl:grid-cols-2 @3xl:grid-cols-1">
					<div>
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Destroyed on <span class="text-ink-red-6">*</span></span>
						<DateField v-model="f.date" :max="today" />
					</div>
					<label class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Authority <span class="text-ink-red-6">*</span></span>
						<Choice v-model="f.authority" :options="ctx.authorities.map((a) => ({ value: a, label: a }))" label="Authority" />
					</label>
				</div>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Reference / certificate no. <span class="text-ink-red-6">*</span></span>
					<input v-model="f.reference" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="As on the authority's certificate" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Witnessed by</span>
					<input v-model="f.witnessed" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="Optional: names" />
				</label>
				<div>
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Certificate</span>
					<!-- attached: the file, with Replace and Remove -->
					<div v-if="f.certificate" class="flex h-9 items-center gap-2.5 rounded-4 border border-outline-gray-2 bg-surface-base px-3 text-sm">
						<span class="lucide-file-check size-4 shrink-0 text-ink-green-7" />
						<a :href="f.certificate" target="_blank" rel="noopener" class="min-w-0 flex-1 truncate font-medium text-ink-gray-8 hover:underline">{{ f.certificate.split("/").pop() }}</a>
						<label class="shrink-0 cursor-pointer text-xs font-medium text-ink-gray-6 hover:text-ink-gray-9">
							{{ uploading ? "Uploading…" : "Replace" }}
							<input type="file" accept="image/*,application/pdf" class="sr-only" :disabled="uploading" @change="upload" />
						</label>
						<button type="button" class="shrink-0 text-xs font-medium text-ink-gray-5 hover:text-ink-red-7" :disabled="uploading" @click="f.certificate = null">Remove</button>
					</div>
					<!-- empty: a drop box you can click or drop a file on -->
					<label
						v-else
						class="flex h-9 cursor-pointer items-center gap-2.5 rounded-4 border border-dashed px-3 text-sm transition-colors"
						:class="dragging ? 'border-outline-gray-5 bg-surface-gray-2' : 'border-outline-gray-3 bg-surface-base hover:border-outline-gray-4 hover:bg-surface-gray-1'"
						@dragover.prevent="dragging = true"
						@dragleave="dragging = false"
						@drop.prevent="drop"
					>
						<span :class="uploading ? 'lucide-loader-circle animate-spin' : 'lucide-upload'" class="size-4 shrink-0 text-ink-gray-5" />
						<span class="font-medium text-ink-gray-7">{{ uploading ? "Uploading…" : "Attach a scan or photo" }}</span>
						<span class="ml-auto shrink-0 text-xs text-ink-gray-4">PDF or image</span>
						<input type="file" accept="image/*,application/pdf" class="sr-only" :disabled="uploading" @change="upload" />
					</label>
				</div>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Note</span>
					<input v-model="f.note" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="Optional" />
				</label>
			</div>
			<div class="min-w-0">
				<RxLoader v-if="loading" compact />
				<div v-else-if="!rows.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">Nothing waiting to be destroyed here.</div>
				<template v-else>
					<div class="flex items-center justify-between text-xs text-ink-gray-5">
						<span>Written off, waiting to be destroyed: tick what was destroyed.</span>
						<button class="font-medium text-ink-gray-7" @click="tickAll(!allTicked)">{{ allTicked ? "Untick all" : "Tick all" }}</button>
					</div>
					<ul class="mt-2 divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
						<li v-for="r in rows" :key="r.item_code + (r.batch_no || '')" class="flex items-center gap-3 px-4 py-2.5">
							<Checkbox v-model="r.ticked" size="md" :aria-label="`Destroyed: ${r.item_name || r.item_code}`" />
							<div class="min-w-0 flex-1">
								<div class="truncate text-sm text-ink-gray-9">{{ r.item_name || r.item_code }}</div>
								<div class="truncate text-xs text-ink-gray-5">{{ [r.batch_no, r.expiry_date ? `exp ${date(r.expiry_date)}` : null, `${qty(r.qty)} ${r.uom} here`].filter(Boolean).join(" · ") }}</div>
							</div>
							<QtyStepper v-if="r.ticked" v-model="r.take" :max="r.qty" :label="`Destroyed ${r.item_name}`" />
						</li>
					</ul>
				</template>
			</div>
		</div>
	</template>
	<ActionBar v-if="ctx?.warehouses.length && !done">
		<div class="flex items-center gap-3">
			<div class="min-w-0 flex-1 text-sm">
				<div class="font-medium text-ink-gray-9">{{ chosen.length }} {{ chosen.length === 1 ? "line" : "lines" }} destroyed</div>
				<div class="truncate text-xs" :class="missing ? 'text-ink-red-7' : 'text-ink-gray-5'">{{ missing || "out of stock and off the books" }}</div>
			</div>
			<Button variant="solid" size="md" icon-left="lucide-flame" :loading="busy" :disabled="!ok" @click="go">Record destruction</Button>
		</div>
	</ActionBar>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from "vue";
import { Button, Checkbox, toast } from "frappe-ui";
import ActionBar from "@/components/ActionBar.vue";
import Choice from "@/components/Choice.vue";
import DateField from "@/components/DateField.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import QtyStepper from "@/components/QtyStepper.vue";
import RxLoader from "@/components/RxLoader.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { api, errorText } from "@/api";
import { date, qty } from "@/format";
import { confirmAction, useLeaveGuard } from "@/leave";
import { uploadFile } from "@/upload";

const props = defineProps({ preferred: String }); // the write-off tab's branch target
const M = "rx_ui.api.stock.";
const today = new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
const ctx = ref(null);
const warehouse = ref(null);
const rows = ref([]);
const loading = ref(false);
const busy = ref(false);
const uploading = ref(false);
const error = ref("");
const done = ref(null);
const f = reactive({ date: today, authority: null, reference: "", witnessed: "", certificate: null, note: "" });

onMounted(async () => {
	try {
		ctx.value = await api(M + "destroy_context");
		f.authority = ctx.value.authorities[0] || null;
		const names = ctx.value.warehouses.map((w) => w.name);
		warehouse.value = names.includes(props.preferred) ? props.preferred : names[0] || null;
		await load();
	} catch (e) {
		error.value = errorText(e);
	}
});

async function load() {
	if (!warehouse.value) return;
	loading.value = true;
	try {
		rows.value = (await api(M + "to_destroy", { warehouse: warehouse.value })).map((r) => ({ ...r, ticked: false, take: r.qty }));
	} catch (e) {
		error.value = errorText(e);
	} finally {
		loading.value = false;
	}
}

const allTicked = computed(() => rows.value.length && rows.value.every((r) => r.ticked));
const tickAll = (v) => rows.value.forEach((r) => (r.ticked = v));
const chosen = computed(() => rows.value.filter((r) => r.ticked && Number(r.take) > 0).map((r) => ({ item_code: r.item_code, batch_no: r.batch_no, qty: Math.min(Number(r.take), r.qty) })));
const missing = computed(() => (!chosen.value.length ? "" : !f.date ? "Enter the date" : !f.reference.trim() ? "Enter the authority's reference" : !f.authority ? "Choose the authority" : ""));
const ok = computed(() => chosen.value.length > 0 && !missing.value && !busy.value && !uploading.value);

const dragging = ref(false);
function upload(e) {
	const file = e.target.files?.[0];
	e.target.value = "";
	put(file);
}
function drop(e) {
	dragging.value = false;
	if (!uploading.value) put(e.dataTransfer?.files?.[0]);
}
async function put(file) {
	if (!file) return;
	if (!/^image\/|^application\/pdf$/.test(file.type)) return toast.error("Attach a PDF or an image.");
	uploading.value = true;
	try {
		f.certificate = await uploadFile(file, { isPrivate: true });
	} catch (err) {
		toast.error(err.message);
	} finally {
		uploading.value = false;
	}
}

async function go() {
	if (!ok.value) return;
	const n = chosen.value.length;
	if (!(await confirmAction(`Record ${n} ${n === 1 ? "line" : "lines"} as destroyed?`, `They leave ${warehouse.value} and their value is written off (${f.authority} ${f.reference.trim()}).`, "Record destruction"))) return;
	busy.value = true;
	error.value = "";
	try {
		done.value = await api(M + "destroy", {
			warehouse: warehouse.value,
			lines: chosen.value,
			destruction_date: f.date,
			authority: f.authority,
			reference: f.reference.trim(),
			witnessed_by: f.witnessed || null,
			certificate: f.certificate,
			note: f.note || null,
		});
		toast.success(`${done.value.name}: destruction recorded`);
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}

async function again() {
	done.value = null;
	Object.assign(f, { reference: "", witnessed: "", certificate: null, note: "" });
	await load();
}

useLeaveGuard(() => !done.value && (chosen.value.length > 0 || !!f.reference.trim()));
// the page header's summary and button on a computer (the bar below is a phone's)
defineExpose({ chosen, missing, ok, busy, done, ready: computed(() => !!ctx.value?.warehouses.length), go });
</script>
