<!-- /count: stock counts (rx_stock). To count: counts open for counting, picked to count (the
     sheet, /count/<name>). Count managers also see All counts (rx_stock.ui_api.count_sessions):
     open ones (set up, counting, to review), posted or cancelled, each opening its page
     (/counts/<name>: lines, sheets, start, close, review and post); and New count. -->
<template>
	<PageTop desk="/app/rx-stock-count-session" title="Stock count" :subtitle="tab === 'all' ? 'Every count: set up, count, review and post' : 'Counts open for counting'" back="/">
		<template v-if="canManage" #actions>
			<Button variant="solid" size="sm" icon-left="lucide-plus" @click="creating = true">New count</Button>
		</template>
		<template v-if="canManage" #mobile>
			<Button variant="ghost" size="md" icon="lucide-plus" label="New count" @click="creating = true" />
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1200px] px-4 py-4 sm:px-5">
		<PageTabs v-if="canManage" v-model="tab" :tabs="tabs" label="Stock counts" />
		<ErrorNote v-if="error" :text="error" class="mb-3" />

		<!-- TO COUNT -->
		<template v-if="tab === 'count'">
			<ListSkeleton v-if="loading" class="mt-2" end="badge" />
			<div v-else-if="!rows.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">
				No count is open for counting.
				<template v-if="canManage">
					<div class="mt-2"><button type="button" class="font-medium text-ink-gray-7 underline" @click="creating = true">Start a new count</button></div>
				</template>
				<template v-else><div class="mt-1">A manager starts one.</div></template>
			</div>
			<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<!-- wide: a table, each detail in its own column -->
				<li class="hidden items-center gap-3 bg-surface-gray-1 px-4 py-2 text-xs font-medium text-ink-gray-5 @3xl:flex" aria-hidden="true">
					<span class="w-9 shrink-0" />
					<span class="min-w-0 flex-1">Count</span>
					<span class="w-48 shrink-0">Store</span>
					<span class="w-28 shrink-0">Type</span>
					<span class="w-28 shrink-0">Date</span>
					<span class="w-32 shrink-0" />
				</li>
				<li v-for="r in rows" :key="r.name">
					<RouterLink :to="`/count/${encodeURIComponent(r.name)}`" class="flex items-center gap-3 px-4 py-3 hover:bg-surface-gray-1">
						<div class="size-9 shrink-0 grid place-items-center rounded-4 bg-surface-gray-2"><span class="lucide-clipboard-check size-4 text-ink-gray-7" /></div>
						<div class="min-w-0 flex-1">
							<div class="truncate text-sm font-medium text-ink-gray-9">{{ r.title || r.name }}</div>
							<div class="truncate text-xs text-ink-gray-5 @3xl:hidden">{{ r.warehouse }} · {{ r.count_type }}<span v-if="r.blind"> · blind</span> · {{ date(r.posting_date) }}</div>
						</div>
						<span class="hidden w-48 shrink-0 truncate text-sm text-ink-gray-7 @3xl:block">{{ r.warehouse }}</span>
						<span class="hidden w-28 shrink-0 text-sm text-ink-gray-7 @3xl:block">{{ r.count_type }}<span v-if="r.blind" class="text-ink-gray-5"> · blind</span></span>
						<span class="hidden w-28 shrink-0 text-sm text-ink-gray-7 @3xl:block">{{ date(r.posting_date) }}</span>
						<span class="flex shrink-0 items-center justify-end gap-3 @3xl:w-32">
							<Badge v-if="r.pending_count" theme="amber" :label="`${r.pending_count} to count`" />
							<span class="lucide-chevron-right size-4 text-ink-gray-4" />
						</span>
					</RouterLink>
				</li>
			</ul>
		</template>

		<!-- ALL COUNTS (managers) -->
		<template v-else>
			<div class="mb-3 rx-chips flex flex-wrap gap-1.5">
				<button
					v-for="f in FILTERS"
					:key="f.k"
					type="button"
					class="rounded-full border px-2.5 py-0.5 text-xs"
					:class="show === f.k ? 'border-transparent bg-surface-gray-9 text-ink-gray-1' : 'border-outline-gray-2 text-ink-gray-7'"
					@click="show = f.k"
				>
					{{ f.l }}
				</button>
			</div>
			<ListSkeleton v-if="all === null" end="badge" />
			<div v-else-if="!all.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">
				{{ show === "open" ? "No count is open." : "Nothing here." }}
				<div v-if="show === 'open'" class="mt-2"><button type="button" class="font-medium text-ink-gray-7 underline" @click="creating = true">Start a new count</button></div>
			</div>
			<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<li v-for="r in all" :key="r.name">
					<RouterLink :to="`/counts/${encodeURIComponent(r.name)}`" class="flex items-center gap-3 px-4 py-3 hover:bg-surface-gray-1">
						<div class="min-w-0 flex-1">
							<div class="truncate text-sm font-medium text-ink-gray-9">{{ r.title || r.name }}</div>
							<div class="truncate text-xs text-ink-gray-5">
								{{ r.name }} · {{ r.warehouse }} · {{ r.count_type }}<span v-if="r.blind"> · blind</span> · {{ date(r.posting_date) }}
								<template v-if="r.counters"> · {{ r.counters }} {{ r.counters === 1 ? "counter" : "counters" }}</template>
							</div>
						</div>
						<span v-if="r.status === 'Counting' && r.pending_count" class="hidden text-xs tabular-nums text-ink-gray-6 sm:inline">{{ r.pending_count }} of {{ r.lines }} to count</span>
						<span v-else-if="['Review', 'Submitted'].includes(r.status) && r.difference_amount" class="hidden text-xs tabular-nums sm:inline" :class="r.difference_amount < 0 ? 'text-ink-red-7' : 'text-ink-green-7'">{{ money(r.difference_amount, r.currency) }}</span>
						<Badge :theme="STATUS[r.status]?.theme || 'gray'" :label="STATUS[r.status]?.label || r.status" />
						<span class="lucide-chevron-right size-4 text-ink-gray-4" />
					</RouterLink>
				</li>
			</ul>
			<ListFoot :shown="(all || []).length" :more="more" :loading="loadingAll" @more="loadAll(all.length)" />
		</template>
	</div>
	<NewCountDialog v-if="canManage" v-model:open="creating" />
