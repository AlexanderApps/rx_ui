<!-- An adjustment (rx_ui.api.adjustments): where, why, and the lines. A line says what's there
     (Set, the default) or adds or removes some (+/-: worked out from the stock when it's
     posted). A batch may be new (its number and expiry). A cost per unit is asked when the item
     has none yet, and for opening stock (?opening=1: items the warehouse has never held).
     Staff save it as a draft; a stock manager posts it. Posted: only to look at. -->
<template>
	<PageTop :menu="false" :title="title" :subtitle="sub" :desk="v?.desk_url || '/app/stock-reconciliation'" :crumbs="[{ label: 'Adjust stock', to: '/adjust' }]">
		<template v-if="editable && name && v?.can_edit" #mobile>
			<Button variant="ghost" theme="red" size="md" icon="lucide-trash-2" label="Discard" :disabled="!!busy" @click="discard" />
		</template>
		<template v-if="editable" #actions>
			<Button v-if="name && v?.can_edit" variant="ghost" theme="red" size="sm" icon-left="lucide-trash-2" :disabled="busy" @click="discard">Discard</Button>
			<div class="text-right text-sm">
				<div class="font-medium text-ink-gray-9">{{ summary }}</div>
				<div class="text-xs" :class="issues.length ? 'text-ink-red-7' : 'text-ink-gray-5'">{{ issues.length ? `${issues.length} to fix` : valueLine }}</div>
			</div>
			<Button :variant="ctx?.can_post ? 'subtle' : 'solid'" size="sm" icon-left="lucide-save" :loading="busy === 'save'" :disabled="!ok || !!busy" @click="save(false)">Save draft</Button>
			<Button v-if="ctx?.can_post" variant="solid" size="sm" icon-left="lucide-check" :loading="busy === 'post'" :disabled="!ok || !!busy" @click="save(true)">Post</Button>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<ListSkeleton v-if="!ctx && !error" :rows="5" end="amount" />

		<!-- posted: what it changed -->
		<template v-else-if="v && !v.draft">
			<p class="mb-3 text-sm text-ink-gray-6">
				{{ v.warehouse_label }} · posted {{ date(v.posted_on.slice(0, 10)) }} {{ v.posted_on.slice(11) }} · made by {{ v.made_by }}<span v-if="v.note"> · “{{ v.note }}”</span>
			</p>
			<ul class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<li v-for="(l, i) in v.lines" :key="i" class="flex items-center gap-3 px-4 py-2.5 text-sm">
					<div class="min-w-0 flex-1">
						<div class="truncate font-medium text-ink-gray-9">{{ l.item_name }}</div>
						<div class="truncate text-xs text-ink-gray-5">{{ l.item_code }}<span v-if="l.batch_no"> · batch {{ l.batch_no }}</span></div>
					</div>
					<span class="shrink-0 tabular-nums text-ink-gray-6">{{ qty(l.now) }} → <span class="font-medium text-ink-gray-9">{{ qty(l.target) }}</span> {{ l.uom }}</span>
					<span class="w-20 shrink-0 text-right tabular-nums" :class="l.difference < 0 ? 'text-ink-red-7' : 'text-ink-green-7'">{{ l.difference > 0 ? "+" : "" }}{{ qty(l.difference) }}</span>
				</li>
			</ul>
			<p class="mt-3 text-right text-sm text-ink-gray-7">Value changed: <span class="font-medium tabular-nums">{{ signed(v.difference) }}</span></p>
		</template>

		<template v-else-if="ctx">
			<div v-if="!ctx.warehouses.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-6 text-sm text-ink-gray-6">You have no warehouse to adjust.</div>
			<div v-else class="grid items-start gap-x-6 gap-y-4 @3xl:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
				<!-- where, why, a note -->
				<section class="grid min-w-0 gap-3 @xl:grid-cols-2 @3xl:grid-cols-1">
					<label class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Warehouse</span>
						<Choice v-model="warehouse" :options="ctx.warehouses.map((w) => ({ value: w.name, label: w.label }))" label="Warehouse" :disabled="lines.length > 0" @change="found = []" />
					</label>
					<label class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Why</span>
						<div v-if="opening" class="flex h-9 items-center rounded-4 bg-surface-gray-2 px-2.5 text-sm text-ink-gray-8">Opening stock</div>
						<Choice v-else v-model="reason" :options="ctx.reasons.map((r) => ({ value: r, label: r }))" label="Why" placeholder="Choose why" />
					</label>
					<label class="block @xl:col-span-2 @3xl:col-span-1">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Note{{ reason === "Other" ? "" : " (optional)" }}</span>
						<textarea v-model="note" rows="2" class="w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 py-1.5 text-sm" :class="needNote ? 'border-outline-red-3' : ''" :placeholder="reason === 'Other' ? 'Say why' : opening ? 'e.g. moved from the old system' : 'e.g. found behind the shelf'" />
					</label>
					<p class="text-xs text-ink-gray-5 @xl:col-span-2 @3xl:col-span-1">
						{{ opening ? "Starting quantities and costs for items this warehouse has never held." : "Set what's there, or add or remove some. A +/- line is worked out from the stock when it's posted, so sales in between aren't undone." }}
						{{ ctx.can_post ? "" : "A stock manager posts it." }}
					</p>
				</section>

				<!-- the lines -->
				<section class="min-w-0">
					<ScanBox ref="scanBox" :placeholder="opening ? 'Scan or search an item this warehouse has never held' : 'Scan an item (or its batch), or type its name'" @scan="scan" @search="search" />
					<ul v-if="found.length" class="mt-2 divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
						<li v-for="it in found" :key="it.item_code">
							<button class="w-full px-4 py-2.5 text-left hover:bg-surface-gray-1" @click="add(it)">
								<div class="text-sm text-ink-gray-9">{{ it.item_name }}</div>
								<div class="text-xs text-ink-gray-5">{{ it.item_code }} · {{ qty(it.in_stock) }} {{ it.uom }} here</div>
							</button>
						</li>
					</ul>
					<div v-if="!lines.length" class="mt-3 rounded-6 border border-dashed border-outline-gray-3 px-4 py-6 text-center text-sm text-ink-gray-5">
						{{ opening ? "Scan the items to load." : "Scan what needs correcting." }}
					</div>
					<article v-for="row in lines" :key="row.key" class="mt-2 rounded-6 border bg-surface-base p-3" :class="problem(row) ? 'border-outline-red-3' : 'border-outline-gray-1'">
						<div class="flex items-start gap-3">
							<div class="min-w-0 flex-1">
								<div class="text-sm font-medium text-ink-gray-9">{{ row.item_name }}</div>
								<div class="text-xs text-ink-gray-5">{{ row.item_code }} · {{ qty(here(row)) }} {{ row.uom }} here{{ row.has_batch_no && !row.batch_no && !row.new_batch ? " (choose the batch)" : "" }}</div>
							</div>
							<button class="size-8 grid place-items-center rounded-4 text-ink-gray-4 hover:text-ink-red-7" aria-label="Remove" @click="lines.splice(lines.indexOf(row), 1)">
								<span class="lucide-trash-2 size-4" />
							</button>
						</div>
						<!-- the batch: one held here, or a new one -->
						<template v-if="row.has_batch_no">
							<BatchSelect v-if="!row.new_batch" v-model="row.batch_no" class="mt-2" :batches="row.batches" :label="`Batch of ${row.item_name}`" :invalid="!row.batch_no" />
							<div v-else class="mt-2 grid grid-cols-2 gap-2">
								<input v-model="row.batch_no" class="h-9 rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="New batch number" :aria-label="`New batch of ${row.item_name}`" />
								<DateField v-model="row.expiry_date" placeholder="Expiry date" />
							</div>
							<button v-if="!opening && (row.new_batch ? row.batches.length : true)" class="mt-1 text-xs text-ink-gray-6 hover:text-ink-gray-9" @click="toggleNew(row)">{{ row.new_batch ? "Pick a batch held here" : "+ A new batch" }}</button>
						</template>
						<!-- how much -->
						<div class="mt-2 flex flex-wrap items-center gap-2">
							<div v-if="!opening" class="flex rounded-4 bg-surface-gray-2 p-0.5 text-xs" role="tablist" :aria-label="`How for ${row.item_name}`">
								<button v-for="m in MODES" :key="m.k" role="tab" :aria-selected="row.mode === m.k" class="rounded-3 px-2.5 py-1.5" :class="row.mode === m.k ? 'bg-surface-base text-ink-gray-9 shadow-sm' : 'text-ink-gray-6'" @click="setMode(row, m.k)">{{ m.l }}</button>
							</div>
							<template v-if="row.mode === 'change' && !opening">
								<div class="flex rounded-4 bg-surface-gray-2 p-0.5 text-xs">
									<button v-for="s in ['Add', 'Remove']" :key="s" class="rounded-3 px-2.5 py-1.5" :class="row.sign === s ? 'bg-surface-base text-ink-gray-9 shadow-sm' : 'text-ink-gray-6'" @click="row.sign = s">{{ s }}</button>
								</div>
								<QtyStepper v-model="row.change" :label="`${row.sign} ${row.item_name}`" />
							</template>
							<template v-else>
								<span class="text-xs text-ink-gray-6">{{ opening ? "Quantity" : "What's there" }}</span>
								<QtyStepper v-model="row.qty" :label="`What's there of ${row.item_name}`" />
							</template>
							<span v-if="!opening && diff(row)" class="ml-auto text-sm tabular-nums" :class="diff(row) < 0 ? 'text-ink-red-7' : 'text-ink-green-7'">{{ diff(row) > 0 ? "+" : "" }}{{ qty(diff(row)) }} {{ row.uom }}</span>
						</div>
						<!-- the cost: opening stock, or an item with none yet -->
						<label v-if="needsCost(row)" class="mt-2 flex items-center gap-2">
							<span class="text-xs text-ink-gray-6">Cost per {{ row.uom }}</span>
							<input v-model="row.rate" inputmode="decimal" class="h-8 w-32 rounded-4 border bg-surface-base px-2.5 text-right text-sm tabular-nums" :class="Number(row.rate) > 0 ? 'border-outline-gray-2' : 'border-outline-red-3'" placeholder="0.00" :aria-label="`Cost per unit of ${row.item_name}`" />
							<span v-if="!opening" class="text-xs text-ink-gray-5">it has no cost yet</span>
						</label>
						<div v-if="problem(row)" class="mt-1.5 text-xs text-ink-red-7">{{ problem(row) }}</div>
					</article>
				</section>
			</div>
		</template>
	</div>
	<ActionBar v-if="editable && ctx?.warehouses.length">
		<div class="flex items-center gap-2">
			<div class="min-w-0 flex-1 text-sm">
				<div class="font-medium text-ink-gray-9">{{ summary }}</div>
				<div class="truncate text-xs" :class="issues.length ? 'text-ink-red-7' : 'text-ink-gray-5'">{{ issues.length ? `${issues.length} to fix` : valueLine }}</div>
			</div>
			<Button :variant="ctx?.can_post ? 'subtle' : 'solid'" size="md" :loading="busy === 'save'" :disabled="!ok || !!busy" @click="save(false)">Save</Button>
			<Button v-if="ctx?.can_post" variant="solid" size="md" :loading="busy === 'post'" :disabled="!ok || !!busy" @click="save(true)">Post</Button>
		</div>
	</ActionBar>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Button, toast } from "frappe-ui";
