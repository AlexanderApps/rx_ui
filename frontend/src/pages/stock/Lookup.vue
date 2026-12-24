<!-- Item lookup / price check: scan or search; the item's prices, stock here by batch and
     expiry, its shelf, and which branches have it (to ask them). The phones' Scan tab. -->
<template>
	<!-- on the phone it's the Scan tab: a back only when another page opened an item here -->
	<PageTop :desk="it?.desk_url || '/app/item'" title="Item lookup" :subtitle="it ? it.item_code : 'Price, stock, where it is'" :back="openedFrom ? '/' : undefined">
		<template #actions>
			<RouterLink to="/items"><Button variant="ghost" size="sm" icon-left="lucide-list">All items</Button></RouterLink>
		</template>
		<template #mobile>
			<RouterLink to="/items"><Button variant="ghost" size="md" icon="lucide-list" label="All items" /></RouterLink>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ScanBox ref="scanBox" autofocus @scan="scan" @search="search" />
		<ErrorNote v-if="error" :text="error" class="mt-3" />
		<div v-if="busy" class="mt-3 text-sm text-ink-gray-5">Looking…</div>

		<ul v-if="matches.length && !it" class="mt-3 divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
			<li v-for="m in matches" :key="m.item_code">
				<button class="flex w-full items-center gap-3 px-4 py-3 text-left hover:bg-surface-gray-1" @click="open(m.item_code)">
					<div class="min-w-0 flex-1">
						<div class="truncate text-sm font-medium text-ink-gray-9">{{ m.item_name }}</div>
						<div class="text-xs text-ink-gray-5">{{ m.item_code }}</div>
					</div>
					<span class="lucide-chevron-right size-4 text-ink-gray-4" />
				</button>
			</li>
		</ul>
		<div v-else-if="searched && !it && !busy && !error" class="mt-3 rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-6 text-center text-sm text-ink-gray-5">Nothing found.</div>

		<template v-if="it">
			<!-- wide: the item, other branches and the desk link on the left; stock here on the right.
			     Phones keep the reading order: item, here, other branches. -->
			<div class="mt-4 grid items-start gap-x-6 gap-y-4 @3xl:grid-cols-[minmax(0,2fr)_minmax(0,3fr)] @3xl:grid-rows-[auto_auto_1fr]">
				<div class="min-w-0 @3xl:col-start-1 @3xl:row-start-1">
					<section class="rounded-6 border border-outline-gray-1 bg-surface-base p-4">
						<div class="flex gap-3">
							<img v-if="it.image" :src="it.image" alt="" class="size-16 shrink-0 rounded-4 object-cover" />
							<div class="min-w-0 flex-1">
								<div class="text-base font-semibold text-ink-gray-9">{{ it.item_name }}</div>
								<div class="text-xs text-ink-gray-5">{{ it.item_code }} · {{ it.stock_uom }}</div>
								<div v-if="it.description" class="mt-1 line-clamp-2 text-xs text-ink-gray-6">{{ it.description }}</div>
							</div>
						</div>
						<div class="mt-3 flex flex-wrap gap-2">
							<div v-for="p in it.prices" :key="p.price_list + p.uom" class="rounded-4 bg-surface-gray-2 px-3 py-2">
								<div class="text-lg font-semibold tabular-nums text-ink-gray-9">{{ money(p.rate, p.currency) }}</div>
								<div class="text-xs text-ink-gray-5">per {{ p.uom }} · {{ p.price_list }}</div>
							</div>
							<div v-if="!it.prices.length" class="text-sm text-ink-gray-5">No selling price set for your tills.</div>
						</div>
						<div class="mt-3 flex flex-wrap gap-2">
							<Button v-if="it.can_price" variant="subtle" size="sm" icon-left="lucide-tag" @click="priceOpen = true">{{ it.prices.length ? "Change price" : "Set a price" }}</Button>
							<Button v-if="it.alternatives" variant="subtle" size="sm" icon-left="lucide-replace" @click="altOpen = true">Alternatives</Button>
							<Button v-if="it.can_duplicate" variant="subtle" size="sm" icon-left="lucide-copy" @click="dupOpen = true">Duplicate</Button>
						</div>
					</section>
				</div>
				<div class="min-w-0 @3xl:col-start-2 @3xl:row-span-3 @3xl:row-start-1">
					<section>
						<h2 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Here</h2>
						<div v-if="!it.warehouses.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-4 text-sm text-ink-gray-6">None in your branch.</div>
						<div v-if="it.home" class="mb-2 flex items-center gap-2 rounded-6 border border-dashed border-outline-gray-2 px-4 py-2.5 text-sm">
							<span class="flex-1 text-ink-gray-7">{{ it.home.shelf ? `Shelf ${it.home.shelf}` : "No shelf" }} at {{ it.home.label }}</span>
							<button class="text-xs font-medium text-ink-gray-7 hover:text-ink-gray-9" @click="openShelf(it.home)">{{ it.home.shelf ? "Change" : "Set the shelf" }}</button>
						</div>
						<div v-for="w in it.warehouses" :key="w.warehouse" class="mb-2 rounded-6 border border-outline-gray-1 bg-surface-base">
							<div class="flex items-center justify-between px-4 py-3">
								<div>
									<div class="text-sm font-medium text-ink-gray-9">{{ w.label }}</div>
									<div v-if="w.shelf || it.can_shelf" class="text-xs text-ink-gray-5">
										{{ w.shelf ? `Shelf ${w.shelf}` : "No shelf" }}
										<button v-if="it.can_shelf" class="ms-1 font-medium text-ink-gray-7 hover:text-ink-gray-9" @click="openShelf(w)">{{ w.shelf ? "Change" : "Set" }}</button>
									</div>
								</div>
								<div class="text-lg font-semibold tabular-nums text-ink-gray-9">{{ qty(w.qty) }} <span class="text-xs font-normal text-ink-gray-5">{{ it.stock_uom }}</span></div>
							</div>
							<ul v-if="w.batches.length" class="divide-y divide-outline-gray-1 border-t border-outline-gray-1">
								<li v-for="b in shown(w)" :key="b.batch_no" class="flex items-center gap-3 px-4 py-2 text-sm" :class="{ 'bg-surface-gray-1': b.batch_no === it.scanned_batch }">
									<span class="min-w-0 flex-1 truncate text-ink-gray-8"><RouterLink v-if="canBatches" :to="`/batches/${encodeURIComponent(b.batch_no)}`" class="hover:underline">{{ b.batch_no }}</RouterLink><template v-else>{{ b.batch_no }}</template><span v-if="b.batch_no === it.scanned_batch" class="text-ink-gray-5"> (scanned)</span></span>
									<Badge v-if="b.expired" theme="red" label="Expired" />
									<Badge v-else-if="b.soon" theme="amber" label="Expires soon" />
									<span class="w-28 text-right text-xs text-ink-gray-5">{{ b.expiry_date ? date(b.expiry_date) : "no expiry" }}</span>
									<span class="w-14 text-right tabular-nums text-ink-gray-9">{{ qty(b.qty) }}</span>
								</li>
							</ul>
							<button v-if="w.batches.length > shown(w).length" class="w-full border-t border-outline-gray-1 px-4 py-2 text-left text-xs font-medium text-ink-gray-6 hover:text-ink-gray-9" @click="all[w.warehouse] = true">
								Show all {{ w.batches.length }} batches
							</button>
						</div>
					</section>
				</div>
				<div class="min-w-0 @3xl:col-start-1 @3xl:row-start-2">
					<section v-if="it.other_branches.length">
						<h2 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Other branches</h2>
						<div class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
							<div v-for="o in it.other_branches" :key="o.branch" class="flex items-center justify-between px-4 py-2.5 text-sm">
								<span class="text-ink-gray-8">{{ o.label }}</span>
								<span class="tabular-nums text-ink-gray-9">{{ qty(o.qty) }} {{ it.stock_uom }}</span>
							</div>
						</div>
						<RouterLink v-if="it.can_request" :to="`/f/material_request/new?material_request_type=Material%20Transfer&item=${encodeURIComponent(it.item_code)}`" class="mt-2 inline-block">
							<Button variant="subtle" size="sm" icon-left="lucide-clipboard-list">Ask a branch for it</Button>
						</RouterLink>
					</section>
				</div>
				<div class="min-w-0 @3xl:col-start-1 @3xl:row-start-3">
					<a :href="it.desk_url" class="block text-sm text-ink-gray-6 hover:text-ink-gray-9">Open {{ it.item_code }} in the desk →</a>
				</div>
			</div>
		</template>
	</div>
	<AlternativesDialog v-if="it?.alternatives" v-model:open="altOpen" :item-code="it.item_code" :item-name="it.item_name" @open="(c) => ((altOpen = false), open(c))" />
	<PriceDialog v-if="it" v-model:open="priceOpen" :item-code="it.item_code" @saved="open(it.item_code)" />
	<DuplicateItemDialog v-if="it?.can_duplicate" v-model:open="dupOpen" :item-code="it.item_code" @made="(c) => router.push({ path: '/lookup', query: { item: c } })" />
	<ShelfDialog v-if="it && shelfAt" v-model:open="shelfOpen" :item-code="it.item_code" :warehouse="shelfAt.warehouse" :label="shelfAt.label" @saved="open(it.item_code)" />
