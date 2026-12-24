<!-- /pick-lists (rx_ui.api.pick_lists): pick lists in the person's warehouses. Open: drafts
     being picked; Confirmed: picked, waiting to be delivered; All: the latest. Each opens
     its page (change what was picked, print, confirm). -->
<template>
	<PageTop title="Pick lists" subtitle="What to take from the shelves, for orders and transfers" back="/">
		<template #actions>
			<a href="/app/pick-list" title="In the desk"><Button variant="ghost" size="sm" icon-left="lucide-external-link">In the desk</Button></a>
		</template>
		<template #mobile>
			<a href="/app/pick-list"><Button variant="ghost" size="md" icon="lucide-external-link" label="In the desk" /></a>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<PageTabs v-model="state" :tabs="tabs" label="Pick lists" />
		<StickyBar>
			<label class="mb-3 flex h-9 items-center gap-2 rounded-4 border border-outline-gray-2 bg-surface-base px-3">
				<span class="lucide-search size-4 shrink-0 text-ink-gray-5" />
				<input v-model="txt" type="search" class="min-w-0 flex-1 border-0 bg-transparent p-0 text-sm shadow-none focus:ring-0" placeholder="Pick list, customer, order or item" aria-label="Find a pick list" @input="later" />
			</label>
		</StickyBar>
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<ListSkeleton v-if="!d && !error" class="mt-2" />
		<template v-else-if="d">
			<div v-if="!d.rows.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-10 text-center text-sm text-ink-gray-5">
				{{ state === "open" ? "No pick list waiting to be picked." : state === "confirmed" ? "Nothing picked is waiting to be delivered." : "No pick lists." }}
			</div>
			<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<li v-for="r in d.rows" :key="r.name">
					<RouterLink :to="`/pick-lists/${encodeURIComponent(r.name)}`" class="flex items-center gap-3 px-4 py-3 hover:bg-surface-gray-1">
						<span class="lucide-list-checks size-4 shrink-0 text-ink-gray-5" />
						<div class="min-w-0 flex-1">
							<div class="truncate text-sm font-medium text-ink-gray-9">{{ r.for || r.name }}</div>
							<div class="truncate text-xs text-ink-gray-5">{{ [r.name, r.kind, `${r.lines} ${r.lines === 1 ? "line" : "lines"}`, date(r.date)].join(" · ") }}</div>
						</div>
						<Badge :theme="tone(r.state)" :label="label(r.state)" />
					</RouterLink>
				</li>
			</ul>
		</template>
	</div>
</template>

<script setup>
import StickyBar from "@/components/StickyBar.vue";
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Badge, Button } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTabs from "@/components/PageTabs.vue";
import PageTop from "@/components/PageTop.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { api, errorText } from "@/api";
import { date } from "@/format";

const route = useRoute();
const router = useRouter();
const state = ref(["open", "confirmed", "all"].includes(route.query.state) ? route.query.state : "open");
const txt = ref("");
const d = ref(null);
const error = ref("");
const tabs = computed(() => [
	{ k: "open", l: "Open", n: d.value?.counts.open, tone: "bg-surface-amber-2 text-ink-amber-8" },
	{ k: "confirmed", l: "Confirmed", n: d.value?.counts.confirmed },
	{ k: "all", l: "All" },
]);
const label = (s) => ({ Draft: "To pick", Open: "Picked", "Partly Delivered": "Partly delivered" })[s] || s;
const tone = (s) => (s === "Draft" ? "amber" : s === "Completed" ? "green" : s === "Cancelled" ? "gray" : "blue");

async function load() {
	error.value = "";
	try {
		d.value = await api("rx_ui.api.pick_lists.pick_lists", { state: state.value, txt: txt.value });
	} catch (e) {
		error.value = errorText(e);
	}
}
let t;
const later = () => (clearTimeout(t), (t = setTimeout(load, 300)));
watch(state, (v) => {
	router.replace({ query: { ...route.query, state: v } });
	load();
});
load();
</script>
