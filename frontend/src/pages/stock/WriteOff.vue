<!-- Write off: expired batches (listed, ticked) or damaged stock (scanned) out of a shelf
     warehouse into the branch's Expired-Damaged (rx_stock's Expired / Damaged entries). To
     destroy (DestroyPanel): what waits there, recorded as destroyed with the authority's
     reference (rx_stock's Destroyed entry), when its value leaves the books. -->
<template>
	<PageTop :menu="false" :desk="tab === 'destroy' ? '/app/stock-entry?stock_entry_type=Destroyed' : `/app/stock-entry?stock_entry_type=${reason}`" title="Write off" :subtitle="sub" back="/">
		<template v-if="tab === 'destroy' && destroyer?.ready && !destroyer?.done" #actions>
			<div class="text-right text-sm">
				<div class="font-medium text-ink-gray-9">{{ destroyer.chosen.length }} {{ destroyer.chosen.length === 1 ? "line" : "lines" }} destroyed</div>
				<div class="text-xs" :class="destroyer.missing ? 'text-ink-red-7' : 'text-ink-gray-5'">{{ destroyer.missing || "out of stock and off the books" }}</div>
			</div>
			<Button variant="solid" size="sm" icon-left="lucide-flame" :loading="destroyer.busy" :disabled="!destroyer.ok" @click="destroyer.go()">Record destruction</Button>
		</template>
		<template v-else-if="ctx && !done && tab === 'write-off'" #actions>
			<div class="text-right text-sm">
				<div class="font-medium text-ink-gray-9">{{ chosen.length }} {{ chosen.length === 1 ? "line" : "lines" }}</div>
				<div class="text-xs" :class="issues.length ? 'text-ink-red-7' : 'text-ink-gray-5'">{{ issues.length ? `${issues.length} to fix` : (toLabel ? `to ${toLabel}` : 'nowhere to put it') }}</div>
			</div>
			<Button variant="solid" size="sm" icon-left="lucide-archive-x" :loading="busy" :disabled="!ok" @click="go">Write off</Button>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<PageTabs v-model="tab" :tabs="TABS" label="Write off" />
		<DestroyPanel v-if="tab === 'destroy'" ref="destroyer" :preferred="target" />
		<template v-else>
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<ListSkeleton v-if="!ctx && !error" :rows="6" end="amount" />

		<section v-if="done" class="mx-auto max-w-md pt-6 text-center">
			<div class="mx-auto mb-4 size-14 grid place-items-center rounded-full bg-surface-green-2"><span class="lucide-archive-x size-6 text-ink-green-7" /></div>
			<h2 class="text-lg font-semibold text-ink-gray-9">{{ done.submitted ? "Written off" : "Saved for a manager" }}</h2>
			<p class="mt-1 text-sm text-ink-gray-6">{{ done.name }}: into {{ done.to }}.{{ done.submitted ? "" : " A manager submits it to take it out of stock." }}</p>
			<div class="mt-6 flex flex-col gap-2">
				<Button variant="solid" size="md" icon-left="lucide-plus" @click="again">Write off more</Button>
				<RouterLink v-if="canReturn" to="/supplier-return" class="inline-flex items-center justify-center gap-1.5 py-2 text-sm text-ink-gray-6 hover:text-ink-gray-9"><span class="lucide-package-minus size-4" />Return it to the supplier</RouterLink>
				<a :href="done.desk_url" class="inline-flex items-center justify-center gap-1.5 py-2 text-sm text-ink-gray-6 hover:text-ink-gray-9"><span class="lucide-external-link size-4" />Open {{ done.name }} in the desk</a>
			</div>
		</section>

		<template v-else-if="ctx">
			<div v-if="!ctx.warehouses.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-6 text-sm text-ink-gray-6">You have no shelf warehouse to write off from.</div>
			<template v-else>
				<!-- wide: where from, why and a note on the left; what comes off on the right -->
				<div class="grid items-start gap-x-6 gap-y-4 @3xl:grid-cols-[minmax(0,2fr)_minmax(0,3fr)] @3xl:grid-rows-[auto_1fr]">
					<div class="min-w-0 @3xl:col-start-1 @3xl:row-start-1">
						<div class="grid gap-3 @xl:grid-cols-2 @3xl:grid-cols-1">
							<label class="block">
								<span class="mb-1 block text-xs font-medium text-ink-gray-6">From</span>
								<Choice v-model="warehouse" :options="ctx.warehouses.map((w) => ({ value: w.name, label: w.label }))" label="From" @change="changeWarehouse" />
							</label>
							<div>
								<span class="mb-1 block text-xs font-medium text-ink-gray-6">Why</span>
								<div class="flex rounded-4 bg-surface-gray-2 p-0.5 text-sm" role="tablist">
									<button
										v-for="r in ['Expired', 'Damaged']"
										:key="r"
										role="tab"
										:aria-selected="reason === r"
										class="flex-1 rounded-3 px-2 py-1.5"
										:class="reason === r ? 'bg-surface-base text-ink-gray-9 shadow-sm' : 'text-ink-gray-6'"
										@click="setReason(r)"
									>{{ r }}</button>
								</div>
							</div>
						</div>
						<div v-if="!target" class="mt-3 rounded-6 border border-outline-amber-2 bg-surface-amber-1 px-3 py-2.5 text-sm text-ink-amber-7">
							This warehouse's branch has no Expired-Damaged warehouse to write off into.
						</div>
					</div>
					<div class="min-w-0 @3xl:col-start-2 @3xl:row-span-2 @3xl:row-start-1">
						<template v-if="reason === 'Expired'">
							<RxLoader v-if="loading" compact />
							<div v-else-if="!expired.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">No expired stock here.</div>
							<template v-else>
								<div class="flex items-center justify-between text-xs text-ink-gray-5">
									<span>Expired batches still on the shelf: tick what you're taking off.</span>
									<button class="font-medium text-ink-gray-7" @click="tickAll(!allTicked)">{{ allTicked ? "Untick all" : "Tick all" }}</button>
								</div>
								<ul class="mt-2 divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
									<li v-for="e in expired" :key="e.item_code + e.batch_no">
										<label class="flex cursor-pointer items-center gap-3 px-4 py-2.5">
											<Checkbox v-model="e.ticked" size="md" :aria-label="`Write off ${e.batch_no}`" />
											<div class="min-w-0 flex-1">
												<div class="truncate text-sm text-ink-gray-9">{{ e.item_name || e.item_code }}</div>
												<div class="truncate text-xs text-ink-gray-5">{{ e.batch_no }} · expired {{ date(e.expiry_date) }}</div>
											</div>
											<span class="text-sm tabular-nums text-ink-gray-9">{{ qty(e.qty) }} <span class="text-xs text-ink-gray-5">{{ e.uom }}</span></span>
										</label>
									</li>
								</ul>
							</template>
						</template>

						<template v-else>
							<ScanBox ref="scanBox" placeholder="Scan the damaged item (or its batch), or type its name" @scan="scanDamaged" @search="searchDamaged" />
							<ul v-if="found.length" class="mt-2 divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
								<li v-for="it in found" :key="it.item_code">
									<button class="w-full px-4 py-2.5 text-left hover:bg-surface-gray-1" @click="addDamaged(it)">
										<div class="text-sm text-ink-gray-9">{{ it.item_name }}</div>
										<div class="text-xs text-ink-gray-5">{{ it.item_code }} · {{ qty(it.in_stock) }} {{ it.uom }} here</div>
									</button>
								</li>
							</ul>
							<div v-if="!damaged.length" class="mt-3 rounded-6 border border-dashed border-outline-gray-3 px-4 py-6 text-center text-sm text-ink-gray-5">Scan what's damaged.</div>
							<article v-for="row in damaged" :key="row.key" class="mt-2 rounded-6 border bg-surface-base p-3" :class="problem(row) ? 'border-outline-red-3' : 'border-outline-gray-1'">
								<div class="flex items-start gap-3">
									<div class="min-w-0 flex-1">
										<div class="text-sm font-medium text-ink-gray-9">{{ row.item_name }}</div>
										<div class="text-xs text-ink-gray-5">{{ row.item_code }} · {{ qty(row.in_stock) }} {{ row.uom }} here</div>
									</div>
									<QtyStepper v-model="row.qty" :label="`Damaged ${row.item_name}`" />
									<button class="size-8 grid place-items-center rounded-4 text-ink-gray-4 hover:text-ink-red-7" aria-label="Remove" @click="damaged.splice(damaged.indexOf(row), 1)">
										<span class="lucide-trash-2 size-4" />
									</button>
								</div>
								<BatchSelect v-if="row.has_batch_no" v-model="row.batch_no" class="mt-2" :batches="row.batches" :label="`Batch of ${row.item_name}`" :invalid="!row.batch_no" />
								<div v-if="problem(row)" class="mt-1.5 text-xs text-ink-red-7">{{ problem(row) }}</div>
							</article>
						</template>
					</div>
					<div class="min-w-0 @3xl:col-start-1 @3xl:row-start-2">
						<label class="block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">Note</span>
							<input v-model="note" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="Optional: what happened" />
						</label>
						<button type="button" class="mt-4 block text-sm text-ink-gray-6 hover:text-ink-gray-9" @click="tab = 'destroy'">Written-off stock destroyed? Record it under To destroy →</button>
					</div>
				</div>
			</template>
		</template>
		</template>
	</div>
	<ActionBar v-if="ctx?.warehouses.length && !done && tab === 'write-off'">
		<div class="flex items-center gap-3">
			<div class="min-w-0 flex-1 text-sm">
				<div class="font-medium text-ink-gray-9">{{ chosen.length }} {{ chosen.length === 1 ? "line" : "lines" }} · {{ reason.toLowerCase() }}</div>
				<div class="truncate text-xs" :class="issues.length ? 'text-ink-red-7' : 'text-ink-gray-5'">{{ issues.length ? `${issues.length} to fix` : (toLabel ? `to ${toLabel}` : 'nowhere to put it') }}</div>
			</div>
			<Button variant="solid" size="md" icon-left="lucide-archive-x" :loading="busy" :disabled="!ok" @click="go">Write off</Button>
		</div>
	</ActionBar>
</template>

<script setup>
import Choice from "@/components/Choice.vue";
import PageTabs from "@/components/PageTabs.vue";
import RxLoader from "@/components/RxLoader.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import DestroyPanel from "./DestroyPanel.vue";
import { computed, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { bootNow } from "@/boot";
import { Button, Checkbox, toast } from "frappe-ui";
import ActionBar from "@/components/ActionBar.vue";
import BatchSelect from "@/components/BatchSelect.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import QtyStepper from "@/components/QtyStepper.vue";
import ScanBox from "@/components/ScanBox.vue";
import { api, errorText } from "@/api";
import { refreshCounts } from "@/boot";
import { date, qty } from "@/format";
import { confirmAction, useLeaveGuard } from "@/leave";

const M = "rx_ui.api.stock.";
const route = useRoute();
// written-off stock can still go back to its supplier
const canReturn = (bootNow()?.actions || []).some((a) => a.key === "supplier-return");
const router = useRouter();
const TABS = [
	{ k: "write-off", l: "Write off" },
	{ k: "destroy", l: "To destroy" },
];
const tab = ref(route.query.tab === "destroy" ? "destroy" : "write-off");
const destroyer = ref(null);
watch(tab, (t) => router.replace({ query: { ...route.query, tab: t === "destroy" ? "destroy" : undefined } }));
const ctx = ref(null);
const warehouse = ref(null);
const reason = ref("Expired");
const expired = ref([]);
const damaged = ref([]);
const found = ref([]);
const note = ref("");
const busy = ref(false);
const loading = ref(false);
const error = ref("");
const done = ref(null);
const scanBox = ref(null);
let seq = 0;

const target = computed(() => ctx.value?.warehouses.find((w) => w.name === warehouse.value)?.to);
const toLabel = computed(() => (target.value || "").replace(/ - [^-]+$/, ""));
const sub = computed(() => (ctx.value ? "Expired or damaged, off the shelves" : ""));

onMounted(async () => {
	try {
		ctx.value = await api(M + "write_off_context");
		warehouse.value = ctx.value.default;
		await loadExpired();
	} catch (e) {
		error.value = errorText(e);
	}
});

async function loadExpired() {
	if (!warehouse.value) return;
	loading.value = true;
	try {
		// ticked by default: they all have to come off the shelf
		expired.value = (await api(M + "expired", { warehouse: warehouse.value })).map((e) => ({ ...e, ticked: true }));
	} catch (e) {
		error.value = errorText(e);
	} finally {
		loading.value = false;
	}
}

async function changeWarehouse() {
	damaged.value = [];
	found.value = [];
	await loadExpired();
}

function setReason(r) {
	reason.value = r;
}

const allTicked = computed(() => expired.value.length && expired.value.every((e) => e.ticked));
const tickAll = (v) => expired.value.forEach((e) => (e.ticked = v));

async function scanDamaged(code) {
	const got = await searchDamaged(code, true);
	if (got?.length === 1) addDamaged(got[0]);
}

async function searchDamaged(txt, scanned = false) {
	if (!txt) return (found.value = []);
	try {
		const got = await api(M + "write_off_items", { warehouse: warehouse.value, txt });
		found.value = scanned && got.length === 1 ? [] : got;
		return got;
	} catch (e) {
		error.value = errorText(e);
		return null;
	}
}

function addDamaged(it) {
	const batch = it.scanned_batch || (it.batches.length === 1 ? it.batches[0].batch_no : null);
	const same = damaged.value.find((d) => d.item_code === it.item_code && d.batch_no === batch);
	if (same) same.qty = (Number(same.qty) || 0) + 1;
	else damaged.value.push({ ...it, key: ++seq, qty: 1, batch_no: batch });
	found.value = [];
	scanBox.value?.reset();
}

function problem(row) {
	const q = Number(row.qty) || 0;
	if (!q) return "";
	if (row.has_batch_no) {
		if (!row.batch_no) return "Choose the batch";
		const b = row.batches.find((x) => x.batch_no === row.batch_no);
		if (b && q > b.qty + 1e-9) return `Only ${qty(b.qty)} in batch ${b.batch_no}`;
	}
	if (q > row.in_stock + 1e-9) return `Only ${qty(row.in_stock)} here`;
	return "";
}

const chosen = computed(() =>
	reason.value === "Expired"
		? expired.value.filter((e) => e.ticked).map((e) => ({ item_code: e.item_code, batch_no: e.batch_no, qty: e.qty }))
		: damaged.value.filter((d) => Number(d.qty) > 0).map((d) => ({ item_code: d.item_code, batch_no: d.batch_no, qty: Number(d.qty) })),
);
const issues = computed(() => (reason.value === "Damaged" ? damaged.value.map(problem).filter(Boolean) : []));
const ok = computed(() => !!target.value && chosen.value.length > 0 && !issues.value.length && !busy.value);

async function go() {
	if (!ok.value) return;
	const n = chosen.value.length;
	if (!(await confirmAction(`Write off ${n} ${n === 1 ? "line" : "lines"}?`, `They leave ${warehouse.value} for ${target.value} as ${reason.value.toLowerCase()}.`, "Write off"))) return;
	busy.value = true;
	error.value = "";
	try {
		done.value = await api(M + "write_off", { warehouse: warehouse.value, reason: reason.value, lines: chosen.value, note: note.value || null });
		toast.success(`${done.value.name}: written off`);
		refreshCounts();
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}

async function again() {
	done.value = null;
	damaged.value = [];
	note.value = "";
	await loadExpired();
}

useLeaveGuard(() => !done.value && tab.value === "write-off" && damaged.value.length > 0);
</script>