</template>

<script setup>
import { ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Badge, Button } from "frappe-ui";
import AlternativesDialog from "@/components/AlternativesDialog.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import PriceDialog from "@/components/PriceDialog.vue";
import DuplicateItemDialog from "@/components/DuplicateItemDialog.vue";
import ScanBox from "@/components/ScanBox.vue";
import ShelfDialog from "@/components/ShelfDialog.vue";
import { api, errorText } from "@/api";
import { bootNow } from "@/boot";
import { date, money, qty } from "@/format";
import { isMobile } from "@/screen";

const it = ref(null);
const priceOpen = ref(false);
const altOpen = ref(false);
const dupOpen = ref(false);
// a batch opens its own page (Batches) for those who have it
const canBatches = (bootNow()?.actions || []).some((a) => a.key === "batches");
const shelfOpen = ref(false);
const shelfAt = ref(null);
function openShelf(w) {
	shelfAt.value = { warehouse: w.warehouse, label: w.label };
	shelfOpen.value = true;
}
const matches = ref([]);
const busy = ref(false);
const error = ref("");
const searched = ref(false);
const scanBox = ref(null);
const all = ref({});
// a long list: the expired and expiring ones, the scanned one, then the next few
function shown(w) {
	if (all.value[w.warehouse] || w.batches.length <= 6) return w.batches;
	const keep = w.batches.filter((b) => b.expired || b.soon || b.batch_no === it.value?.scanned_batch);
	const rest = w.batches.filter((b) => !keep.includes(b)).slice(0, Math.max(3, 6 - keep.length));
	return [...keep, ...rest];
}
let n = 0;

