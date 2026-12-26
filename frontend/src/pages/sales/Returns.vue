<!-- /returns: returns made (rx_ui.api.return_notes) — from customers (credit notes: at the till
     or to the account) and to suppliers (goods returns and debit notes), newest first, over a
     period, with how many and how much; each opens its document, and the sale or delivery it
     was against. -->
<template>
	<PageTop :desk="kind === 'suppliers' ? '/app/purchase-receipt?is_return=1' : '/app/sales-invoice?is_return=1'" title="Returns" subtitle="What came back from customers and went back to suppliers" back="/">
		<template v-if="o?.kinds.suppliers && canSupplierReturn" #mobile>
			<RouterLink to="/supplier-return"><Button variant="ghost" size="md" icon="lucide-package-minus" label="Return to supplier" /></RouterLink>
		</template>
		<template v-if="o?.kinds.suppliers && canSupplierReturn" #actions>
			<RouterLink to="/supplier-return"><Button variant="subtle" size="sm" icon-left="lucide-package-minus">Return to supplier</Button></RouterLink>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1200px] px-4 py-4 sm:px-5">
		<PageTabs v-if="tabs.length > 1" v-model="kind" :tabs="tabs" label="Returns" />
		<StickyBar>
			<div class="mb-3 flex flex-wrap items-center gap-2">
				<label class="flex h-9 w-full min-w-0 items-center gap-2 @xl:w-auto @xl:flex-1 rounded-4 border border-outline-gray-2 bg-surface-base px-3">
					<span class="lucide-search size-4 shrink-0 text-ink-gray-5" />
					<input v-model="txt" type="search" class="min-w-0 flex-1 border-0 bg-transparent p-0 text-sm shadow-none placeholder:text-ink-gray-4 focus:ring-0" :placeholder="kind === 'customers' ? 'Customer, credit note or sale' : 'Supplier, return or delivery'" aria-label="Find a return" @input="later" />
				</label>
				<div class="flex rounded-4 bg-surface-gray-2 p-0.5 text-xs" role="tablist" aria-label="Period">
					<button v-for="p in PERIODS" :key="p.k" type="button" role="tab" :aria-selected="period === p.k" class="rounded-3 px-2.5 py-1.5" :class="period === p.k ? 'bg-surface-base text-ink-gray-9 shadow-sm' : 'text-ink-gray-6'" @click="period = p.k">{{ p.l }}</button>
				</div>
			</div>
		</StickyBar>
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<ListSkeleton v-if="!o && !error" :rows="8" end="amount" />
		<template v-else-if="o">
			<div v-if="o.totals.some((t) => t.count)" class="mb-3 flex flex-wrap gap-x-6 gap-y-1 text-sm">
				<span v-for="t in o.totals" :key="t.label" class="text-ink-gray-6">{{ t.label }}: <span class="font-medium tabular-nums text-ink-gray-9">{{ t.count }}</span> · <span class="tabular-nums text-ink-gray-9">{{ money(t.value, o.currency) }}</span></span>
			</div>
			<div v-if="!o.rows.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">{{ txt ? "Nothing matches." : kind === "customers" ? "No customer returns in this period." : "Nothing returned to suppliers in this period." }}</div>
			<ul v-else class="relative divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<RxLoader cover :show="loading" compact />
				<li class="hidden items-center gap-3 bg-surface-gray-1 px-4 py-2 text-xs font-medium text-ink-gray-5 @3xl:flex" aria-hidden="true">
					<span class="w-24 shrink-0">Date</span>
					<span class="min-w-0 flex-1">{{ kind === "customers" ? "Customer" : "Supplier" }}</span>
					<span class="w-44 shrink-0">Against</span>
					<span class="w-48 shrink-0">Why</span>
					<span class="w-28 shrink-0 text-end">Amount</span>
					<span class="w-32 shrink-0" />
				</li>
				<li v-for="r in o.rows" :key="r.doctype + r.name" class="flex items-center gap-3 px-4 py-2.5 hover:bg-surface-gray-1">
					<span class="hidden w-24 shrink-0 text-sm text-ink-gray-7 @3xl:block">{{ date(r.date) }}</span>
					<span class="min-w-0 flex-1">
						<RouterLink v-if="r.to" :to="r.to" class="block truncate text-sm text-ink-gray-9 hover:underline">{{ r.party_name }}</RouterLink>
						<a v-else :href="r.href" class="block truncate text-sm text-ink-gray-9 hover:underline">{{ r.party_name }}</a>
						<span class="block truncate text-xs text-ink-gray-5">{{ r.name }}<span class="@3xl:hidden"> · {{ date(r.date) }} · {{ r.kind.toLowerCase() }}<template v-if="r.reason"> · {{ r.reason }}</template></span></span>
					</span>
					<span class="hidden w-44 shrink-0 truncate text-sm @3xl:block">
						<RouterLink v-if="r.against_to" :to="r.against_to" class="text-ink-gray-7 hover:underline">{{ r.against }}</RouterLink>
						<span v-else class="text-ink-gray-5">{{ r.against || "—" }}</span>
					</span>
					<span class="hidden w-48 shrink-0 truncate text-sm text-ink-gray-7 @3xl:block" :title="r.reason">{{ r.reason || "—" }}</span>
					<span class="w-28 shrink-0 text-end text-sm tabular-nums text-ink-gray-9">{{ money(r.amount, r.currency) }}</span>
					<span class="shrink-0 items-center justify-end gap-1.5 @3xl:flex @3xl:w-32" :class="r.draft ? 'flex' : 'hidden'">
						<Badge v-if="r.draft" theme="amber" label="Draft" />
						<Badge v-else :theme="r.kind === 'Debit note' ? 'blue' : 'gray'" :label="r.kind" />
					</span>
				</li>
			</ul>
			<ListFoot :shown="o.rows.length" :more="o.more" :loading="loading" @more="load(true)" />
		</template>
	</div>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Badge, Button } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import ListFoot from "@/components/ListFoot.vue";
