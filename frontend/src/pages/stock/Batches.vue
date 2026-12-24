<!-- /batches: the batches in my warehouses — with stock, expiring soon, expired — or every
     batch (rx_ui.api.batches), by item, batch number or name; each opens its page. -->
<template>
	<PageTop desk="/app/batch" title="Batches" subtitle="In your warehouses: stock, expiry and where each came from" back="/" />
	<div class="@container mx-auto w-full max-w-[1200px] px-4 py-4 sm:px-5">
		<PageTabs v-model="show" :tabs="tabs" label="Batches" />
		<StickyBar>
			<label class="mb-3 flex h-9 items-center gap-2 rounded-4 border border-outline-gray-2 bg-surface-base px-3">
				<span class="lucide-search size-4 shrink-0 text-ink-gray-5" />
				<input v-model="txt" type="search" class="min-w-0 flex-1 border-0 bg-transparent p-0 text-sm shadow-none focus:ring-0" placeholder="Batch number, item code or name" aria-label="Find a batch" @input="later" />
			</label>
		</StickyBar>
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<ListSkeleton v-if="!o && !error" :rows="8" end="badge" />
		<template v-else-if="o">
			<div v-if="!o.rows.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">{{ txt ? "Nothing matches." : EMPTY[show] }}</div>
			<ul v-else class="relative divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<RxLoader cover :show="loading" compact />
				<li class="hidden items-center gap-3 bg-surface-gray-1 px-4 py-2 text-xs font-medium text-ink-gray-5 @3xl:flex" aria-hidden="true">
					<span class="min-w-0 flex-1">Item</span>
					<span class="w-40 shrink-0">Batch</span>
					<span class="w-28 shrink-0">Expires</span>
					<span class="w-28 shrink-0 text-end">Here</span>
					<span class="w-36 shrink-0" />
				</li>
				<li v-for="r in o.rows" :key="r.batch_no">
					<RouterLink :to="`/batches/${encodeURIComponent(r.batch_no)}`" class="flex items-center gap-3 px-4 py-2.5 hover:bg-surface-gray-1" :class="r.disabled ? 'opacity-60' : ''">
						<span class="min-w-0 flex-1">
							<span class="block truncate text-sm text-ink-gray-9">{{ r.item_name }}</span>
							<span class="block truncate text-xs text-ink-gray-5 @3xl:hidden">{{ r.batch_no }}<template v-if="r.expiry_date"> · expires {{ date(r.expiry_date) }}</template> · {{ r.qty ? `${qty(r.qty)} ${r.uom || ""} here` : "none here" }}</span>
							<span class="hidden truncate text-xs text-ink-gray-5 @3xl:block">{{ r.item_code }}</span>
						</span>
						<span class="hidden w-40 shrink-0 truncate text-sm text-ink-gray-7 @3xl:block">{{ r.batch_no }}</span>
						<span class="hidden w-28 shrink-0 text-sm text-ink-gray-7 @3xl:block">{{ r.expiry_date ? date(r.expiry_date) : "—" }}</span>
						<span class="hidden w-28 shrink-0 text-end text-sm tabular-nums text-ink-gray-8 @3xl:block">{{ r.qty ? `${qty(r.qty)} ${r.uom || ""}` : "—" }}</span>
						<span class="flex shrink-0 items-center justify-end gap-2 @3xl:w-36">
							<Badge v-if="r.disabled" theme="gray" label="Switched off" />
							<Badge v-else-if="r.expired" theme="red" :label="r.days === -1 ? 'Expired yesterday' : `Expired ${-r.days} d ago`" />
							<Badge v-else-if="r.soon" theme="amber" :label="r.days === 0 ? 'Expires today' : `${r.days} d left`" />
							<span class="lucide-chevron-right size-4 text-ink-gray-4" />
						</span>
					</RouterLink>
				</li>
			</ul>
			<ListFoot :shown="o.rows.length" :more="o.more" :loading="loading" @more="load(true)" />
		</template>
	</div>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Badge } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import ListFoot from "@/components/ListFoot.vue";
import PageTabs from "@/components/PageTabs.vue";
import PageTop from "@/components/PageTop.vue";
import RxLoader from "@/components/RxLoader.vue";
import StickyBar from "@/components/StickyBar.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { api, errorText } from "@/api";
import { date, qty } from "@/format";

const EMPTY = { here: "No batch has stock in your warehouses.", expiring: "Nothing expires soon.", expired: "No expired stock in your warehouses.", all: "No batches yet." };
const route = useRoute();
const router = useRouter();
const show = ref(["here", "expiring", "expired", "all"].includes(route.query.show) ? route.query.show : "here");
const txt = ref("");
const o = ref(null);
const loading = ref(false);
const error = ref("");

const tabs = computed(() => [
	{ k: "here", l: "With stock", n: o.value?.counts.here },
	{ k: "expiring", l: "Expiring", n: o.value?.counts.expiring, tone: "bg-surface-amber-2 text-ink-amber-8" },
	{ k: "expired", l: "Expired", n: o.value?.counts.expired, tone: "bg-surface-red-2 text-ink-red-7" },
	{ k: "all", l: "All batches" },
]);

let seq = 0;
async function load(next = false) {
	const mine = ++seq;
	loading.value = true;
	error.value = "";
	try {
		const r = await api("rx_ui.api.batches.overview", { show: show.value, txt: txt.value, start: next ? o.value.rows.length : 0 });
		if (mine !== seq) return;
		o.value = next ? { ...r, rows: [...o.value.rows, ...r.rows] } : r;
	} catch (e) {
		error.value = errorText(e);
	} finally {
		if (mine === seq) loading.value = false;
	}
}
let timer = null;
function later() {
	clearTimeout(timer);
	timer = setTimeout(() => load(), 250);
}
watch(show, (s) => {
	router.replace({ query: s === "here" ? {} : { show: s } });
	load();
}, { immediate: true });
</script>