import ActionBar from "@/components/ActionBar.vue";
import BatchSelect from "@/components/BatchSelect.vue";
import Choice from "@/components/Choice.vue";
import DateField from "@/components/DateField.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import QtyStepper from "@/components/QtyStepper.vue";
import ScanBox from "@/components/ScanBox.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { api, errorText } from "@/api";
import { refreshCounts } from "@/boot";
import { date, money, qty } from "@/format";
import { confirmAction, useLeaveGuard } from "@/leave";

const M = "rx_ui.api.adjustments.";
const MODES = [
	{ k: "set", l: "Set" },
	{ k: "change", l: "+/-" },
];
const route = useRoute();
const router = useRouter();
const name = ref(route.params.name && route.params.name !== "new" ? route.params.name : null);
const ctx = ref(null);
const v = ref(null); // a saved adjustment
const warehouse = ref(null);
const reason = ref(null);
const note = ref("");
const lines = ref([]);
const found = ref([]);
const busy = ref("");
const error = ref("");
const scanBox = ref(null);
let seq = 0;
let saved = "";

const opening = computed(() => (v.value ? v.value.opening : route.query.opening === "1"));
const editable = computed(() => !!ctx.value && (!v.value || (v.value.draft && v.value.can_edit)));
const title = computed(() => (opening.value ? "Opening stock" : name.value ? `Adjustment ${name.value}` : "New adjustment"));
const sub = computed(() =>
	v.value ? (v.value.draft ? `Draft · made by ${v.value.made_by}` : `Posted · ${v.value.reason}`) : opening.value ? "Starting quantities and costs" : "Set what's there, or add or remove some",
);
const signed = (x) => (x > 0 ? `+${money(x)}` : money(x || 0));

