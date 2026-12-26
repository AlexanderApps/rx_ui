<!-- Send stock straight to another branch (no request): from one of my warehouses, through
     the branch's transit unless told otherwise, into its shop or its store (a branch with both
     shows each). For managers of both branches (rx_setup). Or within the branch: to another of
     its warehouses for sale (Stores to Retail), straight. A line in any of the item's units, from
     an area (Auto, or one chosen). Save it as a draft (nothing moves, nobody's told) and finish it
     later (Transfers → Drafts). A saved draft has the Next step card: Send, or Make pick list;
     a batch or area other than suggested makes one too. While it's open it decides what's sent. -->
<template>
	<PageTop
		:menu="false"
		:desk="name ? `/app/stock-entry/${encodeURIComponent(name)}` : '/app/stock-entry?purpose=Material%20Transfer'"
		title="Send stock"
		:subtitle="name ? `Draft ${name}` : 'To another branch or within this one, without a request'"
		:crumbs="[{ label: 'Transfers', to: name ? '/transfers?tab=drafts' : '/transfers?tab=sent' }]"
	>
		<template v-if="ctx && !done && name" #mobile>
			<Button variant="ghost" theme="red" size="md" icon="lucide-trash-2" label="Discard" :disabled="busy || saving" @click="discard" />
		</template>
		<template v-if="ctx && !done" #actions>
			<Button v-if="name" variant="ghost" theme="red" size="sm" icon-left="lucide-trash-2" :disabled="busy || saving" @click="discard">Discard</Button>
			<SendBar v-if="!locked" :ok="ok" :busy="busy" :count="sending.length" :issues="issues.length" label="Send" draftable :can-draft="canDraft" :saving="saving" :pickable="!!ctx.can_pick" :picking="picking" @go="send" @draft="saveDraft" @pick="makePick" />
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<LinesSkeleton v-if="!ctx && !error" look="form" :rows="3" />
		<SentDone v-if="done" :done="done" :to="toLabel" :within="!!target?.within" />

		<template v-else-if="ctx">
			<div v-if="!ctx.warehouses.length" class="rounded-6 border border-outline-amber-2 bg-surface-amber-1 px-3 py-2.5 text-sm text-ink-amber-7">
				Sending stock without a request is for a branch manager of both branches. Ask the other branch to request it instead.
			</div>
			<template v-else>
				<section class="grid gap-3 rounded-6 border border-outline-gray-1 bg-surface-base p-4 sm:grid-cols-2">
					<label class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">From</span>
						<Choice v-model="from" :options="ctx.warehouses.map((w) => ({ value: w.name, label: w.label }))" label="From" @change="lines = []" />
					</label>
					<label class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">To</span>
						<Choice v-model="to" :options="targets" placeholder="Choose where it goes" label="To" />
					</label>
					<Checkbox v-if="target?.transit" v-model="transit" size="md" label="Through their transit (they receive it)" />
					<Checkbox v-if="ctx.rider && transit && target?.transit" v-model="rider" size="md" label="A rider takes it" />
				</section>
				<TransferNext v-if="name" kind="draft" :name="name" :rider="rider" :disabled="!ok || saving" :reload="nk" class="mt-3" @send="send" @make-pick="makePick" @sent="sentPicked" @changed="reloadDraft" />
				<p v-if="locked" class="mt-3 rounded-6 border border-outline-gray-1 bg-surface-gray-1 px-3 py-2.5 text-sm text-ink-gray-6">The lines are on pick list {{ pickList }}: record there what was found on the shelves. To change them here, discard the pick list.</p>

				<div v-if="!locked" class="relative mt-3">
					<div class="flex h-10 items-center gap-2 rounded-4 border border-outline-gray-2 bg-surface-base px-3 focus-within:border-outline-gray-4">
						<span class="lucide-scan-barcode size-4 text-ink-gray-5" />
						<input
							v-model="find"
							class="min-w-0 flex-1 border-0 bg-transparent p-0 text-sm shadow-none focus:outline-none focus:ring-0"
							placeholder="Scan a barcode or search an item in stock"
							autocomplete="off"
							@keydown.enter.prevent="lookup(true)"
							@input="lookup(false)"
						/>
					</div>
					<ul v-if="found.length" class="absolute inset-x-0 z-20 mt-1 max-h-72 overflow-auto rounded-6 border border-outline-gray-2 bg-surface-base py-1 shadow-lg">
						<li v-for="it in found" :key="it.item_code">
							<button class="w-full px-3 py-2 text-left hover:bg-surface-gray-1" @click="add(it)">
								<div class="text-sm text-ink-gray-9">{{ it.item_name }}</div>
								<div class="text-xs text-ink-gray-5">{{ it.item_code }} · {{ qty(it.in_stock) }} {{ it.uom }} in stock</div>
							</button>
						</li>
					</ul>
				</div>

				<div v-if="!lines.length && !locked" class="mt-3 rounded-6 border border-dashed border-outline-gray-3 px-4 py-6 text-center text-sm text-ink-gray-5">Scan or search what you're sending.</div>
				<div v-if="!locked" class="mt-2 grid items-start gap-2 @3xl:grid-cols-2">
					<article v-for="row in lines" :key="row.key" class="rounded-6 border bg-surface-base p-3" :class="problem(row) ? 'border-outline-red-3' : 'border-outline-gray-1'">
						<div class="flex items-start gap-3">
							<div class="min-w-0 flex-1">
								<div class="text-sm font-medium text-ink-gray-9">{{ row.item_name }}</div>
								<div class="text-xs text-ink-gray-5">{{ row.item_code }} · {{ qty(inUnit(row, row.in_stock)) }} {{ row.uom }} in stock</div>
							</div>
							<QtyStepper v-model="row.qty" :label="`Quantity of ${row.item_name}`" />
							<!-- the unit: only when the item has more than one (Tablet, Box of 10…) -->
							<select
								v-if="(row.uoms?.length || 0) > 1"
								:value="row.uom"
								class="h-8 rounded-4 border border-outline-gray-2 bg-surface-base py-0 pe-7 ps-2 text-sm text-ink-gray-8 focus:border-outline-gray-4 focus:outline-none focus:ring-0"
								:aria-label="`Unit of ${row.item_name}`"
								@change="setUnit(row, $event.target.value)"
							>
								<option v-for="u in row.uoms" :key="u.uom" :value="u.uom">{{ unitLabel(u, row.uoms) }}</option>
							</select>
							<button class="size-8 grid place-items-center rounded-4 text-ink-gray-4 hover:text-ink-red-7" aria-label="Remove" @click="lines.splice(lines.indexOf(row), 1)">
								<span class="lucide-trash-2 size-4" />
							</button>
						</div>
						<BatchSelect v-if="row.has_batch_no" v-model="row.batch_no" class="mt-2" :batches="row.batches" :label="`Batch of ${row.item_name}`" :invalid="!row.batch_no" />
						<div v-if="row.areas && row.qty > 0" class="mt-2 flex items-center gap-2">
							<span class="lucide-map-pin size-4 shrink-0 text-ink-gray-5" />
							<Choice v-model="row.area" :options="areaOptions(row)" :label="`Area of ${row.item_name}`" height="8" class="flex-1" />
						</div>
						<div v-if="problem(row)" class="mt-1.5 text-xs text-ink-red-7">{{ problem(row) }}</div>
					</article>
				</div>
			</template>
		</template>
	</div>
	<ActionBar v-if="ctx?.warehouses.length && !done && !locked"><SendBar :ok="ok" :busy="busy" :count="sending.length" :issues="issues.length" label="Send" wide draftable :can-draft="canDraft" :saving="saving" :pickable="!!ctx.can_pick" :picking="picking" @go="send" @draft="saveDraft" @pick="makePick" /></ActionBar>
</template>

<script setup>
import Choice from "@/components/Choice.vue";
import LinesSkeleton from "@/components/skeletons/LinesSkeleton.vue";
import { computed, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Button, Checkbox, toast } from "frappe-ui";
import ActionBar from "@/components/ActionBar.vue";
import BatchSelect from "@/components/BatchSelect.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import QtyStepper from "@/components/QtyStepper.vue";
import { api, errorText } from "@/api";
import { refreshCounts } from "@/boot";
import { qty } from "@/format";
import { confirmAction, useLeaveGuard } from "@/leave";
import SendBar from "./SendBar.vue";
import SentDone from "./SentDone.vue";
import TransferNext from "./TransferNext.vue";
import { AUTO, areaOf, areaOptions, areaProblem } from "./areas.js";

const ctx = ref(null);
const from = ref(null);
const to = ref("");
const transit = ref(true);
const rider = ref(false);
const lines = ref([]);
const find = ref("");
const found = ref([]);
const busy = ref(false);
const error = ref("");
const done = ref(null);
let seq = 0;
let n = 0;
let timer = null;

const route = useRoute();
const router = useRouter();
const name = ref(route.params.name || null); // a draft being finished
const saving = ref(false);
let saved = ""; // what was last saved (or loaded): leaving with changes asks first

onMounted(async () => {
	try {
		ctx.value = await api("rx_ui.api.transfers.push_context");
		from.value = ctx.value.warehouses[0]?.name || null;
		if (name.value) await loadDraft(name.value);
		saved = sig();
	} catch (e) {
		error.value = errorText(e);
	}
});

async function loadDraft(n) {
	const d = await api("rx_ui.api.transfers.push_draft", { name: n });
	from.value = d.from_warehouse;
	transit.value = d.through_transit;
	lines.value = d.lines.map((l) => ({ ...l, key: ++seq, area: l.area || AUTO }));
	pickList.value = d.pick_list;
	// the destination as the list offers it: a warehouse ("wh:…"), or a branch by its name
	const asWh = WH + d.to_warehouse;
	to.value = targets.value.some((t) => t.value === asWh) ? asWh : d.to_branch;
}

// the draft's content, to tell whether it changed since saved
const sig = () => JSON.stringify([from.value, to.value, transit.value, lines.value.map((l) => [l.item_code, Number(l.qty) || 0, l.uom, l.batch_no, areaOf(l)])]);
const canDraft = computed(() => !!from.value && !!to.value && lines.value.length > 0 && !busy.value);

function payload() {
	const picked = (to.value || "").startsWith(WH); // a warehouse (this branch's, or another's shop or store)
	return {
		from_warehouse: from.value,
		to_branch: picked ? null : to.value,
		to_warehouse: picked ? to.value.slice(WH.length) : null,
		lines: sending.value.map((l) => ({ item_code: l.item_code, qty: Number(l.qty), uom: l.uom, batch_no: l.batch_no, area: areaOf(l) })),
		through_transit: transit.value && target.value?.transit ? 1 : 0,
		name: name.value,
	};
}

// a pick list (Stock → Pick lists) of what's saved: changes are saved first. While it's open
// it decides what's sent: the lines here give way to it (the Next step card)
const pickList = ref(null);
const nk = ref(0); // bumps the Next step card
const locked = computed(() => !!pickList.value);
const picking = ref(false);
async function makePick() {
	if (!ok.value) return;
	picking.value = true;
	try {
		if (!name.value || sig() !== saved) await saveDraft(); // the pick list is of the saved draft
		if (!name.value || pickList.value) return; // saving made one (a batch or area changed)
		pickList.value = await api("rx_ui.api.transfers.pick_draft", { name: name.value });
		toast.success(`Pick list ${pickList.value} made`);
		refreshCounts();
		nk.value++;
	} catch (e) {
		error.value = errorText(e);
	} finally {
		picking.value = false;
	}
}
async function reloadDraft() {
	await loadDraft(name.value);
	saved = sig();
	nk.value++;
}
function sentPicked(got) {
	done.value = got;
	saved = sig();
	toast.success(`${got.name} sent`);
}

async function saveDraft() {
	if (!canDraft.value) return;
	saving.value = true;
	error.value = "";
	try {
		const got = await api("rx_ui.api.transfers.push", { ...payload(), draft: 1 });
		saved = sig();
		if (name.value !== got.name) {
			name.value = got.name;
			router.replace(`/transfers/push/${encodeURIComponent(got.name)}`);
		}
		if (got.pick_list) {
			pickList.value = got.pick_list;
			toast.success(`Draft ${got.name} saved, with pick list ${got.pick_list}: a batch or area isn't the suggested one`);
		} else toast.success(`Draft ${got.name} saved`);
		nk.value++;
		refreshCounts();
	} catch (e) {
		error.value = errorText(e);
	} finally {
		saving.value = false;
	}
}

async function discard() {
	if (!name.value || !(await confirmAction("Discard this draft?", `${name.value} is deleted. Nothing had moved.`, "Discard"))) return;
	try {
		await api("rx_ui.api.transfers.discard_push", { name: name.value });
		saved = sig();
		lines.value = [];
		toast.success("Draft discarded");
		router.push("/transfers?tab=drafts");
	} catch (e) {
		error.value = errorText(e);
	}
}

// units: quantities shown and checked in the line's unit (stock is counted in the stock unit)
const factor = (row) => Number(row.conversion_factor) || 1;
const inUnit = (row, stockQty) => (Number(stockQty) || 0) / factor(row);
function setUnit(row, uom) {
	const u = (row.uoms || []).find((x) => x.uom === uom);
	if (!u) return;
	row.uom = u.uom;
	row.conversion_factor = u.factor;
}
function unitLabel(u, all) {
	const f = Number(u.factor) || 1;
	return f === 1 ? u.uom : `${u.uom} (${Number(f.toFixed(3))} ${all[0]?.uom || ""})`;
}

const fromBranch = computed(() => ctx.value?.warehouses.find((w) => w.name === from.value)?.branch);
// within the branch first (another of its warehouses for sale: "wh:" + name), then the other branches
const WH = "wh:";
const targets = computed(() => [
	...((ctx.value?.within || {})[fromBranch.value] || [])
		.filter((w) => w.name !== from.value)
		.map((w) => ({ value: WH + w.name, label: `${w.label} · this branch`, within: true })),
	// another branch: by name when it has one warehouse for sale, else each (its shop, its store)
	...(ctx.value?.to || [])
		.filter((t) => t.value !== fromBranch.value && t.shelf)
		.flatMap((t) => ((t.warehouses || []).length > 1 ? t.warehouses.map((w) => ({ value: WH + w.name, label: w.label, transit: t.transit })) : [t])),
]);
const target = computed(() => targets.value.find((t) => t.value === to.value));
const toLabel = computed(() => target.value?.label?.replace(" · this branch", ""));
// a destination that's gone (From changed): choose again
watch(targets, (list) => {
	if (to.value && !list.some((t) => t.value === to.value)) to.value = null;
});

function lookup(now) {
	clearTimeout(timer);
	const run = async () => {
		const q = find.value.trim();
		const me = ++n;
		if (!q || !from.value) return (found.value = []);
		const got = await api("rx_ui.api.transfers.push_items", { warehouse: from.value, txt: q });
		if (me !== n) return;
		if (now && got.length === 1) return add(got[0]);
		found.value = got;
	};
	if (now) run();
	else timer = setTimeout(run, 250);
}

function add(it) {
	const same = lines.value.find((l) => l.item_code === it.item_code && l.uom === it.uom);
	if (same) same.qty = (Number(same.qty) || 0) + 1;
	else lines.value.push({ ...it, key: ++seq, qty: 1, batch_no: it.batches[0]?.batch_no || null, area: AUTO });
	find.value = "";
	found.value = [];
}

const sending = computed(() => lines.value.filter((l) => Number(l.qty) > 0));
function problem(row) {
	const q = (Number(row.qty) || 0) * factor(row); // in the stock unit, as stock is counted
	if (!q) return "";
	if (row.has_batch_no) {
		if (!row.batch_no) return "Choose the batch";
		const b = row.batches.find((x) => x.batch_no === row.batch_no);
		if (b && q > b.qty + 1e-9) return `Only ${qty(inUnit(row, b.qty))} ${row.uom} in batch ${b.batch_no}`;
	}
	if (q > row.in_stock + 1e-9) return `Only ${qty(inUnit(row, row.in_stock))} ${row.uom} in stock`;
	return areaProblem(row, lines.value);
}
const issues = computed(() => lines.value.map(problem).filter(Boolean));
const ok = computed(() => !!to.value && sending.value.length > 0 && !issues.value.length && !busy.value);

async function send() {
	if (!ok.value) return;
	busy.value = true;
	error.value = "";
	try {
		done.value = await api("rx_ui.api.transfers.push", { ...payload(), rider: rider.value ? 1 : 0 });
		saved = sig();
		toast.success(`${done.value.name} sent`);
		refreshCounts();
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}

useLeaveGuard(() => !done.value && !locked.value && sig() !== saved && lines.value.length > 0);
</script>
