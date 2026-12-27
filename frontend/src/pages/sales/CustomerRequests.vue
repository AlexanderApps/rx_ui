<!-- /requests: products promised to a customer (rx_stock's Rx Customer Request, through
     rx_ui.api.customer_requests): who, phone, branch, needed by (late flagged), what's asked
     and how far along; by status and branch, search by name, phone or product; take a new
     one (?new=1 opens it). Each opens its page. -->
<template>
	<PageTop desk="/app/rx-customer-request" title="Customer requests" subtitle="Products promised to customers" back="/">
		<template #actions>
			<Button variant="solid" size="sm" icon-left="lucide-plus" @click="openNew">New request</Button>
		</template>
		<template #mobile>
			<Button variant="ghost" size="md" icon="lucide-plus" label="New request" @click="openNew" />
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1200px] px-4 py-4 sm:px-5">
		<StickyBar>
			<div class="mb-3 flex flex-wrap items-center gap-2">
				<label class="flex h-9 min-w-[12rem] flex-1 items-center gap-2 rounded-4 border border-outline-gray-2 bg-surface-base px-3">
					<span class="lucide-search size-4 shrink-0 text-ink-gray-5" />
					<input v-model="txt" type="search" class="min-w-0 flex-1 border-0 bg-transparent p-0 text-sm shadow-none focus:ring-0" placeholder="Name, phone or product" aria-label="Find a request" @input="later" />
				</label>
				<div v-if="o && o.branches.length > 1" class="w-44"><Choice v-model="branch" :options="[{ value: '', label: 'Every branch' }, ...o.branches]" label="Branch" @change="load()" /></div>
			</div>
			<div v-if="o" class="mb-3 rx-chips flex flex-wrap gap-1.5">
				<button v-for="s in SHOW" :key="s.k" type="button" :data-empty="!o.counts[s.k]" class="inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs" :class="status === s.k ? 'border-transparent bg-surface-gray-9 text-ink-gray-1' : s.k === 'late' && o.counts.late ? 'border-outline-red-2 text-ink-red-7' : 'border-outline-gray-2 text-ink-gray-7'" @click="status = s.k; load()">
					{{ s.l }}<span class="tabular-nums opacity-70">{{ o.counts[s.k] }}</span>
				</button>
			</div>
		</StickyBar>
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<ListSkeleton v-if="!o && !error" class="mt-2" />
		<template v-else-if="o">
			<EmptyState v-if="!o.rows.length" icon="lucide-clipboard-list">{{ txt ? "Nothing matches." : status === "active" ? "No open requests. Take one when you promise a customer something you don't have yet: you're told when it arrives." : "Nothing here." }}</EmptyState>
			<ul v-else class="relative divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<RxLoader cover :show="loading" compact />
				<!-- wide: a table, each detail in its own column -->
				<li class="hidden items-center gap-3 bg-surface-gray-1 px-4 py-2 text-xs font-medium text-ink-gray-5 @3xl:flex" aria-hidden="true">
					<span class="w-48 shrink-0">Customer</span>
					<span class="w-32 shrink-0">Phone</span>
					<span v-if="o.branches.length > 1" class="w-28 shrink-0">Branch</span>
					<span class="min-w-0 flex-1">Asked for</span>
					<span class="w-28 shrink-0">Needed by</span>
					<span class="w-40 shrink-0" />
				</li>
				<li v-for="r in o.rows" :key="r.name">
					<RouterLink :to="`/requests/${encodeURIComponent(r.name)}`" class="hidden items-center gap-3 px-4 py-2.5 hover:bg-surface-gray-1 @3xl:flex">
						<span class="w-48 shrink-0 truncate text-sm text-ink-gray-9">{{ r.customer_name }}</span>
						<span class="w-32 shrink-0 truncate text-sm text-ink-gray-7">{{ r.phone || "—" }}</span>
						<span v-if="o.branches.length > 1" class="w-28 shrink-0 truncate text-sm text-ink-gray-7">{{ r.branch }}</span>
						<span class="min-w-0 flex-1 truncate text-sm text-ink-gray-7">{{ r.lines.map((l) => `${l.product}${l.qty !== 1 ? ` ×${qty(l.qty)}` : ""}`).join(", ") }}</span>
						<span class="w-28 shrink-0 text-sm text-ink-gray-7">{{ r.needed_by ? date(r.needed_by) : "—" }}</span>
						<span class="flex w-40 shrink-0 flex-wrap justify-end gap-1">
							<Badge :theme="statusTheme(r.status)" :label="r.status === 'Ready' ? 'Ready: arrived' : r.status" />
							<Badge v-if="r.late" theme="red" label="Late" />
						</span>
					</RouterLink>
					<RouterLink :to="`/requests/${encodeURIComponent(r.name)}`" class="block px-4 py-2.5 hover:bg-surface-gray-1 @3xl:hidden">
						<div class="flex flex-wrap items-center gap-2">
							<span class="text-sm text-ink-gray-9">{{ r.customer_name }}</span>
							<Badge :theme="statusTheme(r.status)" :label="r.status === 'Ready' ? 'Ready: arrived' : r.status" />
							<Badge v-if="r.late" theme="red" label="Late" />
							<span class="ms-auto text-xs text-ink-gray-5">{{ r.needed_by ? `by ${date(r.needed_by)}` : date(r.created) }}</span>
						</div>
						<div class="truncate text-xs text-ink-gray-5">{{ [r.phone, o.branches.length > 1 ? r.branch : null, r.lines.map((l) => `${l.product}${l.qty !== 1 ? ` ×${qty(l.qty)}` : ""}`).join(", ")].filter(Boolean).join(" · ") }}</div>
					</RouterLink>
				</li>
			</ul>
			<ListFoot :shown="o.rows.length" :more="o.more" :loading="loading" @more="load(true)" />
		</template>
	</div>
	<Dialog v-model:open="adding" title="New customer request" size="lg">
		<div class="space-y-3">
			<div>
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">A customer we have (optional)</span>
				<LinkInput :model-value="n.customer" class="w-full" :search="findCustomer" label="Customer" placeholder="Find by name or phone" @update:model-value="pickCustomer" />
			</div>
			<div class="grid gap-3 sm:grid-cols-2">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Name <span class="text-ink-red-6">*</span></span>
					<input v-model="n.customer_name" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Phone <span class="text-ink-red-6">*</span></span>
					<input v-model="n.phone" type="tel" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="To tell them when it arrives" />
				</label>
				<DateField v-model="n.needed_by" label="Needed by" />
				<label v-if="o && o.branches.length > 1" class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Collects at</span>
					<Choice v-model="n.branch" :options="o.branches" label="Branch" />
				</label>
			</div>
			<div class="rounded-6 border border-outline-gray-1 p-3">
				<span class="mb-2 block text-xs font-medium text-ink-gray-6">What they asked for <span class="text-ink-red-6">*</span></span>
				<div v-for="(l, i) in n.lines" :key="l._k" class="mb-2 flex items-center gap-2">
					<ProductPicker v-model="n.lines[i]" class="min-w-0 flex-1" :label="`Product ${i + 1}`" />
					<input v-model.number="l.qty" type="number" min="1" step="1" class="h-9 w-20 rounded-4 border border-outline-gray-2 bg-surface-base px-2 text-end text-sm tabular-nums" :aria-label="`How many of product ${i + 1}`" />
					<Button variant="ghost" size="sm" icon="lucide-x" :label="`Remove product ${i + 1}`" :disabled="n.lines.length === 1" @click="n.lines.splice(i, 1)" />
				</div>
				<Button variant="subtle" size="sm" icon-left="lucide-plus" @click="addLine">Another product</Button>
			</div>
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Note</span>
				<input v-model="n.notes" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="Optional" />
			</label>
			<ErrorNote v-if="addError" :text="addError" />
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="adding = false">Cancel</Button>
				<Button variant="solid" icon-left="lucide-check" :loading="busy" :disabled="!n.customer_name.trim() || !n.phone.trim() || !n.lines.some((l) => (l.product || '').trim())" @click="create">Take the request</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import EmptyState from "@/components/EmptyState.vue";