onMounted(async () => {
	try {
		ctx.value = await api(M + "context");
		warehouse.value = ctx.value.default;
		if (name.value) await load();
		saved = sig();
	} catch (e) {
		error.value = errorText(e);
	}
});

async function load() {
	v.value = await api(M + "adjustment", { name: name.value });
	warehouse.value = v.value.warehouse;
	reason.value = v.value.opening ? null : v.value.reason;
	note.value = v.value.note || "";
	if (!v.value.draft) return;
	// a draft to finish: each line as it was entered, with what's there now
	const items = await Promise.all(v.value.lines.map((l) => api(M + "items", { warehouse: warehouse.value, txt: l.item_code, opening: 0 }).then((r) => r.find((x) => x.item_code === l.item_code))));
	lines.value = v.value.lines.map((l, i) => {
		const it = items[i] || { item_code: l.item_code, item_name: l.item_name, uom: l.uom, has_batch_no: l.has_batch_no, batches: [], in_stock: l.now, rate: 0 };
		const held = !l.batch_no || it.batches.some((b) => b.batch_no === l.batch_no);
		return {
			...it,
			key: ++seq,
			cost_now: it.rate,
			batch_no: l.batch_no,
			new_batch: !held,
			expiry_date: l.expiry_date,
			mode: l.mode,
			qty: l.mode === "set" ? l.qty : here({ ...it, batch_no: l.batch_no }),
			sign: (l.change || 0) < 0 ? "Remove" : "Add",
			change: Math.abs(l.change || 0),
			rate: l.rate || "",
		};
	});
}

