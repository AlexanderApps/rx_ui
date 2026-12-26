<!-- /stock-in: Stock in (a Material Receipt: free or bonus goods, samples, donations — stock
     that comes without a purchase, each line with its batch, expiry and what a unit is worth)
     and Repack (one item and batch broken into another item in the same warehouse; the new
     batch keeps the old one's expiry). rx_ui.api.stock_in. A type switched off in Rx Setup →
     Stock Entry Types says so here. -->
<template>
	<PageTop :menu="false" :desk="tab === 'repack' ? '/app/stock-entry?purpose=Repack' : '/app/stock-entry?purpose=Material%20Receipt'" title="Stock in & repack" :subtitle="tab === 'repack' ? 'One item broken into another' : 'Stock that comes without a purchase'" back="/">
		<template v-if="ctx && !done && on" #actions>
			<div class="text-right text-sm">
				<div class="font-medium text-ink-gray-9">{{ summary }}</div>
				<div class="text-xs" :class="issue ? 'text-ink-red-7' : 'text-ink-gray-5'">{{ issue || hint }}</div>
			</div>
			<Button variant="solid" size="sm" :icon-left="tab === 'repack' ? 'lucide-package-2' : 'lucide-package-plus'" :loading="busy" :disabled="!ok" @click="go">{{ tab === "repack" ? "Repack" : "Bring in" }}</Button>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<PageTabs v-model="tab" :tabs="TABS" label="Stock in or repack" />
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<ListSkeleton v-if="!ctx && !error" :rows="5" end="amount" />

		<section v-else-if="done" class="mx-auto max-w-md pt-6 text-center">
			<div class="mx-auto mb-4 size-14 grid place-items-center rounded-full bg-surface-green-2"><span :class="done.repack ? 'lucide-package-2' : 'lucide-package-plus'" class="size-6 text-ink-green-7" /></div>
			<h2 class="text-lg font-semibold text-ink-gray-9">{{ done.submitted ? (done.repack ? "Repacked" : "In stock") : "Saved for a manager" }}</h2>
			<p class="mt-1 text-sm text-ink-gray-6">{{ done.name }}{{ done.submitted ? `: ${money(done.value, ctx.currency)} of stock in ${whLabel}.` : ": a manager submits it to put it in stock." }}</p>
			<div class="mt-6 flex flex-col gap-2">
				<Button variant="solid" size="md" icon-left="lucide-plus" @click="again">{{ done.repack ? "Repack more" : "Bring in more" }}</Button>
				<RouterLink :to="`/doc/stock-entry/${encodeURIComponent(done.name)}`" class="inline-flex items-center justify-center gap-1.5 py-2 text-sm text-ink-gray-6 hover:text-ink-gray-9"><span class="lucide-file-text size-4" />View {{ done.name }}</RouterLink>
			</div>
		</section>

		<template v-else-if="ctx">
			<div v-if="!on" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-6 text-sm text-ink-gray-6">
				{{ tab === "repack" ? "Repack" : "Stock in (Material Receipt)" }} is switched off for this pharmacy. A manager can add it in Rx Setup → Stock Entry Types.
			</div>
			<div v-else-if="!ctx.warehouses.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-6 text-sm text-ink-gray-6">You have no warehouse to bring stock into.</div>
			<div v-else class="grid items-start gap-x-6 gap-y-4 @3xl:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
				<!-- where, why, from whom -->
				<div class="grid min-w-0 gap-3">
					<label class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">{{ tab === "repack" ? "In" : "Into" }}</span>
						<Choice v-model="warehouse" :options="ctx.warehouses.map((w) => ({ value: w.name, label: w.label }))" label="Warehouse" @change="changeWarehouse" />
					</label>
					<template v-if="tab === 'in'">
						<div>
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">Why</span>
							<div class="flex flex-wrap gap-1.5">
								<button
									v-for="r in ctx.reasons"
									:key="r"
									type="button"
									class="rounded-full border px-2.5 py-1 text-xs"
									:class="reason === r ? 'border-outline-gray-5 bg-surface-gray-3 text-ink-gray-9' : 'border-outline-gray-2 text-ink-gray-6 hover:text-ink-gray-9'"
									@click="setReason(r)"
								>{{ r }}</button>
							</div>
							<p v-if="free" class="mt-1.5 text-xs text-ink-gray-5">Comes in at nothing unless you give it a value: the item's average cost goes down.</p>
						</div>
						<label class="block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">From <span class="font-normal text-ink-gray-5">(optional)</span></span>
							<input v-model="source" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm placeholder:text-ink-gray-4" placeholder="Supplier, rep or donor" />
						</label>
					</template>
					<label class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Note <span class="font-normal text-ink-gray-5">(optional)</span></span>
						<input v-model="note" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm placeholder:text-ink-gray-4" :placeholder="tab === 'repack' ? 'Why it was broken down' : 'Invoice it came with, promotion…'" />
					</label>
					<p v-if="tab === 'in'" class="text-xs text-ink-gray-5">Bought from a supplier? Use <RouterLink to="/receive" class="underline">Receive purchase</RouterLink>. Opening stock goes in a stock count.</p>
					<p v-else class="text-xs text-ink-gray-5">The same item in another unit (a box sold by the strip) needs no repack: that's a unit of measure on the item.</p>
				</div>

				<!-- stock in: the lines -->
				<div v-if="tab === 'in'" class="min-w-0">
					<ScanBox ref="scanBox" placeholder="Scan or search the item coming in" @scan="scanIn" @search="searchIn" />
					<ul v-if="found.length" class="mt-2 divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
						<li v-for="it in found" :key="it.item_code">
							<button type="button" class="w-full px-4 py-2.5 text-left hover:bg-surface-gray-1" @click="addIn(it)">
								<div class="text-sm text-ink-gray-9">{{ it.item_name }}</div>
								<div class="text-xs text-ink-gray-5">{{ it.item_code }} · {{ qty(it.in_stock) }} {{ it.uom }} here</div>
							</button>
						</li>
					</ul>
					<div v-if="!lines.length" class="mt-3 rounded-6 border border-dashed border-outline-gray-3 px-4 py-6 text-center text-sm text-ink-gray-5">Scan what's coming in.</div>
					<article v-for="l in lines" :key="l.key" class="mt-2 rounded-6 border bg-surface-base p-3" :class="lineIssue(l) && l.touched ? 'border-outline-red-3' : 'border-outline-gray-1'">
						<div class="flex items-start gap-3">
							<div class="min-w-0 flex-1">
								<div class="text-sm font-medium text-ink-gray-9">{{ l.item_name }}</div>
								<div class="text-xs text-ink-gray-5">{{ l.item_code }} · {{ qty(l.in_stock) }} {{ l.uom }} here</div>
							</div>
							<QtyStepper v-model="l.qty" :label="`Quantity of ${l.item_name}`" />
							<button type="button" class="size-8 grid place-items-center rounded-4 text-ink-gray-4 hover:text-ink-red-7" aria-label="Remove" @click="lines.splice(lines.indexOf(l), 1)"><span class="lucide-trash-2 size-4" /></button>
						</div>
						<div class="mt-2 grid gap-2 @xl:grid-cols-3">
							<label class="block">
								<span class="mb-1 block text-xs text-ink-gray-5">A unit is worth</span>
								<input v-model="l.rate" inputmode="decimal" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm tabular-nums" :aria-label="`Value of ${l.item_name}`" @blur="l.touched = true" />
							</label>
							<template v-if="l.has_batch_no">
								<label class="block">
									<span class="mb-1 block text-xs text-ink-gray-5">Batch{{ l.auto_batch ? " (optional)" : "" }}</span>
									<input v-model="l.batch_no" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm placeholder:text-ink-gray-4" :placeholder="l.auto_batch ? 'Made for you' : 'On the pack'" @blur="l.touched = true" />
								</label>
								<label class="block">
									<span class="mb-1 block text-xs text-ink-gray-5">Expires</span>
									<DateField v-model="l.expiry_date" :min="today" />
								</label>
							</template>
						</div>
						<div v-if="lineIssue(l) && l.touched" class="mt-1.5 text-xs text-ink-red-7">{{ lineIssue(l) }}</div>
					</article>
				</div>

				<!-- repack: from one item and batch, into others -->
				<div v-else class="grid min-w-0 gap-4">
					<div>
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">From</span>
						<template v-if="!src">
							<ScanBox ref="srcBox" placeholder="Scan or search the item being broken down" @scan="scanSrc" @search="searchSrc" />
							<ul v-if="srcFound.length" class="mt-2 divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
								<li v-for="it in srcFound" :key="it.item_code">
									<button type="button" class="w-full px-4 py-2.5 text-left hover:bg-surface-gray-1" @click="pickSrc(it)">
										<div class="text-sm text-ink-gray-9">{{ it.item_name }}</div>
										<div class="text-xs text-ink-gray-5">{{ it.item_code }} · {{ qty(it.in_stock) }} {{ it.uom }} here</div>
									</button>
								</li>
							</ul>
						</template>
						<article v-else class="rounded-6 border border-outline-gray-3 bg-surface-base p-3">
							<div class="flex items-start gap-3">
								<div class="min-w-0 flex-1">
									<div class="text-sm font-medium text-ink-gray-9">{{ src.item_name }}</div>
									<div class="text-xs text-ink-gray-5">{{ src.item_code }} · {{ qty(srcMax) }} {{ src.uom }} {{ src.has_batch_no ? "in this batch" : "here" }}</div>
								</div>
								<QtyStepper v-model="srcQty" :max="srcMax" :label="`Repacking ${src.item_name}`" />
								<button type="button" class="size-8 grid place-items-center rounded-4 text-ink-gray-4 hover:text-ink-red-7" aria-label="Choose another item" @click="src = null"><span class="lucide-x size-4" /></button>
							</div>
							<BatchSelect v-if="src.has_batch_no" v-model="srcBatch" class="mt-2" :batches="src.batches" :label="`Batch of ${src.item_name}`" :invalid="!srcBatch" @update:model-value="batchChanged" />
						</article>
					</div>
					<div>
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Into</span>
						<ScanBox ref="intoBox" placeholder="Scan or search what it becomes" @scan="scanInto" @search="searchInto" />
						<ul v-if="intoFound.length" class="mt-2 divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
							<li v-for="it in intoFound" :key="it.item_code">
								<button type="button" class="w-full px-4 py-2.5 text-left hover:bg-surface-gray-1" @click="addInto(it)">
									<div class="text-sm text-ink-gray-9">{{ it.item_name }}</div>
									<div class="text-xs text-ink-gray-5">{{ it.item_code }} · {{ qty(it.in_stock) }} {{ it.uom }} here</div>
								</button>
							</li>
						</ul>
						<article v-for="l in into" :key="l.key" class="mt-2 rounded-6 border border-outline-gray-1 bg-surface-base p-3">
							<div class="flex items-start gap-3">
								<div class="min-w-0 flex-1">
									<div class="text-sm font-medium text-ink-gray-9">{{ l.item_name }}</div>
									<div class="text-xs text-ink-gray-5">{{ l.item_code }} · {{ l.uom }}</div>
								</div>
								<QtyStepper v-model="l.qty" :label="`Quantity of ${l.item_name}`" />
								<button type="button" class="size-8 grid place-items-center rounded-4 text-ink-gray-4 hover:text-ink-red-7" aria-label="Remove" @click="into.splice(into.indexOf(l), 1)"><span class="lucide-trash-2 size-4" /></button>
							</div>
							<label v-if="l.has_batch_no" class="mt-2 block">
								<span class="mb-1 block text-xs text-ink-gray-5">Its batch{{ srcExpiry ? ` · expires ${date(srcExpiry)}, as the one it comes from` : "" }}</span>
								<input v-model="l.batch_no" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm placeholder:text-ink-gray-4" :placeholder="l.auto_batch ? 'Made for you' : 'Batch number'" />
							</label>
						</article>
					</div>
				</div>
			</div>
		</template>
	</div>
	<ActionBar v-if="ctx && !done && on && ctx.warehouses.length">
		<div class="flex items-center gap-3">
			<div class="min-w-0 flex-1 text-sm">
				<div class="font-medium text-ink-gray-9">{{ summary }}</div>
				<div class="truncate text-xs" :class="issue ? 'text-ink-red-7' : 'text-ink-gray-5'">{{ issue || hint }}</div>
			</div>
			<Button variant="solid" size="md" :icon-left="tab === 'repack' ? 'lucide-package-2' : 'lucide-package-plus'" :loading="busy" :disabled="!ok" @click="go">{{ tab === "repack" ? "Repack" : "Bring in" }}</Button>
		</div>
	</ActionBar>
</template>

<script setup>
import { computed, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Button, toast } from "frappe-ui";
import ActionBar from "@/components/ActionBar.vue";
import BatchSelect from "@/components/BatchSelect.vue";
import Choice from "@/components/Choice.vue";
import DateField from "@/components/DateField.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTabs from "@/components/PageTabs.vue";
import PageTop from "@/components/PageTop.vue";
import QtyStepper from "@/components/QtyStepper.vue";
import ScanBox from "@/components/ScanBox.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { api, errorText } from "@/api";
import { date, money, qty } from "@/format";
import { confirmAction, useLeaveGuard } from "@/leave";

const M = "rx_ui.api.stock_in.";
const route = useRoute();
const router = useRouter();
const TABS = [
	{ k: "in", l: "Stock in" },
	{ k: "repack", l: "Repack" },
];
const tab = ref(route.query.tab === "repack" ? "repack" : "in");
watch(tab, (t) => router.replace({ query: { ...route.query, tab: t === "repack" ? "repack" : undefined } }));
const today = new Date().toISOString().slice(0, 10);

const ctx = ref(null);
const warehouse = ref(null);
const note = ref("");
const busy = ref(false);
const error = ref("");
const done = ref(null);
let seq = 0;

const on = computed(() => !!ctx.value && (tab.value === "repack" ? ctx.value.repack : ctx.value.receipt));
const whLabel = computed(() => ctx.value?.warehouses.find((w) => w.name === warehouse.value)?.label || "");

onMounted(async () => {
	try {
		ctx.value = await api(M + "context");
		warehouse.value = ctx.value.default;
		reason.value = ctx.value.reasons[0];
	} catch (e) {
		error.value = errorText(e);
	}
});

function changeWarehouse() {
	lines.value = [];
	src.value = null;
	into.value = [];
}

// ---- stock in
const reason = ref("");
const source = ref("");
const lines = ref([]);
const found = ref([]);
const scanBox = ref(null);
const free = computed(() => (ctx.value?.free || []).includes(reason.value));

function setReason(r) {
	const wasFree = free.value;
	reason.value = r;
	if (free.value && !wasFree) lines.value.forEach((l) => (l.rate = 0));
	if (!free.value && wasFree) lines.value.forEach((l) => (!Number(l.rate) ? (l.rate = l.cost) : null));
}

async function find(txt, inStock = 0) {
	if (!txt) return [];
	try {
		return await api(M + "items", { warehouse: warehouse.value, txt, in_stock: inStock });
	} catch (e) {
		error.value = errorText(e);
		return [];
	}
}
async function searchIn(txt) {
	found.value = await find(txt);
}
async function scanIn(code) {
	const got = await find(code);
	if (got.length === 1) addIn(got[0]);
	else found.value = got;
}
function addIn(it) {
	lines.value.push({ ...it, key: ++seq, qty: 1, cost: it.rate, rate: free.value ? 0 : it.rate, batch_no: it.scanned_batch || "", expiry_date: null, touched: false });
	found.value = [];
	scanBox.value?.reset();
}
function lineIssue(l) {
	if (!(Number(l.qty) > 0)) return "Enter the quantity.";
	const r = Number(l.rate);
	if (Number.isNaN(r) || r < 0) return "Enter what a unit is worth.";
	if (r === 0 && !free.value) return "Enter what a unit is worth: only free goods and donations come in at nothing.";
	if (l.has_batch_no && !l.auto_batch && !String(l.batch_no || "").trim()) return "Enter the batch number on the pack.";
	if (l.has_batch_no && l.has_expiry_date && String(l.batch_no || "").trim() && !l.expiry_date) return "Enter the expiry date.";
	return "";
}

// ---- repack
const src = ref(null);
const srcQty = ref(1);
const srcBatch = ref(null);
const srcFound = ref([]);
const into = ref([]);
const intoFound = ref([]);
const srcBox = ref(null);
const intoBox = ref(null);
const srcBatchRow = computed(() => src.value?.batches.find((b) => b.batch_no === srcBatch.value));
const srcMax = computed(() => (src.value?.has_batch_no ? srcBatchRow.value?.qty || 0 : src.value?.in_stock || 0));
const srcExpiry = computed(() => srcBatchRow.value?.expiry_date);

async function searchSrc(txt) {
	srcFound.value = await find(txt, 1);
}
async function scanSrc(code) {
	const got = await find(code, 1);
	if (got.length === 1) pickSrc(got[0]);
	else srcFound.value = got;
}
function pickSrc(it) {
	src.value = it;
	srcQty.value = 1;
	srcBatch.value = it.scanned_batch || it.batches[0]?.batch_no || null;
	srcFound.value = [];
	batchChanged();
}
function batchChanged() {
	into.value.forEach((l) => (l.batch_no = suggest(l)));
}
const suggest = (l) => (l.has_batch_no && !l.auto_batch && srcBatch.value ? `${srcBatch.value}-R` : "");
async function searchInto(txt) {
	intoFound.value = (await find(txt)).filter((i) => i.item_code !== src.value?.item_code);
}
async function scanInto(code) {
	const got = (await find(code)).filter((i) => i.item_code !== src.value?.item_code);
	if (got.length === 1) addInto(got[0]);
	else intoFound.value = got;
}
function addInto(it) {
	const l = { ...it, key: ++seq, qty: 1 };
	l.batch_no = suggest(l);
	into.value.push(l);
	intoFound.value = [];
	intoBox.value?.reset();
}

// ---- both
const summary = computed(() => {
	if (tab.value === "repack") return src.value ? `${qty(srcQty.value)} ${src.value.uom} → ${into.value.length} ${into.value.length === 1 ? "item" : "items"}` : "Choose what's repacked";
	const v = lines.value.reduce((t, l) => t + (Number(l.qty) || 0) * (Number(l.rate) || 0), 0);
	return `${lines.value.length} ${lines.value.length === 1 ? "line" : "lines"} · ${money(v, ctx.value?.currency)}`;
});
const issue = computed(() => {
	if (tab.value === "repack") {
		if (!src.value) return "";
		if (src.value.has_batch_no && !srcBatch.value) return "Choose the batch";
		if (!(Number(srcQty.value) > 0) || Number(srcQty.value) > srcMax.value) return `Up to ${qty(srcMax.value)} ${src.value.uom}`;
		if (!into.value.length) return "Add what it becomes";
		if (into.value.some((l) => !(Number(l.qty) > 0))) return "Enter each quantity";
		if (into.value.some((l) => l.has_batch_no && !l.auto_batch && !String(l.batch_no || "").trim())) return "Enter each batch number";
		return "";
	}
	if (!reason.value) return "Say why";
	const bad = lines.value.filter((l) => lineIssue(l)).length;
	return bad ? `${bad} to fix` : "";
});
const hint = computed(() => (tab.value === "repack" ? `in ${whLabel.value}` : `${reason.value.toLowerCase()} · into ${whLabel.value}`));
const ok = computed(() => !busy.value && !issue.value && (tab.value === "repack" ? !!src.value && into.value.length > 0 : lines.value.length > 0));

async function go() {
	if (!ok.value) return;
	if (tab.value === "repack") {
		const msg = `${qty(srcQty.value)} ${src.value.uom} of ${src.value.item_name}${srcBatch.value ? ` (${srcBatch.value})` : ""} leave stock; ${into.value.map((l) => `${qty(l.qty)} ${l.uom} ${l.item_name}`).join(", ")} come in at the same value.`;
		if (!(await confirmAction("Repack?", msg, "Repack", "gray"))) return;
	}
	busy.value = true;
	error.value = "";
	try {
		if (tab.value === "repack") {
			const r = await api(M + "repack", {
				warehouse: warehouse.value, from_item: src.value.item_code, from_qty: Number(srcQty.value), from_batch: srcBatch.value || null,
				into: into.value.map((l) => ({ item_code: l.item_code, qty: Number(l.qty), batch_no: String(l.batch_no || "").trim() || null })),
				note: note.value.trim(),
			});
			done.value = { ...r, repack: true };
		} else {
			lines.value.forEach((l) => (l.touched = true));
			const r = await api(M + "receive", {
				warehouse: warehouse.value, reason: reason.value, source: source.value.trim(), note: note.value.trim(),
				lines: lines.value.map((l) => ({ item_code: l.item_code, qty: Number(l.qty), rate: Number(l.rate), batch_no: String(l.batch_no || "").trim() || null, expiry_date: l.expiry_date || null })),
			});
			done.value = r;
		}
		toast.success(`${done.value.name}: ${done.value.submitted ? "done" : "saved"}`);
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}
function again() {
	done.value = null;
	lines.value = [];
	into.value = [];
	src.value = null;
	note.value = "";
	source.value = "";
}

useLeaveGuard(() => !done.value && (lines.value.length > 0 || !!src.value));
</script>