</template>

<script setup>
import ListFoot from "@/components/ListFoot.vue";
import { computed, defineAsyncComponent, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Badge, Button } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTabs from "@/components/PageTabs.vue";
import PageTop from "@/components/PageTop.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { api, errorText } from "@/api";
import { date, money } from "@/format";
import { STATUS } from "./countStatus";

const NewCountDialog = defineAsyncComponent(() => import("./NewCountDialog.vue"));
const FILTERS = [
	{ k: "open", l: "Open" },
	{ k: "Submitted", l: "Posted" },
	{ k: "Cancelled", l: "Cancelled" },
	{ k: "all", l: "All" },
];

const route = useRoute();
const router = useRouter();
const rows = ref([]);
const loading = ref(true);
const error = ref("");
const canManage = ref(false);
const tab = ref(route.query.tab === "all" ? "all" : "count");
const show = ref("open");
const all = ref(null);
const more = ref(false);
const loadingAll = ref(false);
const creating = ref(false);

const tabs = computed(() => [
	{ k: "count", l: "To count", n: rows.value.length || null },
	{ k: "all", l: "All counts" },
]);

async function loadAll(start = 0) {
	loadingAll.value = true;
	try {
		const r = await api("rx_stock.ui_api.count_sessions", { status: show.value, start, limit: 50 });
		canManage.value = r.can_manage;
		all.value = start ? [...(all.value || []), ...r.rows] : r.rows;
		more.value = r.more;
	} catch (e) {
		error.value = errorText(e);
	} finally {
		loadingAll.value = false;
	}
}

watch(show, () => {
	all.value = null;
	loadAll();
});
watch(tab, (t) => router.replace({ query: t === "all" ? { tab: "all" } : {} }));

onMounted(async () => {
	try {
		const [open] = await Promise.all([api("rx_stock.ui_api.open_sessions"), loadAll()]);
		rows.value = open;
		if (!canManage.value) tab.value = "count";
	} catch (e) {
		error.value = errorText(e);
	} finally {
		loading.value = false;
	}
});
</script>