// ---- adding items
async function scan(code) {
	const got = await search(code, true);
	if (got?.length === 1) add(got[0]);
}
async function search(txt, scanned = false) {
	if (!txt) return (found.value = []);
	try {
		const got = await api(M + "items", { warehouse: warehouse.value, txt, opening: opening.value ? 1 : 0 });
		found.value = scanned && got.length === 1 ? [] : got;
		if (!got.length) toast.warning(opening.value ? "Nothing found that this warehouse has never held" : "Nothing found");
		return got;
	} catch (e) {
		error.value = errorText(e);
		return null;
	}
}
function add(it) {
	const batch = it.scanned_batch || (it.batches.length === 1 ? it.batches[0].batch_no : null);
	const fresh = opening.value || (it.has_batch_no && !it.batches.length); // nothing held: a new batch
	// cost_now: the item's cost per unit here now; rate: one typed in (when there's none)
	const row = { ...it, key: ++seq, cost_now: it.rate, batch_no: fresh ? "" : batch, new_batch: it.has_batch_no && fresh, expiry_date: null, mode: "set", sign: "Add", change: 1, rate: "" };
	row.qty = opening.value ? 1 : here(row);
	lines.value.push(row);
	found.value = [];
	scanBox.value?.reset();
}
function toggleNew(row) {
	row.new_batch = !row.new_batch;
	row.batch_no = row.new_batch ? "" : row.batches.length === 1 ? row.batches[0].batch_no : null;
	row.qty = here(row);
}
function setMode(row, m) {
	row.mode = m;
	if (m === "set") row.qty = here(row);
}

