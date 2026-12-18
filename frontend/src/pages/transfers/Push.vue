<!-- Send stock straight to another branch (no request): from one of my warehouses, through
     the branch's transit unless told otherwise. For managers of both branches (rx_setup). -->
<template>
	<PageTop title="Send stock" subtitle="To another branch, without a request" back="/transfers?tab=sent">
		<template v-if="ctx && !done" #actions><SendBar :ok="ok" :busy="busy" :count="sending.length" :issues="issues.length" label="Send" @go="send" /></template>
	</PageTop>
	<div class="max-w-3xl px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<div v-if="!ctx && !error" class="text-sm text-ink-gray-5">Loading…</div>
		<SentDone v-if="done" :done="done" :to="toLabel" />

		<template v-else-if="ctx">
			<div v-if="!ctx.warehouses.length" class="rounded-6 border border-outline-amber-2 bg-surface-amber-1 px-3 py-2.5 text-sm text-ink-amber-7">
				Sending stock without a request is for a branch manager of both branches. Ask the other branch to request it instead.
			</div>
			<template v-else>
				<section class="grid gap-3 rounded-6 border border-outline-gray-2 bg-surface-base p-4 sm:grid-cols-2">
					<label class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">From</span>
						<select v-model="from" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm text-ink-gray-9" @change="lines = []">
							<option v-for="w in ctx.warehouses" :key="w.name" :value="w.name">{{ w.label }}</option>
						</select>
					</label>
					<label class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">To</span>
						<select v-model="to" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm text-ink-gray-9">
							<option value="" disabled>Choose a branch</option>
							<option v-for="t in targets" :key="t.value" :value="t.value">{{ t.label }}</option>
						</select>
					</label>
					<label v-if="target?.transit" class="flex items-center gap-2 text-sm text-ink-gray-8">
						<input v-model="transit" type="checkbox" class="size-4" /> Through their transit (they receive it)
					</label>
					<label v-if="ctx.rider && transit && target?.transit" class="flex items-center gap-2 text-sm text-ink-gray-8">
						<input v-model="rider" type="checkbox" class="size-4" /> A rider takes it
					</label>
				</section>

				<div class="relative mt-3">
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

				<div v-if="!lines.length" class="mt-3 rounded-6 border border-dashed border-outline-gray-3 px-4 py-6 text-center text-sm text-ink-gray-5">Scan or search what you're sending.</div>
				<article v-for="row in lines" :key="row.key" class="mt-2 rounded-6 border bg-surface-base p-3" :class="problem(row) ? 'border-outline-red-3' : 'border-outline-gray-2'">
					<div class="flex items-start gap-3">
						<div class="min-w-0 flex-1">
							<div class="text-sm font-medium text-ink-gray-9">{{ row.item_name }}</div>
							<div class="text-xs text-ink-gray-5">{{ row.item_code }} · {{ qty(row.in_stock) }} {{ row.uom }} in stock</div>
						</div>
						<QtyStepper v-model="row.qty" :label="`Quantity of ${row.item_name}`" />
						<button class="size-8 grid place-items-center rounded-4 text-ink-gray-4 hover:text-ink-red-7" aria-label="Remove" @click="lines.splice(lines.indexOf(row), 1)">
							<span class="lucide-trash-2 size-4" />
						</button>
					</div>
					<BatchSelect v-if="row.has_batch_no" v-model="row.batch_no" class="mt-2" :batches="row.batches" :label="`Batch of ${row.item_name}`" :invalid="!row.batch_no" />
					<div v-if="problem(row)" class="mt-1.5 text-xs text-ink-red-7">{{ problem(row) }}</div>
				</article>
			</template>
		</template>
	</div>
	<ActionBar v-if="ctx?.warehouses.length && !done"><SendBar :ok="ok" :busy="busy" :count="sending.length" :issues="issues.length" label="Send" wide @go="send" /></ActionBar>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import { toast } from "frappe-ui";
import ActionBar from "@/components/ActionBar.vue";
import BatchSelect from "@/components/BatchSelect.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import QtyStepper from "@/components/QtyStepper.vue";
import { api, errorText } from "@/api";
import { refreshCounts } from "@/boot";
import { qty } from "@/format";
import { useLeaveGuard } from "@/leave";
import SendBar from "./SendBar.vue";
import SentDone from "./SentDone.vue";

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

onMounted(async () => {
	try {
		ctx.value = await api("rx_ui.api.transfers.push_context");
		from.value = ctx.value.warehouses[0]?.name || null;
	} catch (e) {
		error.value = errorText(e);
	}
});

const fromBranch = computed(() => ctx.value?.warehouses.find((w) => w.name === from.value)?.branch);
const targets = computed(() => (ctx.value?.to || []).filter((t) => t.value !== fromBranch.value && t.shelf));
const target = computed(() => targets.value.find((t) => t.value === to.value));
const toLabel = computed(() => target.value?.label);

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
	const same = lines.value.find((l) => l.item_code === it.item_code);
	if (same) same.qty = (Number(same.qty) || 0) + 1;
	else lines.value.push({ ...it, key: ++seq, qty: 1, batch_no: it.batches[0]?.batch_no || null });
	find.value = "";
	found.value = [];
}

const sending = computed(() => lines.value.filter((l) => Number(l.qty) > 0));
function problem(row) {
	const q = Number(row.qty) || 0;
	if (!q) return "";
	if (row.has_batch_no) {
		if (!row.batch_no) return "Choose the batch";
		const b = row.batches.find((x) => x.batch_no === row.batch_no);
		if (b && q > b.qty + 1e-9) return `Only ${qty(b.qty)} in batch ${b.batch_no}`;
	}
	if (q > row.in_stock + 1e-9) return `Only ${qty(row.in_stock)} in stock`;
	return "";
}
const issues = computed(() => lines.value.map(problem).filter(Boolean));
const ok = computed(() => !!to.value && sending.value.length > 0 && !issues.value.length && !busy.value);

async function send() {
	if (!ok.value) return;
	busy.value = true;
	error.value = "";
	try {
		done.value = await api("rx_ui.api.transfers.push", {
			from_warehouse: from.value,
			to_branch: to.value,
			lines: sending.value.map((l) => ({ item_code: l.item_code, qty: Number(l.qty), batch_no: l.batch_no })),
			through_transit: transit.value && target.value?.transit ? 1 : 0,
			rider: rider.value ? 1 : 0,
		});
		toast.success(`${done.value.name} sent`);
		refreshCounts();
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}

useLeaveGuard(() => lines.value.length > 0 && !done.value);
</script>
