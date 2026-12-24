<!-- /items: every item, a page at a time (rx_ui.api.stock.items_list): name, code, group,
     generic, stock in the person's warehouses, the till's price; search (name, code,
     generic), by group, in stock / out of stock / disabled. Each opens its card (Item lookup).
     "In the desk": ERPNext's Item list. Links to the item set-up screens (kept out of the sidebar). -->
<template>
	<PageTop title="Items" subtitle="Every item: stock here and the till's price" back="/lookup" :crumbs="[{ label: 'Item lookup', to: '/lookup' }]">
		<template #actions>
			<a href="/app/item" title="Item list in the desk"><Button variant="ghost" size="sm" icon-left="lucide-external-link">In the desk</Button></a>
			<RouterLink v-if="canNew" to="/new-item"><Button variant="solid" size="sm" icon-left="lucide-plus">New item</Button></RouterLink>
		</template>
		<template #mobile>
			<a href="/app/item"><Button variant="ghost" size="md" icon="lucide-external-link" label="Item list in the desk" /></a>
			<RouterLink v-if="canNew" to="/new-item"><Button variant="ghost" size="md" icon="lucide-plus" label="New item" /></RouterLink>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ScreenLinks :keys="['generics', 'bundles', 'item-names', 'shelves']" class="mb-3" />
		<StickyBar>
			<div class="mb-3 flex flex-wrap items-center gap-2">
				<label class="flex h-9 min-w-[12rem] flex-1 items-center gap-2 rounded-4 border border-outline-gray-2 bg-surface-base px-3">
					<span class="lucide-search size-4 shrink-0 text-ink-gray-5" />
					<input v-model="txt" type="search" class="min-w-0 flex-1 border-0 bg-transparent p-0 text-sm shadow-none focus:ring-0" placeholder="Name, code or generic" aria-label="Find an item" @input="later" />
				</label>
				<div class="w-52"><Choice v-model="group" :options="[{ value: '', label: 'Every group' }, ...groups]" label="Group" :searchable="true" @change="load()" /></div>
			</div>
			<div class="mb-3 rx-chips flex flex-wrap gap-1.5">
				<button v-for="s in SHOW" :key="s.k" type="button" class="rounded-full border px-2.5 py-0.5 text-xs" :class="show === s.k ? 'border-transparent bg-surface-gray-9 text-ink-gray-1' : 'border-outline-gray-2 text-ink-gray-7'" @click="show = s.k; load()">{{ s.l }}</button>
			</div>
		</StickyBar>
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<ListSkeleton v-if="!o && !error" class="mt-2" end="amount" />
		<template v-else-if="o">
			<div v-if="!o.rows.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">No item matches.</div>
			<ul v-else class="relative divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<RxLoader cover :show="loading" compact />
				<li v-for="r in o.rows" :key="r.item_code">
					<RouterLink :to="{ path: '/lookup', query: { item: r.item_code } }" class="flex items-center gap-3 px-4 py-2.5 hover:bg-surface-gray-1" :class="r.disabled ? 'opacity-60' : ''">
						<div class="min-w-0 flex-1">
							<div class="truncate text-sm text-ink-gray-9">{{ r.item_name }}</div>
							<div class="truncate text-xs text-ink-gray-5">{{ [r.item_code !== r.item_name ? r.item_code : null, r.item_group, r.generic].filter(Boolean).join(" · ") }}</div>
						</div>
						<div class="shrink-0 text-end">
							<div v-if="r.price != null" class="text-sm tabular-nums text-ink-gray-8">{{ money(r.price, o.currency) }}</div>
							<div class="text-xs tabular-nums" :class="r.stock == null ? 'text-ink-gray-4' : r.stock > 0 ? 'text-ink-gray-6' : 'text-ink-red-6'">{{ r.stock == null ? "not stocked" : `${qty(r.stock)} ${r.uom}` }}</div>
						</div>
						<span class="lucide-chevron-right size-4 shrink-0 text-ink-gray-4" />
					</RouterLink>
				</li>
			</ul>
			<div class="mt-3 flex items-center justify-between gap-3">
				<span class="text-xs text-ink-gray-5">{{ o.rows.length }} shown{{ o.price_list ? ` · prices from ${o.price_list}` : "" }}</span>
				<Button v-if="o.more" variant="subtle" size="sm" :loading="loading" @click="load(true)">Show more</Button>
			</div>
		</template>
	</div>
</template>

<script setup>
import StickyBar from "@/components/StickyBar.vue";
import ScreenLinks from "@/components/ScreenLinks.vue";
import { ref } from "vue";
import { Button } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import RxLoader from "@/components/RxLoader.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { api, errorText } from "@/api";
import { bootNow } from "@/boot";
import { money, qty } from "@/format";

const SHOW = [
	{ k: "", l: "All" },
	{ k: "in_stock", l: "In stock here" },
	{ k: "out", l: "Out of stock" },
	{ k: "disabled", l: "Disabled" },
];
const canNew = (bootNow()?.actions || []).some((a) => a.key === "new-item");
const o = ref(null);
const groups = ref([]);
const error = ref("");
const loading = ref(false);
const txt = ref("");
const group = ref("");
const show = ref("");
let timer = null;

function later() {
	clearTimeout(timer);
	timer = setTimeout(() => load(), 300);
}

async function load(more = false) {
	loading.value = true;
	error.value = "";
	try {
		const r = await api("rx_ui.api.stock.items_list", { txt: txt.value || null, item_group: group.value || null, show: show.value || null, start: more ? o.value.rows.length : 0 });
		if (r.groups) groups.value = r.groups;
		o.value = more ? { ...r, rows: [...o.value.rows, ...r.rows] } : r;
	} catch (e) {
		error.value = errorText(e);
	} finally {
		loading.value = false;
	}
}

load();
</script>
