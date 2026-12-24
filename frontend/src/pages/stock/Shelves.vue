<!-- /shelves: shelf locations and logistic areas of one of the person's warehouses
     (rx_setup, through rx_ui.api.shelves). Shelves: search, by zone / area, how many items
     sit at each (open one to see them); add one or make a block at once. Not on a shelf:
     items in stock with no shelf here; tick and put them on one. Areas: slots used, items,
     what each accepts; change, add, or turn areas on. Each tab loads when opened. -->
<template>
	<PageTop title="Shelves and areas" :subtitle="o?.warehouse ? whLabel : 'Where stock sits'" back="/">
		<template #actions>
			<a href="/app/rx-shelf-location" title="In the desk"><Button variant="ghost" size="sm" icon-left="lucide-external-link">In the desk</Button></a>
			<template v-if="o?.warehouse && tab === 'shelves'">
				<Button variant="subtle" size="sm" icon-left="lucide-grid-3x3" @click="blockOpen = true">Make shelves</Button>
				<Button variant="solid" size="sm" icon-left="lucide-plus" @click="editLoc(null)">Add shelf</Button>
			</template>
		</template>
		<template #mobile>
			<a href="/app/rx-shelf-location"><Button variant="ghost" size="md" icon="lucide-external-link" label="In the desk" /></a>
			<template v-if="o?.warehouse && tab === 'shelves'">
				<Button variant="ghost" size="md" icon="lucide-grid-3x3" label="Make shelves" @click="blockOpen = true" />
				<Button variant="ghost" size="md" icon="lucide-plus" label="Add shelf" @click="editLoc(null)" />
			</template>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<ListSkeleton v-if="!o && !error" class="mt-2" />
		<template v-else-if="o">
			<div v-if="!o.warehouses.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">You have no warehouses to set up.</div>
			<template v-else>
				<div class="mb-3 flex flex-wrap items-center gap-2">
					<div class="w-full sm:w-72"><Choice :model-value="o.warehouse" :options="o.warehouses" label="Warehouse" :searchable="true" @change="switchTo" /></div>
					<span v-if="!o.enabled" class="text-xs text-ink-amber-7">Shelf locations are off at the POS (Settings → Shelf Locations).</span>
				</div>
				<StickyBar class="mb-4">
					<Tabs :model-value="tab" @update:model-value="go">
						<TabList class="overflow-x-auto [scrollbar-width:none]">
							<TabTrigger value="shelves" label="Shelves" icon-left="lucide-layout-grid">
								<template #suffix><span class="ms-1 text-xs tabular-nums text-ink-gray-5">{{ o.shelves }}</span></template>
							</TabTrigger>
							<TabTrigger value="unplaced" label="Not on a shelf" icon-left="lucide-package-search">
								<template #suffix><span v-if="o.unplaced" class="ms-1 rounded-full bg-surface-amber-2 px-1.5 text-xs tabular-nums text-ink-amber-8">{{ o.unplaced }}</span></template>
							</TabTrigger>
							<TabTrigger value="areas" label="Areas" icon-left="lucide-warehouse" />
						</TabList>
					</Tabs>
				</StickyBar>

				<!-- SHELVES -->
				<template v-if="tab === 'shelves'">
					<StickyBar>
						<div class="mb-3 flex flex-wrap items-center gap-2">
							<label class="flex h-9 min-w-[12rem] flex-1 items-center gap-2 rounded-4 border border-outline-gray-2 bg-surface-base px-3">
								<span class="lucide-search size-4 shrink-0 text-ink-gray-5" />
								<input v-model="txt" type="search" class="min-w-0 flex-1 border-0 bg-transparent p-0 text-sm shadow-none focus:ring-0" placeholder="Code, zone or note" aria-label="Find a shelf" @input="later" />
							</label>
							<div v-if="o.zones.length" class="w-44"><Choice v-model="zone" :options="[{ value: '', label: 'Every zone' }, ...o.zones]" label="Zone" @change="loadLocs()" /></div>
							<div v-if="o.areas.length" class="w-44"><Choice v-model="area" :options="[{ value: '', label: 'Every area' }, ...o.areas]" label="Area" @change="loadLocs()" /></div>
						</div>
					</StickyBar>
					<ListSkeleton v-if="!locs" :rows="6" />
					<div v-else-if="!locs.rows.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">
						<template v-if="txt || zone || area">No shelf matches.</template>
						<template v-else>No shelves here yet. <button type="button" class="text-ink-gray-9 underline" @click="blockOpen = true">Make a block of shelves</button> (e.g. aisles A–D, 4 shelves each) or add one.</template>
					</div>
					<ul v-else class="relative divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
						<RxLoader cover :show="loading" compact />
						<li v-for="r in locs.rows" :key="r.name">
							<div class="flex items-center gap-3 px-4 py-2">
								<button type="button" class="flex min-w-0 flex-1 items-center gap-3 text-start" :aria-expanded="!!shown[r.name]" @click="toggle(r)">
									<span class="w-24 shrink-0 font-mono text-sm text-ink-gray-9">{{ r.code }}</span>
									<span class="min-w-0 flex-1 truncate text-xs text-ink-gray-5">{{ [r.zone, r.area_name, r.description].filter(Boolean).join(" · ") || "—" }}</span>
									<Badge v-if="!r.active" theme="gray" label="Off" />
									<span class="shrink-0 text-xs tabular-nums" :class="r.item_count ? 'text-ink-gray-7' : 'text-ink-gray-4'">{{ r.item_count }} item{{ r.item_count === 1 ? "" : "s" }}</span>
									<span class="size-4 shrink-0 text-ink-gray-4" :class="shown[r.name] ? 'lucide-chevron-up' : 'lucide-chevron-down'" />
								</button>
								<Button variant="ghost" size="sm" icon="lucide-pencil" :label="`Change ${r.code}`" @click="editLoc(r)" />
							</div>
							<div v-if="shown[r.name]" class="border-t border-outline-gray-1 bg-surface-gray-1 px-4 py-2">
								<RxLoader v-if="shown[r.name] === true" compact />
								<p v-else-if="!shown[r.name].length" class="py-1 text-xs text-ink-gray-5">Nothing placed here yet.</p>
								<ul v-else class="space-y-1">
									<li v-for="it in shown[r.name]" :key="it.item_code" class="flex items-center gap-2 text-sm">
										<RouterLink :to="{ path: '/lookup', query: { item: it.item_code } }" class="min-w-0 flex-1 truncate text-ink-gray-8 hover:underline">{{ it.item_name }}</RouterLink>
										<Badge v-if="!it.main" theme="gray" label="Overflow" />
										<span class="shrink-0 text-xs tabular-nums text-ink-gray-5">{{ qty(it.qty) }} {{ it.stock_uom }}</span>
									</li>
								</ul>
							</div>
						</li>
					</ul>
					<div v-if="locs?.more" class="mt-3 flex justify-end">
						<Button variant="subtle" size="sm" :loading="loading" @click="loadLocs(true)">Show more</Button>
					</div>
				</template>

				<!-- NOT ON A SHELF -->
				<template v-else-if="tab === 'unplaced'">
					<StickyBar>
						<label class="mb-3 flex h-9 items-center gap-2 rounded-4 border border-outline-gray-2 bg-surface-base px-3">
							<span class="lucide-search size-4 shrink-0 text-ink-gray-5" />
							<input v-model="utxt" type="search" class="min-w-0 flex-1 border-0 bg-transparent p-0 text-sm shadow-none focus:ring-0" placeholder="Item" aria-label="Find an item" @input="laterU" />
						</label>
					</StickyBar>
					<ListSkeleton v-if="!up" :rows="6" end="none" />
					<div v-else-if="!up.rows.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">{{ utxt ? "No item matches." : "Every item in stock here has a shelf." }}</div>
					<template v-else>
						<ul class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
							<li class="flex items-center gap-3 bg-surface-gray-1 px-4 py-1.5 text-xs text-ink-gray-5">
								<Checkbox :model-value="up.rows.every((r) => picked.has(r.item_code))" size="sm" aria-label="Tick all" @update:model-value="(on) => up.rows.forEach((r) => (on ? picked.add(r.item_code) : picked.delete(r.item_code)))" />
								<span class="flex-1">Item</span><span>In stock</span>
							</li>
							<li v-for="r in up.rows" :key="r.item_code" class="flex items-center gap-3 px-4 py-2">
								<Checkbox :model-value="picked.has(r.item_code)" size="sm" :aria-label="`Tick ${r.item_name}`" @update:model-value="(on) => (on ? picked.add(r.item_code) : picked.delete(r.item_code))" />
								<span class="min-w-0 flex-1 truncate text-sm text-ink-gray-8">{{ r.item_name }}<span class="ms-2 text-xs text-ink-gray-4">{{ r.item_code }}</span></span>
								<span class="shrink-0 text-xs tabular-nums text-ink-gray-6">{{ qty(r.qty) }} {{ r.stock_uom }}</span>
							</li>
						</ul>
						<Button v-if="up.more" variant="subtle" size="sm" class="mt-2" @click="loadUp(true)">Show more</Button>
						<div class="sticky bottom-0 mt-3 flex flex-wrap items-center gap-2 rounded-6 border border-outline-gray-1 bg-surface-base p-2 shadow-sm">
							<span class="px-1 text-sm text-ink-gray-7">{{ picked.size }} ticked</span>
							<div class="min-w-[10rem] flex-1"><Choice v-model="target" :options="choices || []" label="Shelf" placeholder="Choose the shelf" :searchable="true" /></div>
							<Button variant="solid" size="md" icon-left="lucide-check" :loading="busy" :disabled="!picked.size || !target" @click="place">Put on shelf</Button>
						</div>
					</template>
				</template>

				<!-- AREAS -->
				<template v-else-if="tab === 'areas'">
					<ListSkeleton v-if="!ar" :rows="4" end="none" />
					<template v-else>
						<div v-if="!o.uses_areas" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-5">
							<p class="text-sm text-ink-gray-8">{{ whLabel }} doesn't use logistic areas.</p>
							<p class="mt-1 text-xs text-ink-gray-5">Areas split a warehouse into places (cold room, controlled cupboard, bays, quarantine, receiving) and keep stock per area: receipts are put away to areas that fit, picks come from where the stock is. Most useful in a store.</p>
							<Button v-if="o.can_areas" variant="solid" size="sm" class="mt-3" icon-left="lucide-plus" @click="editArea(null)">Turn on areas</Button>
							<p v-else class="mt-3 text-xs text-ink-gray-5">Stock managers and the owner turn them on.</p>
						</div>
						<template v-else>
							<div v-if="o.can_areas" class="mb-3 flex justify-end"><Button variant="subtle" size="sm" icon-left="lucide-plus" @click="editArea(null)">Add areas</Button></div>
							<ul class="grid gap-3 @2xl:grid-cols-2">
								<li v-for="r in ar.rows" :key="r.name" class="rounded-6 border border-outline-gray-1 bg-surface-base p-4" :class="r.disabled ? 'opacity-60' : ''">
									<div class="flex items-start gap-2">
										<div class="min-w-0 flex-1">
											<div class="flex flex-wrap items-center gap-2">
												<span class="text-sm font-medium text-ink-gray-9">{{ r.area_name }}</span>
												<Badge :theme="TYPE_THEME[r.area_type] || 'gray'" :label="r.area_type" />
												<Badge v-if="r.disabled" theme="gray" label="Off" />
											</div>
											<div class="mt-0.5 text-xs text-ink-gray-5">{{ [r.accepts === "Any" ? "Accepts any item" : r.accepts, r.pickable ? "picked from" : "not picked from", `fill order ${r.area_order}`].join(" · ") }}</div>
										</div>
										<Button v-if="o.can_areas" variant="ghost" size="sm" icon="lucide-pencil" :label="`Change ${r.area_name}`" @click="editArea(r)" />
									</div>
									<div class="mt-3">
										<div class="mb-1 flex justify-between text-xs text-ink-gray-6">
											<span>{{ r.slots ? `${r.used} of ${r.slots} slots` : `${r.used} slots used · no limit` }}</span>
											<span>{{ r.item_count }} item{{ r.item_count === 1 ? "" : "s" }} · {{ r.shelves }} shel{{ r.shelves === 1 ? "f" : "ves" }}</span>
										</div>
										<div v-if="r.slots" class="h-1.5 overflow-hidden rounded-full bg-surface-gray-2"><div class="h-full rounded-full" :class="r.used > r.slots ? 'bg-surface-red-5' : r.used / r.slots > 0.85 ? 'bg-surface-amber-3' : 'bg-surface-gray-7'" :style="{ width: Math.min(100, (r.used / r.slots) * 100) + '%' }" /></div>
										<p v-if="r.unknown" class="mt-1 text-xs text-ink-gray-5">{{ r.unknown }} item{{ r.unknown === 1 ? "" : "s" }} without "units per slot" not counted.</p>
									</div>
								</li>
							</ul>
						</template>
					</template>
				</template>
			</template>
		</template>
	</div>
	<LocationDialog v-model:open="locOpen" :row="locRow" :warehouse="o?.warehouse" :zones="o?.zones || []" :areas="o?.areas || []" @saved="afterShelves" />
	<BlockDialog v-model:open="blockOpen" :warehouse="o?.warehouse" :zones="o?.zones || []" :areas="o?.areas || []" @saved="afterShelves" />
	<AreaDialog v-model:open="areaOpen" :row="areaRow" :warehouse="o?.warehouse" :uses="!!o?.uses_areas" :types="o?.types || []" :accepts="o?.accepts || []" @saved="afterAreas" />