async function run(fn) {
	const me = ++n;
	busy.value = true;
	error.value = "";
	try {
		const got = await fn();
		if (me === n) return got;
	} catch (e) {
		if (me === n) error.value = errorText(e);
	} finally {
		if (me === n) busy.value = false;
	}
	return null;
}

// a scan (Enter) empties the box for the next one; typing keeps what's typed
async function scan(code, scanned = true) {
	const r = await run(() => api("rx_ui.api.stock.lookup", { code }));
	if (!r) return;
	searched.value = true;
	it.value = r.item || null;
	all.value = {};
	matches.value = r.matches || [];
	if (r.item && scanned) scanBox.value?.reset();
}

async function search(txt) {
	if (!txt) {
		matches.value = [];
		searched.value = false;
		return;
	}
	it.value = null;
	await scan(txt, false);
}

// /lookup?item=<code>: open that item's card (from Stock health and other pages)
const route = useRoute();
const router = useRouter();
const openedFrom = !!route.query.item;
watch(
	() => route.query.item,
	(code) => code && open(String(code)),
	{ immediate: true },
);

async function open(code) {
	const r = await run(() => api("rx_ui.api.stock.card", { item_code: code }));
	if (r) {
		it.value = r;
		scanBox.value?.reset();
	}
}
</script>