// ---- what a line does
function here(row) {
	if (!row.has_batch_no) return row.in_stock || 0;
	if (!row.batch_no || row.new_batch) return 0;
	return row.batches.find((b) => b.batch_no === row.batch_no)?.qty || 0;
}
function diff(row) {
	if (row.mode === "change" && !opening.value) return (row.sign === "Remove" ? -1 : 1) * (Number(row.change) || 0);
	return (Number(row.qty) || 0) - here(row);
}
// a cost per unit: for opening stock, and when stock goes up on an item with no cost yet
const needsCost = (row) => opening.value || (diff(row) > 0 && !(Number(row.cost_now) > 0));
function problem(row) {
	if (row.has_batch_no) {
		if (!row.batch_no) return row.new_batch ? "Enter the new batch number" : "Choose the batch";
		if (row.new_batch && row.has_expiry && !row.expiry_date) return "Enter the new batch's expiry date";
		if (lines.value.some((x) => x !== row && x.item_code === row.item_code && x.batch_no === row.batch_no)) return "This batch is on two lines";
	} else if (lines.value.some((x) => x !== row && x.item_code === row.item_code)) return "This item is on two lines";
	if (row.mode === "change" && !opening.value) {
		if (!(Number(row.change) > 0)) return "Enter how many";
		if (row.sign === "Remove" && Number(row.change) > here(row) + 1e-9) return `Only ${qty(here(row))} here`;
	} else if (opening.value && !(Number(row.qty) > 0)) return "Enter the quantity";
	if (needsCost(row) && !(Number(row.rate) > 0)) return opening.value ? "Enter the cost per unit" : "It has no cost yet: enter the cost per unit";
	return "";
}

const changing = computed(() => lines.value.filter((r) => opening.value || diff(r) !== 0));
const issues = computed(() => lines.value.map(problem).filter(Boolean));
const needNote = computed(() => reason.value === "Other" && !note.value.trim());
const ok = computed(() => !!warehouse.value && (opening.value || !!reason.value) && !needNote.value && changing.value.length > 0 && !issues.value.length);
const summary = computed(() => `${changing.value.length} ${changing.value.length === 1 ? "line" : "lines"} change`);
const value = computed(() => changing.value.reduce((s, r) => s + diff(r) * (Number(r.rate) || Number(r.cost_now) || 0), 0));
const valueLine = computed(() => (!reason.value && !opening.value ? "choose why" : needNote.value ? "say why in the note" : opening.value ? "opening stock" : `about ${signed(value.value)}`));

function payload() {
	return changing.value.map((r) => ({
		item_code: r.item_code,
		batch_no: r.batch_no || null,
		new_batch: r.new_batch ? 1 : 0,
		expiry_date: r.new_batch ? r.expiry_date : null,
		mode: opening.value ? "set" : r.mode,
		qty: Number(r.qty) || 0,
		change: (r.sign === "Remove" ? -1 : 1) * (Number(r.change) || 0),
		rate: Number(r.rate) || null,
	}));
}
const sig = () => JSON.stringify([warehouse.value, reason.value, note.value, payload()]);

async function save(post) {
	if (!ok.value) return;
	if (post && !(await confirmAction("Post this adjustment?", `Stock in ${ctx.value.warehouses.find((w) => w.name === warehouse.value)?.label} changes now (${changing.value.length} ${changing.value.length === 1 ? "line" : "lines"}).`, "Post", "gray"))) return;
	busy.value = post ? "post" : "save";
	error.value = "";
	try {
		const got = await api(M + "save", {
			warehouse: warehouse.value,
			reason: opening.value ? "" : reason.value,
			note: note.value || null,
			lines: payload(),
			name: name.value,
			opening: opening.value ? 1 : 0,
			post: post ? 1 : 0,
		});
		saved = sig();
		toast.success(got.posted ? `${got.name} posted` : ctx.value.can_post ? `${got.name} saved` : `${got.name} saved for a stock manager to post`);
		refreshCounts();
		name.value = got.name;
		await router.replace(`/adjust/${encodeURIComponent(got.name)}`);
		await load();
		saved = sig();
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = "";
	}
}

async function discard() {
	if (!(await confirmAction(`Discard ${name.value}?`, "Nothing has changed in stock. The draft is deleted.", "Discard"))) return;
	busy.value = "discard";
	try {
		await api(M + "discard", { name: name.value });
		saved = sig();
		refreshCounts();
		toast.success(`${name.value} discarded`);
		router.replace("/adjust");
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = "";
	}
}

useLeaveGuard(() => editable.value && lines.value.length > 0 && sig() !== saved);
</script>