</template>

<script setup>
import StickyBar from "@/components/StickyBar.vue";
import { computed, reactive, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Badge, Button, Checkbox, TabList, Tabs, TabTrigger, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import RxLoader from "@/components/RxLoader.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import AreaDialog from "@/components/shelves/AreaDialog.vue";
import BlockDialog from "@/components/shelves/BlockDialog.vue";
import LocationDialog from "@/components/shelves/LocationDialog.vue";
import { api, errorText } from "@/api";

const TYPE_THEME = { "Cold room": "blue", Controlled: "red", Quarantine: "amber", Receiving: "green", Dispatch: "green" };
const route = useRoute();
const router = useRouter();
const tab = ref(["unplaced", "areas"].includes(route.query.tab) ? route.query.tab : "shelves");
const o = ref(null);
const locs = ref(null);
const up = ref(null);
const ar = ref(null);
const choices = ref(null);
const error = ref("");
const loading = ref(false);
const busy = ref(false);
const txt = ref("");
const utxt = ref("");
const zone = ref("");
const area = ref("");
const shown = reactive({});
const picked = reactive(new Set());
const target = ref(null);
const locOpen = ref(false);
const locRow = ref(null);
const blockOpen = ref(false);
const areaOpen = ref(false);
const areaRow = ref(null);
let timer = null;

const whLabel = computed(() => o.value?.warehouses.find((w) => w.value === o.value.warehouse)?.label || "");
const qty = (v) => (Math.round(v * 100) / 100).toLocaleString();

function go(k) {
	tab.value = k;
	router.replace({ query: { ...(o.value?.warehouse ? { warehouse: o.value.warehouse } : {}), ...(k === "shelves" ? {} : { tab: k }) } });
	enter();
}

function later() {
	clearTimeout(timer);
	timer = setTimeout(() => loadLocs(), 300);
}
function laterU() {
	clearTimeout(timer);
	timer = setTimeout(() => loadUp(), 300);
}

async function loadOverview(warehouse) {
	error.value = "";
	try {
		o.value = await api("rx_ui.api.shelves.overview", { warehouse: warehouse || null });
	} catch (e) {
		error.value = errorText(e);
	}
}

async function switchTo(w) {
	txt.value = utxt.value = zone.value = area.value = "";
	locs.value = up.value = ar.value = choices.value = null;
	target.value = null;
	picked.clear();
	for (const key of Object.keys(shown)) delete shown[key];
	await loadOverview(w);
	go(tab.value);
}

async function loadLocs(more = false) {
	if (!o.value?.warehouse) return;
	loading.value = true;
	try {
		const r = await api("rx_ui.api.shelves.locations", { warehouse: o.value.warehouse, txt: txt.value || null, zone: zone.value || null, area: area.value || null, start: more ? locs.value.rows.length : 0 });
		locs.value = more ? { ...r, rows: [...locs.value.rows, ...r.rows] } : r;
	} catch (e) {
		error.value = errorText(e);
	} finally {
		loading.value = false;
	}
}

async function loadUp(more = false) {
	try {
		const r = await api("rx_ui.api.shelves.unplaced", { warehouse: o.value.warehouse, txt: utxt.value || null, start: more ? up.value.rows.length : 0 });
		up.value = more ? { ...r, rows: [...up.value.rows, ...r.rows] } : r;
		if (!choices.value) choices.value = await api("rx_ui.api.shelves.shelf_choices", { warehouse: o.value.warehouse });
	} catch (e) {
		error.value = errorText(e);
	}
}

async function loadAreas() {
	try {
		ar.value = await api("rx_ui.api.shelves.areas", { warehouse: o.value.warehouse });
	} catch (e) {
		error.value = errorText(e);
	}
}

async function toggle(r) {
	if (shown[r.name]) {
		delete shown[r.name];
		return;
	}
	shown[r.name] = true;
	try {
		shown[r.name] = await api("rx_ui.api.shelves.location_items", { location: r.name });
	} catch (e) {
		delete shown[r.name];
		error.value = errorText(e);
	}
}

function editLoc(r) {
	locRow.value = r;
	locOpen.value = true;
}
function editArea(r) {
	areaRow.value = r;
	areaOpen.value = true;
}

async function afterShelves() {
	choices.value = null;
	await loadOverview(o.value.warehouse);
	loadLocs();
}
async function afterAreas() {
	await loadOverview(o.value.warehouse);
	loadAreas();
}

async function place() {
	busy.value = true;
	error.value = "";
	try {
		const r = await api("rx_ui.api.shelves.place", { items: [...picked], location: target.value });
		toast.success(`${r.done} item${r.done === 1 ? "" : "s"} put on the shelf`);
		picked.clear();
		await loadOverview(o.value.warehouse);
		await loadUp();
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}

function enter() {
	if (!o.value?.warehouse) return;
	if (tab.value === "shelves" && !locs.value) loadLocs();
	else if (tab.value === "unplaced" && !up.value) loadUp();
	else if (tab.value === "areas" && !ar.value) loadAreas();
}

loadOverview(route.query.warehouse).then(enter);
</script>
