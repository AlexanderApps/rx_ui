<!-- /pings: what customers asked for (rx_stock's Rx Ping, through rx_ui.api.pings): our item or
     typed freely, branch, times asked and how many, customers waiting, stock here now, last
     asked; by status and branch, search; count an ask; open one for its recent asks, other
     spellings and waiting customers. Managers mark ordered / stocked / dismissed, or merge. -->
<template>
	<PageTop desk="/app/rx-ping" title="Asked for" :subtitle="o ? `What customers asked for, the last ${o.months} months` : 'What customers asked for'" back="/">
		<template #actions>
			<Button variant="solid" size="sm" icon-left="lucide-plus" @click="openAsk">Count an ask</Button>
		</template>
		<template #mobile>
			<Button variant="ghost" size="md" icon="lucide-plus" label="Count an ask" @click="openAsk" />
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<StickyBar>
			<div class="mb-3 flex flex-wrap items-center gap-2">
				<label class="flex h-9 min-w-[12rem] flex-1 items-center gap-2 rounded-4 border border-outline-gray-2 bg-surface-base px-3">
					<span class="lucide-search size-4 shrink-0 text-ink-gray-5" />
					<input v-model="txt" type="search" class="min-w-0 flex-1 border-0 bg-transparent p-0 text-sm shadow-none focus:ring-0" placeholder="Product" aria-label="Find a product" @input="later" />
				</label>
				<div v-if="o && o.branches.length > 1" class="w-44"><Choice v-model="branch" :options="[{ value: '', label: 'Every branch' }, ...o.branches]" label="Branch" @change="load()" /></div>
			</div>
			<div v-if="o" class="mb-3 rx-chips flex flex-wrap gap-1.5">
				<button v-for="s in STATUS" :key="s" type="button" :data-empty="!o.counts[s]" class="inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs" :class="status === s ? 'border-transparent bg-surface-gray-9 text-ink-gray-1' : 'border-outline-gray-2 text-ink-gray-7'" @click="status = s; load()">
					{{ s }}<span class="tabular-nums opacity-70">{{ o.counts[s] }}</span>
				</button>
			</div>
		</StickyBar>
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<ListSkeleton v-if="!o && !error" class="mt-2" />
		<template v-else-if="o">
			<div v-if="!o.rows.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">{{ txt ? "Nothing matches." : status === "Open" ? "Nothing asked for yet. Count an ask whenever a customer asks for something you don't have (or ask for at the till)." : "Nothing here." }}</div>
			<ul v-else class="relative divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<RxLoader cover :show="loading" compact />
				<li v-for="r in o.rows" :key="r.name">
					<div class="flex items-center gap-3 px-4 py-2.5">
						<Checkbox v-if="o.is_manager" :model-value="picked.has(r.name)" size="sm" :aria-label="`Tick ${r.product}`" @update:model-value="(on) => (on ? picked.add(r.name) : picked.delete(r.name))" />
						<button type="button" class="min-w-0 flex-1 text-start" :aria-expanded="!!shown[r.name]" @click="toggle(r)">
							<div class="flex flex-wrap items-center gap-2">
								<span class="text-sm text-ink-gray-9">{{ r.product }}</span>
								<Badge v-if="!r.item" theme="amber" label="Not stocked" />
								<Badge v-else-if="r.stock != null" :theme="r.stock > 0 ? 'green' : 'red'" :label="r.stock > 0 ? `${qty(r.stock)} here` : 'None here'" />
								<Badge v-if="r.open_requests" theme="blue" :label="`${r.open_requests} waiting`" />
								<Badge v-if="r.status !== 'Open'" theme="gray" :label="r.status" />
							</div>
							<div class="text-xs text-ink-gray-5">{{ [o.branches.length > 1 ? r.branch : null, r.spellings ? `+${r.spellings} spelling${r.spellings === 1 ? "" : "s"}` : null, `last ${when(r.last_pinged)}`].filter(Boolean).join(" · ") }}</div>
						</button>
						<div class="shrink-0 text-end">
							<div class="text-sm tabular-nums text-ink-gray-9">{{ r.pings }}×</div>
							<div v-if="r.qty" class="text-xs tabular-nums text-ink-gray-5">{{ qty(r.qty) }} wanted</div>
						</div>
						<Button variant="ghost" size="sm" icon="lucide-plus" :label="`Count another ask for ${r.product}`" @click="again(r)" />
					</div>
					<div v-if="shown[r.name]" class="border-t border-outline-gray-1 bg-surface-gray-1 px-4 py-2.5 text-sm">
						<RxLoader v-if="shown[r.name] === true" compact />
						<div v-else class="grid gap-3 @2xl:grid-cols-2">
							<div>
								<span class="mb-1 block text-xs font-medium text-ink-gray-6">Recent asks</span>
								<ul class="space-y-0.5 text-xs text-ink-gray-7">
									<li v-for="(l, i) in shown[r.name].logs" :key="i">{{ when(l.asked_on) }}<template v-if="l.qty"> · {{ qty(l.qty) }}</template> · {{ l.source === "POS" ? `at the till${l.till ? " " + l.till : ""}` : l.source === "Request" ? "a customer request" : "the desk" }}</li>
								</ul>
								<p v-if="shown[r.name].spellings.length" class="mt-2 text-xs text-ink-gray-5">Also typed as: {{ shown[r.name].spellings.join(", ") }}</p>
							</div>
							<div>
								<span class="mb-1 block text-xs font-medium text-ink-gray-6">Customers waiting</span>
								<p v-if="!shown[r.name].waiting.length" class="text-xs text-ink-gray-5">None.</p>
								<ul v-else class="space-y-0.5 text-xs">
									<li v-for="w in shown[r.name].waiting" :key="w.name"><RouterLink :to="`/requests/${encodeURIComponent(w.name)}`" class="text-ink-gray-8 hover:underline">{{ w.customer_name }}</RouterLink> <span class="text-ink-gray-5">· {{ w.status }}<template v-if="w.needed_by"> · by {{ date(w.needed_by) }}</template></span></li>
								</ul>
								<button v-if="canAsk && r.status === 'Open'" type="button" class="mt-2 me-3 inline-flex items-center gap-1 text-xs font-medium text-ink-gray-7 hover:text-ink-gray-9" @click="askOn(r)"><span class="lucide-radar size-3.5" />Ask other pharmacies (MediScope)</button>
								<RouterLink v-if="r.item" :to="{ path: '/lookup', query: { item: r.item } }" class="mt-2 inline-flex items-center gap-1 text-xs text-ink-gray-6 hover:text-ink-gray-9">The item<span class="lucide-chevron-right size-3.5" /></RouterLink>
								<RouterLink v-else-if="canNewItem" :to="{ path: '/new-item', query: { name: r.product } }" class="mt-2 inline-flex items-center gap-1 text-xs text-ink-gray-6 hover:text-ink-gray-9">Add it as an item<span class="lucide-chevron-right size-3.5" /></RouterLink>
							</div>
						</div>
					</div>
				</li>
			</ul>
			<ListFoot :shown="o.rows.length" :more="o.more" :loading="loading" @more="load(true)" />
			<div v-if="o.is_manager && picked.size" class="sticky bottom-0 mt-3 flex flex-wrap items-center gap-2 rounded-6 border border-outline-gray-1 bg-surface-base p-2 shadow-sm">
				<span class="px-1 text-sm text-ink-gray-7">{{ picked.size }} ticked</span>
				<span class="flex-1" />
				<Button v-for="s in ['Ordered', 'Stocked', 'Dismissed', 'Open']" :key="s" variant="subtle" size="sm" :loading="busy === s" @click="setStatus(s)">{{ s === "Open" ? "Reopen" : `Mark ${s.toLowerCase()}` }}</Button>
				<Button v-if="picked.size > 1" variant="solid" size="sm" icon-left="lucide-merge" :loading="busy === 'merge'" @click="merge">Merge</Button>
			</div>
		</template>
	</div>
	<MediScopeAskDialog v-if="canAsk" v-model:open="msOpen" source-doctype="Rx Ping" :source-name="msPing" />
	<Dialog v-model:open="asking" title="Count an ask" size="sm">
		<div class="space-y-3">
			<ProductPicker v-model="ask" />
			<div class="grid grid-cols-2 gap-3">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">How many (optional)</span>
					<input v-model.number="ask.qty" type="number" min="0" step="1" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-end text-sm tabular-nums" />
				</label>
				<label v-if="o && o.branches.length > 1" class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Branch</span>
					<Choice v-model="ask.branch" :options="o.branches" label="Branch" />
				</label>
			</div>
			<p class="text-xs text-ink-gray-5">For a customer who'll come back for it, take a customer request instead: they're told when it arrives.</p>
			<ErrorNote v-if="askError" :text="askError" />
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<RouterLink :to="{ path: '/requests', query: { new: 1 } }"><Button variant="ghost">Customer request</Button></RouterLink>
				<Button variant="solid" icon-left="lucide-check" :loading="busy === 'ask'" :disabled="!(ask.product || '').trim()" @click="count">Count it</Button>
			</div>
		</template>
	</Dialog>
	<Dialog v-model:open="merging" title="Merge into one" size="sm">
		<div class="space-y-3">
			<p class="text-sm text-ink-gray-7">Every ask and waiting customer moves to one, per branch. Its name:</p>
			<Choice v-model="mergeName" :options="mergeOpts" label="Name" />
			<ErrorNote v-if="mergeError" :text="mergeError" />
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="merging = false">Cancel</Button>
				<Button variant="solid" icon-left="lucide-check" :loading="busy === 'merge'" @click="doMerge">Merge</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import ListFoot from "@/components/ListFoot.vue";
import StickyBar from "@/components/StickyBar.vue";
import { defineAsyncComponent, reactive, ref } from "vue";
import { Badge, Button, Checkbox, Dialog, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import ProductPicker from "@/components/ProductPicker.vue";
import RxLoader from "@/components/RxLoader.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { api, errorText } from "@/api";
import { bootNow } from "@/boot";
import { date, dateTime } from "@/format";

const STATUS = ["Open", "Ordered", "Stocked", "Dismissed"];
const canNewItem = (bootNow()?.actions || []).some((a) => a.key === "new-item");
// RxPharmily: ask the other pharmacies (MediScope), when it's on and this person may ask
const canAsk = !!bootNow()?.can?.mediscope_ask;
const MediScopeAskDialog = defineAsyncComponent(() => import("@/components/MediScopeAskDialog.vue"));
const msOpen = ref(false);
const msPing = ref(null);
function askOn(r) {
	msPing.value = r.name;
	msOpen.value = true;
}
const o = ref(null);
const error = ref("");
const loading = ref(false);
const busy = ref("");
const txt = ref("");
const branch = ref("");
const status = ref("Open");
const shown = reactive({});
const picked = reactive(new Set());
const asking = ref(false);
const ask = ref({ product: "", item: null, qty: null, branch: null });
const askError = ref("");
const merging = ref(false);
const mergeOpts = ref([]);
const mergeName = ref("");
const mergeError = ref("");
let timer = null;

const qty = (v) => (Math.round(v * 100) / 100).toLocaleString();
const when = (s) => (s ? dateTime(s) : "—");

function later() {
	clearTimeout(timer);
	timer = setTimeout(() => load(), 300);
}

async function load(more = false) {
	loading.value = true;
	error.value = "";
	try {
		const r = await api("rx_ui.api.pings.overview", { status: status.value, branch: branch.value || null, txt: txt.value || null, start: more ? o.value.rows.length : 0 });
		o.value = more ? { ...r, rows: [...o.value.rows, ...r.rows] } : r;
		if (!more) picked.clear();
	} catch (e) {
		error.value = errorText(e);
	} finally {
		loading.value = false;
	}
}

async function toggle(r) {
	if (shown[r.name]) {
		delete shown[r.name];
		return;
	}
	shown[r.name] = true;
	try {
		shown[r.name] = await api("rx_ui.api.pings.detail", { name: r.name });
	} catch (e) {
		delete shown[r.name];
		error.value = errorText(e);
	}
}

function openAsk() {
	ask.value = { product: "", item: null, qty: null, branch: branch.value || o.value?.my_branch || o.value?.branches[0] || null };
	askError.value = "";
	asking.value = true;
}

async function count() {
	busy.value = "ask";
	askError.value = "";
	try {
		const r = await api("rx_stock.ui_api.ping", { product: ask.value.product, item: ask.value.item, qty: ask.value.qty || null, branch: ask.value.branch, source: "Desk" });
		toast.success(`${r.product}: asked ${r.pings}×`);
		asking.value = false;
		load();
	} catch (e) {
		askError.value = errorText(e);
	} finally {
		busy.value = "";
	}
}

async function again(r) {
	try {
		const x = await api("rx_stock.ui_api.ping", { ping_id: r.name, source: "Desk" });
		toast.success(`${x.product}: asked ${x.pings}×`);
		r.pings = x.pings;
	} catch (e) {
		error.value = errorText(e);
	}
}

async function setStatus(s) {
	busy.value = s;
	try {
		const n = await api("rx_stock.ui_api.set_status", { names: [...picked], status: s });
		toast.success(`${n} marked ${s.toLowerCase()}`);
		load();
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = "";
	}
}

async function merge() {
	mergeError.value = "";
	try {
		const m = await api("rx_stock.ui_api.merge_options", { names: [...picked] });
		mergeOpts.value = [...new Set([m.combined, ...m.names])];
		mergeName.value = m.names[0] || m.combined;
		merging.value = true;
	} catch (e) {
		error.value = errorText(e);
	}
}

async function doMerge() {
	busy.value = "merge";
	mergeError.value = "";
	try {
		await api("rx_stock.ui_api.merge", { names: [...picked], product: mergeName.value });
		toast.success("Merged");
		merging.value = false;
		load();
	} catch (e) {
		mergeError.value = errorText(e);
	} finally {
		busy.value = "";
	}
}

load();
</script>