import { statusTheme } from "@/status";
import ListFoot from "@/components/ListFoot.vue";
import StickyBar from "@/components/StickyBar.vue";
import { reactive, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Badge, Button, Dialog, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import DateField from "@/components/DateField.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import LinkInput from "@/components/form/LinkInput.vue";
import PageTop from "@/components/PageTop.vue";
import ProductPicker from "@/components/ProductPicker.vue";
import RxLoader from "@/components/RxLoader.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { api, errorText } from "@/api";
import { date } from "@/format";

const SHOW = [
	{ k: "active", l: "Open" },
	{ k: "late", l: "Late" },
	{ k: "Ready", l: "Arrived" },
	{ k: "Fulfilled", l: "Given" },
	{ k: "Closed", l: "Closed" },
];
const route = useRoute();
const router = useRouter();
const o = ref(null);
const error = ref("");
const loading = ref(false);
const busy = ref(false);
const txt = ref(typeof route.query.txt === "string" ? route.query.txt : ""); // ?txt=: the till's banner (the customer's name)
const branch = ref("");
const status = ref("active");
const adding = ref(false);
const addError = ref("");
const n = reactive({ customer: null, customer_name: "", phone: "", needed_by: null, branch: null, notes: "", lines: [] });
const found = {};
let timer = null;
let k = 0;

const qty = (v) => (Math.round(v * 100) / 100).toLocaleString();

function later() {
	clearTimeout(timer);
	timer = setTimeout(() => load(), 300);
}

async function load(more = false) {
	loading.value = true;
	error.value = "";
	try {
		const r = await api("rx_ui.api.customer_requests.overview", { status: status.value, branch: branch.value || null, txt: txt.value || null, start: more ? o.value.rows.length : 0 });
		o.value = more ? { ...r, rows: [...o.value.rows, ...r.rows] } : r;
	} catch (e) {
		error.value = errorText(e);
	} finally {
		loading.value = false;
	}
}

function addLine() {
	n.lines.push({ product: "", item: null, qty: 1, _k: ++k });
}

function openNew() {
	Object.assign(n, { customer: null, customer_name: "", phone: "", needed_by: null, branch: o.value?.branches.length === 1 ? o.value.branches[0] : null, notes: "", lines: [] });
	addLine();
	addError.value = "";
	adding.value = true;
}

async function findCustomer(t) {
	const r = await api("rx_ui.api.customer_requests.find_customers", { txt: t });
	for (const c of r) found[c.name] = c;
	return r.map((c) => ({ value: c.name, label: c.customer_name, description: c.phone }));
}

function pickCustomer(name) {
	n.customer = name;
	const c = found[name];
	if (c) Object.assign(n, { customer_name: c.customer_name, phone: c.phone || n.phone });
}

async function create() {
	busy.value = true;
	addError.value = "";
	try {
		const r = await api("rx_ui.api.customer_requests.create", { values: { ...n, lines: n.lines.map(({ _k, ...l }) => l) } });
		toast.success(`${r.name} taken`);
		adding.value = false;
		router.push(`/requests/${encodeURIComponent(r.name)}`);
	} catch (e) {
		addError.value = errorText(e);
	} finally {
		busy.value = false;
	}
}

load().then(() => {
	if (route.query.new) {
		openNew();
		router.replace({ query: {} });
	}
});
</script>
