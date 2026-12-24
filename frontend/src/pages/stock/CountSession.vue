<!-- /counts/<name>: one stock count for its manager (rx_stock.ui_api.session_view), through its
     steps. Set up (Draft): a partial count's items (searched, or a shelf zone's), then Start
     counting (lines listed in walking order; a spot check's items drawn). Counting: what's
     been counted so far and by whom, the counters' sheets; Count (the sheet) and Close
     counting. To review: stock against counted, the differences and their value, what
     happens to lines nobody counted (keep or zero); Reopen counting or Post (one Stock
     Reconciliation). Posted: the reconciliation, Cancel takes it back. -->
<template>
	<PageTop :title="d?.title || 'Stock count'" :subtitle="sub" :crumbs="[{ label: 'Stock count', to: '/count?tab=all' }]">
		<template v-if="d" #actions>
			<Button variant="ghost" size="sm" icon-left="lucide-refresh-cw" :loading="loading" @click="load">Refresh</Button>
			<a :href="`/app/rx-stock-count-session/${encodeURIComponent(d.name)}`"><Button variant="ghost" size="sm" icon-left="lucide-external-link">In the desk</Button></a>
		</template>
		<template v-if="d" #mobile>
			<Button variant="ghost" size="md" icon="lucide-refresh-cw" label="Refresh" :loading="loading" @click="load" />
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<DetailSkeleton v-if="!d && !error" :heading="false" :fields="0" :figures="4" :lines="6" />
		<template v-else-if="d">
			<!-- where it stands and the next step -->
			<section class="mb-4 flex flex-wrap items-center gap-x-3 gap-y-2 rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3">
				<Badge :theme="STATUS[d.status]?.theme" :label="STATUS[d.status]?.label || d.status" />
				<span class="min-w-0 flex-1 basis-60 text-sm text-ink-gray-6">
					{{ note }}
					<a v-if="d.stock_reconciliation" :href="`/app/stock-reconciliation/${encodeURIComponent(d.stock_reconciliation)}`" class="font-medium text-ink-gray-8 underline underline-offset-2">{{ d.stock_reconciliation }}</a>
				</span>
				<div class="flex flex-wrap gap-2">
					<Button v-if="d.can.delete" variant="ghost" size="md" icon-left="lucide-trash-2" class="text-ink-red-7" :disabled="!!busy" @click="ask('delete')">Delete</Button>
					<Button v-if="d.can.start" variant="solid" size="md" icon-left="lucide-play" :loading="busy === 'start'" :disabled="!!busy || (d.count_type === 'Partial' && !d.picks.length)" @click="act('start')">Start counting</Button>
					<RouterLink v-if="d.can.count" :to="`/count/${encodeURIComponent(d.name)}`"><Button variant="subtle" size="md" icon-left="lucide-scan-barcode">Count</Button></RouterLink>
					<Button v-if="d.can.finish" variant="solid" size="md" icon-left="lucide-square-check-big" :disabled="!!busy" @click="ask('finish')">Close counting</Button>
					<Button v-if="d.can.reopen" variant="subtle" size="md" icon-left="lucide-undo-2" :loading="busy === 'reopen'" :disabled="!!busy" @click="act('reopen')">Reopen counting</Button>
					<Button v-if="d.can.submit" variant="solid" size="md" icon-left="lucide-check" :disabled="!!busy" @click="ask('submit')">Post the count</Button>
					<Button v-if="d.can.cancel" variant="subtle" size="md" theme="red" icon-left="lucide-x" :disabled="!!busy" @click="ask('cancel')">Cancel</Button>
				</div>
			</section>

			<!-- the figures -->
			<div v-if="d.status !== 'Draft'" class="mb-4 grid grid-cols-2 gap-2 sm:gap-3 @3xl:grid-cols-4">
				<div v-for="f in figures" :key="f.l" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3">
					<div class="text-xs font-medium text-ink-gray-6">{{ f.l }}</div>
					<div class="mt-1 text-xl font-semibold tabular-nums" :class="f.tone || 'text-ink-gray-9'">{{ f.v }}</div>
					<div class="truncate text-xs text-ink-gray-5">{{ f.sub || " " }}</div>
				</div>
			</div>

			<!-- SET UP: what will be counted -->
			<template v-if="d.status === 'Draft'">
				<section class="rounded-6 border border-outline-gray-1 bg-surface-base p-4">
					<h2 class="text-sm font-semibold text-ink-gray-9">What's counted</h2>
					<p class="mt-1 text-sm text-ink-gray-6">
						<template v-if="d.count_type === 'Full'">Everything in stock in {{ d.warehouse_name }}<template v-if="d.area"> ({{ d.area }})</template> is listed when counting starts.</template>
						<template v-else-if="d.count_type === 'Spot'">{{ d.spot_size }} items with stock in {{ d.warehouse_name }} are drawn at random when counting starts.</template>
						<template v-else>The items listed here, with each batch in stock, once counting starts.</template>
					</p>
					<label class="mt-3 flex items-center gap-2.5">
						<Checkbox :model-value="!!d.blind" size="md" :disabled="!d.can.edit || !!busy" @update:model-value="(b) => save({ blind: b ? 1 : 0 })" />
						<span class="text-sm text-ink-gray-8">Blind count <span class="text-ink-gray-5">(counters don't see the stock)</span></span>
					</label>
				</section>
				<section v-if="d.count_type === 'Partial'" class="mt-4">
					<div class="mb-3 flex flex-wrap items-center gap-2">
						<div class="min-w-[14rem] flex-1"><LinkInput v-model="pick" :search="findItem" label="Add an item to count" placeholder="Add an item: search by name or code" @update:model-value="addItem" /></div>
						<div v-if="d.zones.length" class="w-52"><Choice v-model="zone" :options="d.zones.map((z) => ({ value: z, label: `Zone ${z}` }))" label="Add a shelf zone's items" placeholder="Add a shelf zone's items" @change="addZone" /></div>
					</div>
					<div v-if="!d.picks.length" class="rounded-6 border border-dashed border-outline-gray-3 px-4 py-6 text-center text-sm text-ink-gray-5">Add the items to count.</div>
					<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
						<li v-for="p in d.picks" :key="p.item_code" class="flex items-center gap-3 px-4 py-2.5">
							<div class="min-w-0 flex-1">
								<div class="truncate text-sm text-ink-gray-9">{{ p.item_name || p.item_code }}</div>
								<div class="truncate text-xs text-ink-gray-5">{{ p.item_code }}</div>
							</div>
							<Button variant="ghost" size="sm" icon="lucide-x" :label="`Take ${p.item_name || p.item_code} off`" :disabled="!!busy" @click="removeItem(p.item_code)" />
						</li>
					</ul>
					<p v-if="d.picks.length" class="mt-2 text-xs text-ink-gray-5">{{ d.picks.length }} {{ d.picks.length === 1 ? "item" : "items" }}.</p>
				</section>
			</template>

			<!-- COUNTING ON: lines and sheets -->
			<template v-else>
				<div v-if="d.can.uncounted && d.pending_count" class="mb-4 flex flex-wrap items-center gap-x-3 gap-y-2 rounded-6 border border-outline-amber-2 bg-surface-amber-1 px-4 py-3 text-sm text-ink-amber-8">
					<span class="lucide-circle-alert size-4 shrink-0" />
					<span class="min-w-0 flex-1 basis-56">{{ d.pending_count }} {{ d.pending_count === 1 ? "line nobody counted" : "lines nobody counted" }}. When posted:</span>
					<div class="grid grid-cols-2 gap-1 rounded-6 bg-surface-base p-1" role="radiogroup" aria-label="Lines nobody counted">
						<button v-for="o in UNCOUNTED" :key="o.v" type="button" role="radio" :aria-checked="d.uncounted === o.v" class="rounded-4 px-3 py-1 text-sm" :class="d.uncounted === o.v ? 'bg-surface-gray-3 text-ink-gray-9' : 'text-ink-gray-6'" :disabled="!!busy" @click="save({ uncounted: o.v })">{{ o.l }}</button>
					</div>
				</div>

				<PageTabs v-model="tab" :tabs="tabs" label="Count" />
				<template v-if="tab === 'lines'">
					<StickyBar>
						<div class="mb-3 flex flex-wrap items-center gap-2">
							<label class="flex h-9 min-w-[12rem] flex-1 items-center gap-2 rounded-4 border border-outline-gray-2 bg-surface-base px-3">
								<span class="lucide-search size-4 shrink-0 text-ink-gray-5" />
								<input v-model="txt" type="search" class="min-w-0 flex-1 border-0 bg-transparent p-0 text-sm shadow-none focus:ring-0" placeholder="Item, batch or shelf" aria-label="Find a line" />
							</label>
							<div class="rx-chips flex flex-wrap gap-1.5">
								<button v-for="f in filters" :key="f.k" type="button" :data-empty="f.n === 0" class="inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs" :class="show === f.k ? 'border-transparent bg-surface-gray-9 text-ink-gray-1' : 'border-outline-gray-2 text-ink-gray-7'" @click="show = f.k">
									{{ f.l }}<span class="tabular-nums opacity-70">{{ f.n }}</span>
								</button>
							</div>
						</div>
					</StickyBar>
					<div v-if="!shown.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">Nothing here.</div>
					<div v-else class="overflow-x-auto rounded-6 border border-outline-gray-1 bg-surface-base">
						<table class="w-full text-sm">
							<thead class="border-b border-outline-gray-1 text-xs text-ink-gray-5">
								<tr>
									<th class="w-full px-4 py-2 text-start font-medium">Item</th>
									<th class="px-3 py-2 text-end font-medium">Counted</th>
									<template v-if="d.shows_stock">
										<th class="whitespace-nowrap px-3 py-2 text-end font-medium" title="What the system held when counting started">At start</th>
										<th class="px-3 py-2 text-end font-medium">Difference</th>
										<th class="hidden px-4 py-2 text-end font-medium sm:table-cell">Value</th>
									</template>
								</tr>
							</thead>
							<tbody class="divide-y divide-outline-gray-1">
								<tr v-for="(l, i) in shown.slice(0, limit)" :key="i">
									<td class="w-full min-w-[10rem] max-w-0 px-4 py-2.5">
										<div class="truncate text-ink-gray-9">{{ l.item_name || l.item_code }}</div>
										<div class="truncate text-xs text-ink-gray-5">{{ [l.item_code, l.batch_no && `batch ${l.batch_no}`, l.area, l.location].filter(Boolean).join(" · ") }}<template v-if="l.counted_by.length"> · by {{ l.counted_by.join(", ") }}</template></div>
									</td>
									<td class="whitespace-nowrap px-3 py-2.5 text-end tabular-nums">
										<template v-if="l.counted">{{ qty(l.counted_qty) }} <span class="text-xs text-ink-gray-5">{{ l.uom }}</span></template>
										<span v-else class="text-xs text-ink-gray-5">not counted</span>
										<div v-if="l.counted && l.moved_qty" class="text-xs text-ink-gray-5" :title="`Counted ${qty(l.counted_qty)}; ${moved(l)} after counting started, so it held ${qty(l.counted_qty - l.moved_qty)} then`">{{ moved(l) }} while counting</div>
									</td>
									<template v-if="d.shows_stock">
										<td class="whitespace-nowrap px-3 py-2.5 text-end tabular-nums text-ink-gray-6">{{ qty(l.system_qty) }}</td>
										<td class="whitespace-nowrap px-3 py-2.5 text-end font-medium tabular-nums" :class="l.difference < 0 ? 'text-ink-red-7' : l.difference > 0 ? 'text-ink-green-7' : 'text-ink-gray-4'">{{ l.difference > 0 ? "+" : "" }}{{ qty(l.difference) }}</td>
										<td class="hidden whitespace-nowrap px-4 py-2.5 text-end tabular-nums sm:table-cell" :class="l.amount < 0 ? 'text-ink-red-7' : l.amount > 0 ? 'text-ink-green-7' : 'text-ink-gray-4'">{{ l.amount ? money(l.amount, d.currency) : "" }}</td>
									</template>
								</tr>
							</tbody>
						</table>
					</div>
					<div v-if="shown.length > limit" class="mt-3 text-center"><Button variant="subtle" size="sm" @click="limit += 200">Show more ({{ shown.length - limit }} left)</Button></div>
				</template>

				<!-- the counters' sheets -->
				<template v-else>
					<div v-if="!d.sheets.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">Nobody has counted yet.</div>
					<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
						<li v-for="s in d.sheets" :key="s.name">
							<button type="button" class="flex w-full items-center gap-3 px-4 py-3 text-start hover:bg-surface-gray-1" :aria-expanded="!!opened[s.name]" @click="toggle(s)">
								<span class="lucide-chevron-right size-4 shrink-0 text-ink-gray-4 transition-transform" :class="{ 'rotate-90': opened[s.name] }" />
								<div class="min-w-0 flex-1">
									<div class="truncate text-sm font-medium text-ink-gray-9">{{ s.counter_name }}</div>
									<div class="truncate text-xs text-ink-gray-5">{{ s.rows }} {{ s.rows === 1 ? "row" : "rows" }} · last {{ dateTime(s.modified) }}</div>
								</div>
								<Badge :theme="s.status === 'Open' ? 'blue' : 'gray'" :label="s.status === 'Open' ? 'Counting' : 'Done'" />
							</button>
							<div v-if="opened[s.name]" class="border-t border-outline-gray-1 bg-surface-gray-1 px-4 py-2">
								<RxLoader v-if="opened[s.name] === true" compact />
								<p v-else-if="!opened[s.name].length" class="py-2 text-xs text-ink-gray-5">Nothing on this sheet.</p>
								<ul v-else class="divide-y divide-outline-gray-1">
									<li v-for="(r, i) in opened[s.name]" :key="i" class="flex items-center gap-3 py-2 ps-7">
										<div class="min-w-0 flex-1">
											<div class="truncate text-sm text-ink-gray-8">{{ r.item_name || r.item_code }}</div>
											<div class="truncate text-xs text-ink-gray-5">{{ [r.batch_no && `batch ${r.batch_no}`, r.area, r.note].filter(Boolean).join(" · ") }}</div>
										</div>
										<span class="whitespace-nowrap text-sm tabular-nums text-ink-gray-8">{{ qty(r.qty) }} <span class="text-xs text-ink-gray-5">{{ r.uom }}</span></span>
									</li>
								</ul>
							</div>
						</li>
					</ul>
				</template>
			</template>
		</template>
	</div>

	<!-- confirming a step -->
	<Dialog v-model:open="confirming" :title="CONFIRM[asking]?.title" size="sm">
		<div class="space-y-3 text-sm text-ink-gray-7">
			<p>{{ CONFIRM[asking]?.text }}</p>
			<template v-if="asking === 'finish' && openSheets">
				<p class="text-ink-amber-8">{{ openSheets }} {{ openSheets === 1 ? "counter is" : "counters are" }} still counting: their sheets close as they are.</p>
			</template>
			<template v-if="asking === 'submit' && d">
				<p>
					{{ changed }} {{ changed === 1 ? "line changes" : "lines change" }}<template v-if="d.difference_amount">, worth <span :class="d.difference_amount < 0 ? 'text-ink-red-7' : 'text-ink-green-7'">{{ money(d.difference_amount, d.currency) }}</span></template>.
					<template v-if="d.pending_count"> {{ d.pending_count }} not counted: {{ d.uncounted === "Set to zero" ? "set to zero" : "stock kept" }}.</template>
				</p>
			</template>
			<ErrorNote v-if="dialogError" :text="dialogError" />
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="confirming = false">Back</Button>
				<Button variant="solid" :theme="['delete', 'cancel'].includes(asking) ? 'red' : 'gray'" :loading="!!busy" @click="act(asking)">{{ CONFIRM[asking]?.go }}</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import StickyBar from "@/components/StickyBar.vue";
import { computed, reactive, ref } from "vue";
import { useRouter } from "vue-router";
import { Badge, Button, Checkbox, Dialog, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import LinkInput from "@/components/form/LinkInput.vue";
import PageTabs from "@/components/PageTabs.vue";
import PageTop from "@/components/PageTop.vue";
import RxLoader from "@/components/RxLoader.vue";
import DetailSkeleton from "@/components/skeletons/DetailSkeleton.vue";
import { api, errorText } from "@/api";
import { date, dateTime, money, qty } from "@/format";
import { STATUS, TYPES } from "./countStatus";

const UNCOUNTED = [
	{ v: "Keep current stock", l: "Keep their stock" },
	{ v: "Set to zero", l: "Set to zero" },
];
const CONFIRM = {
	finish: { title: "Close counting?", text: "Counters can't add to their sheets any more; the stock is compared with what was counted. You can reopen counting until it's posted.", go: "Close counting" },
	submit: { title: "Post the count?", text: "The stock is set to what was counted, in one stock reconciliation.", go: "Post the count" },
	cancel: { title: "Cancel the count?", text: "The stock reconciliation is cancelled: the stock goes back to what it was before the count.", go: "Cancel the count" },
	delete: { title: "Delete this count?", text: "Nothing has been counted yet; the count is removed.", go: "Delete" },
};
const DONE = { start: "Counting started", finish: "Counting closed", reopen: "Counting reopened", submit: "Count posted", cancel: "Count cancelled" };

const props = defineProps({ name: String });
const router = useRouter();
const name = decodeURIComponent(props.name);
const d = ref(null);
const error = ref("");
const dialogError = ref("");
const loading = ref(false);
const busy = ref("");
const tab = ref("lines");
const show = ref("all");
const txt = ref("");
const limit = ref(200);
const pick = ref(null);
const zone = ref(null);
const opened = reactive({});
const confirming = ref(false);
const asking = ref("");

const sub = computed(() => {
	if (!d.value) return "";
	const t = TYPES.find((x) => x.value === d.value.count_type)?.label || d.value.count_type;
	return [d.value.name, d.value.warehouse_name, d.value.area, t, d.value.blind ? "blind" : "", date(d.value.posting_date)].filter(Boolean).join(" · ");
});
const counted = computed(() => d.value?.lines.filter((l) => l.counted).length || 0);
const changed = computed(() => d.value?.lines.filter((l) => l.difference).length || 0);
const openSheets = computed(() => d.value?.sheets.filter((s) => s.status === "Open").length || 0);
const note = computed(() => {
	const x = d.value;
	if (!x) return "";
	if (x.status === "Draft") return x.count_type === "Partial" && !x.picks.length ? "List the items to count, then start counting." : "Ready: start counting when the counters are. Selling can go on: what sells or arrives after the start is allowed for.";
	if (x.status === "Counting") return x.pending_count ? `${x.pending_count} of ${x.lines.length} lines still to count. Close counting when the counters are done.` : "Every line is counted. Close counting to see the differences.";
	if (x.status === "Review") return changed.value ? "Check the differences, then post the count." : "Nothing differs from the stock: posting changes nothing.";
	if (x.status === "Submitted") return x.stock_reconciliation ? "Posted as" : "Posted: nothing needed changing.";
	return "Cancelled: the stock is as it was before the count.";
});
const figures = computed(() => {
	const x = d.value;
	const out = [
		{ l: "Lines", v: x.lines.length },
		{ l: "Counted", v: counted.value, sub: x.lines.length ? `${Math.round((counted.value / x.lines.length) * 100)}%` : "" },
		{ l: "Not counted", v: x.pending_count, tone: x.pending_count ? "text-ink-amber-8" : "" },
	];
	if (x.shows_stock) out.push({ l: "Difference", v: money(x.difference_amount, x.currency), tone: x.difference_amount < 0 ? "text-ink-red-7" : x.difference_amount > 0 ? "text-ink-green-7" : "", sub: `${changed.value} ${changed.value === 1 ? "line" : "lines"}` });
	else out.push({ l: "Counters", v: x.sheets.length, sub: openSheets.value ? `${openSheets.value} counting` : "" });
	return out;
});
const tabs = computed(() => [
	{ k: "lines", l: "Lines", n: d.value?.lines.length },
	{ k: "sheets", l: "Sheets", n: d.value?.sheets.length },
]);
const filters = computed(() => {
	const ls = d.value?.lines || [];
	const out = [
		{ k: "all", l: "All", n: ls.length },
		{ k: "pending", l: "Not counted", n: ls.filter((l) => !l.counted).length },
		{ k: "counted", l: "Counted", n: counted.value },
	];
	if (d.value?.shows_stock) out.splice(1, 0, { k: "diff", l: "Differences", n: changed.value });
	return out;
});
const shown = computed(() => {
	const q = txt.value.trim().toLowerCase();
	return (d.value?.lines || []).filter((l) => {
		if (show.value === "pending" && l.counted) return false;
		if (show.value === "counted" && !l.counted) return false;
		if (show.value === "diff" && !l.difference) return false;
		return !q || [l.item_code, l.item_name, l.batch_no, l.location, l.area].some((v) => v && String(v).toLowerCase().includes(q));
	});
});

async function load() {
	loading.value = true;
	try {
		d.value = await api("rx_stock.ui_api.session_view", { name });
		if (d.value.status === "Review" && show.value === "all") show.value = "diff";
		Object.keys(opened).forEach((k) => delete opened[k]);
		error.value = "";
	} catch (e) {
		error.value = errorText(e);
	} finally {
		loading.value = false;
	}
}
load();

async function save(values) {
	busy.value = "save";
	error.value = "";
	try {
		d.value = await api("rx_stock.ui_api.save_session", { name, ...values });
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = "";
	}
}

const moved = (l) => (l.moved_qty < 0 ? `${qty(-l.moved_qty)} went out` : `${qty(l.moved_qty)} came in`);
const findItem = (q) => api("rx_ui.api.items.search", { kind: "stock_item", txt: q });
function addItem(code) {
	pick.value = null;
	if (!code || d.value.picks.some((p) => p.item_code === code)) return;
	save({ picks: [...d.value.picks.map((p) => p.item_code), code] });
}
const removeItem = (code) => save({ picks: d.value.picks.filter((p) => p.item_code !== code).map((p) => p.item_code) });
async function addZone(z) {
	if (!z) return;
	busy.value = "zone";
	try {
		const items = await api("rx_stock.ui_api.zone_items", { name, zone: z });
		const have = new Set(d.value.picks.map((p) => p.item_code));
		const add = items.map((i) => i.item_code).filter((c) => !have.has(c));
		busy.value = "";
		if (!add.length) toast.info(items.length ? "Those items are listed already" : `Nothing is kept on zone ${z}'s shelves`);
		else {
			await save({ picks: [...have, ...add] });
			toast.success(`${add.length} ${add.length === 1 ? "item" : "items"} added from zone ${z}`);
		}
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = "";
		zone.value = null;
	}
}

function ask(action) {
	asking.value = action;
	dialogError.value = "";
	confirming.value = true;
}

async function act(action) {
	busy.value = action;
	dialogError.value = "";
	error.value = "";
	try {
		const r = await api("rx_stock.ui_api.session_action", { name, action, uncounted: action === "submit" ? d.value.uncounted : null });
		confirming.value = false;
		if (r.deleted) {
			toast.success("Count deleted");
			return router.replace("/count?tab=all");
		}
		if (r.queued) toast.info("A large count: it's being posted in the background. Refresh in a minute.");
		else toast.success(DONE[action]);
		await load();
	} catch (e) {
		if (confirming.value) dialogError.value = errorText(e);
		else error.value = errorText(e);
	} finally {
		busy.value = "";
	}
}

async function toggle(s) {
	if (opened[s.name]) return delete opened[s.name];
	opened[s.name] = true;
	try {
		opened[s.name] = await api("rx_stock.ui_api.sheet_rows", { sheet: s.name });
	} catch (e) {
		delete opened[s.name];
		error.value = errorText(e);
	}
}
</script>