import PageTabs from "@/components/PageTabs.vue";
import PageTop from "@/components/PageTop.vue";
import RxLoader from "@/components/RxLoader.vue";
import StickyBar from "@/components/StickyBar.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { api, errorText } from "@/api";
import { bootNow } from "@/boot";
import { date, money } from "@/format";

const PERIODS = [
	{ k: "30", l: "30 days" },
	{ k: "90", l: "90 days" },
	{ k: "365", l: "12 months" },
	{ k: "all", l: "All" },
];
const route = useRoute();
const router = useRouter();
const canSupplierReturn = (bootNow()?.actions || []).some((a) => a.key === "supplier-return");
const kind = ref(route.query.kind === "suppliers" ? "suppliers" : "customers");
const period = ref(PERIODS.some((p) => p.k === route.query.period) ? route.query.period : "30");
const txt = ref("");
const o = ref(null);
const loading = ref(false);
const error = ref("");

const tabs = computed(() => [
	...(o.value?.kinds.customers !== false ? [{ k: "customers", l: "From customers" }] : []),
	...(o.value?.kinds.suppliers !== false ? [{ k: "suppliers", l: "To suppliers" }] : []),
]);

let seq = 0;
async function load(next = false) {
	const mine = ++seq;
	loading.value = true;
	error.value = "";
	try {
		const r = await api("rx_ui.api.return_notes.overview", { kind: kind.value, period: period.value, txt: txt.value, start: next ? o.value.rows.length : 0 });
		if (mine !== seq) return;
		o.value = next ? { ...r, rows: [...o.value.rows, ...r.rows] } : r;
		if (r.kind !== kind.value) kind.value = r.kind; // the only list this person may see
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
watch([kind, period], ([k, p]) => {
	router.replace({ query: { ...(k === "suppliers" ? { kind: k } : {}), ...(p !== "30" ? { period: p } : {}) } });
	load();
}, { immediate: true });
</script>
