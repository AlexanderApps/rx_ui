<!-- /item-names: the wording suppliers use on their invoices, and customers on their requests,
     for our items (rx_stock's Rx Supplier Item Alias, through rx_ui.api.item_names). Search, by
     supplier or customer; point one at another item, remove one, add one before the first
     invoice. Rx_stock learns them as people confirm imported lines. -->
<template>
	<PageTop title="Item names" subtitle="How suppliers and customers name our items" back="/">
		<template #actions>
			<Button variant="solid" size="sm" icon-left="lucide-plus" @click="openAdd">Add a name</Button>
		</template>
		<template #mobile>
			<Button variant="ghost" size="md" icon="lucide-plus" label="Add a name" @click="openAdd" />
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<StickyBar class="mb-4">
			<Tabs :model-value="kind" @update:model-value="go">
				<TabList class="overflow-x-auto [scrollbar-width:none]">
					<TabTrigger value="supplier" label="Suppliers" icon-left="lucide-truck">
						<template #suffix><span v-if="o" class="ms-1 text-xs tabular-nums text-ink-gray-5">{{ o.counts.supplier }}</span></template>
					</TabTrigger>
					<TabTrigger value="customer" label="Customers" icon-left="lucide-file-text">
						<template #suffix><span v-if="o" class="ms-1 text-xs tabular-nums text-ink-gray-5">{{ o.counts.customer }}</span></template>
					</TabTrigger>
				</TabList>
			</Tabs>
		</StickyBar>
		<StickyBar>
			<div class="mb-3 flex flex-wrap items-center gap-2">
				<label class="flex h-9 min-w-[12rem] flex-1 items-center gap-2 rounded-4 border border-outline-gray-2 bg-surface-base px-3">
					<span class="lucide-search size-4 shrink-0 text-ink-gray-5" />
					<input v-model="txt" type="search" class="min-w-0 flex-1 border-0 bg-transparent p-0 text-sm shadow-none focus:ring-0" placeholder="Their words or our item code" aria-label="Find a name" @input="later" />
				</label>
				<div v-if="o?.parties.length" class="w-56"><Choice v-model="party" :options="[{ value: '', label: kind === 'supplier' ? 'Every supplier' : 'Every customer' }, ...o.parties]" :label="kind === 'supplier' ? 'Supplier' : 'Customer'" :searchable="true" @change="load()" /></div>
			</div>
		</StickyBar>
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<ListSkeleton v-if="!o && !error" class="mt-2" end="none" />
		<template v-else-if="o">
			<div v-if="!o.rows.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">
				{{ txt || party ? "Nothing matches." : kind === "supplier" ? "No supplier wording saved yet. It's learnt as lines of imported invoices are confirmed, or add one." : "No customer wording saved yet. It's learnt as lines of imported requests are confirmed." }}
			</div>
			<ul v-else class="relative divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<RxLoader cover :show="loading" compact />
				<li v-for="r in o.rows" :key="r.name" class="flex items-center gap-3 px-4 py-2.5">
					<div class="min-w-0 flex-1">
						<div class="truncate font-mono text-sm text-ink-gray-9">"{{ r.text }}"</div>
						<div class="flex flex-wrap items-center gap-x-1.5 text-xs text-ink-gray-5">
							<span class="lucide-arrow-right size-3" />
							<RouterLink :to="{ path: '/lookup', query: { item: r.item_code } }" class="text-ink-gray-8 hover:underline">{{ r.item_name }}</RouterLink>
							<span>· {{ r.party_name }} · {{ r.times ? `confirmed ${r.times}×` : "added by hand" }} · {{ date(r.modified) }}</span>
						</div>
					</div>
					<Button variant="ghost" size="sm" icon="lucide-pencil" :label="`Change the item for ${r.text}`" @click="openChange(r)" />
					<Button v-if="o.can_remove" variant="ghost" size="sm" icon="lucide-trash-2" :label="`Remove ${r.text}`" @click="remove(r)" />
				</li>
			</ul>
			<ListFoot :shown="o.rows.length" :more="o.more" :loading="loading" @more="load(true)" />
		</template>
	</div>
	<Dialog v-model:open="dlg" :title="row ? 'Which item is it?' : 'Add a name'" size="md">
		<div class="space-y-3">
			<template v-if="!row">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">{{ kind === "supplier" ? "Supplier" : "Customer" }} <span class="text-ink-red-6">*</span></span>
					<LinkInput v-model="v.party" class="w-full" :search="(t) => api('rx_ui.api.item_names.search', { kind, txt: t })" :label="kind" :placeholder="kind === 'supplier' ? 'Find the supplier' : 'Find the customer'" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Their words <span class="text-ink-red-6">*</span></span>
					<input v-model="v.text" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="As on their invoice, e.g. PARACETAMOL 500MG TABS 1X100" />
				</label>
			</template>
			<p v-else class="font-mono text-sm text-ink-gray-8">"{{ row.text }}" <span class="font-sans text-xs text-ink-gray-5">from {{ row.party_name }}</span></p>
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Our item <span class="text-ink-red-6">*</span></span>
				<LinkInput v-model="v.item_code" class="w-full" :display="v.item_label" :search="(t) => api('rx_ui.api.item_names.search', { kind: 'item', txt: t })" label="Item" placeholder="Find our item" />
			</label>
			<ErrorNote v-if="dError" :text="dError" />
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="dlg = false">Cancel</Button>
				<Button variant="solid" icon-left="lucide-check" :loading="busy" :disabled="!v.item_code || (!row && (!v.party || !(v.text || '').trim()))" @click="save">Save</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import ListFoot from "@/components/ListFoot.vue";
import StickyBar from "@/components/StickyBar.vue";
import { reactive, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Button, Dialog, TabList, Tabs, TabTrigger, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import LinkInput from "@/components/form/LinkInput.vue";
import PageTop from "@/components/PageTop.vue";
import RxLoader from "@/components/RxLoader.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { api, errorText } from "@/api";
import { date } from "@/format";
import { confirmAction } from "@/leave";

const route = useRoute();
const router = useRouter();
const kind = ref(route.query.tab === "customer" ? "customer" : "supplier");
const o = ref(null);
const error = ref("");
const loading = ref(false);
const busy = ref(false);
const txt = ref("");
const party = ref("");
const dlg = ref(false);
const row = ref(null);
const v = reactive({});
const dError = ref("");
let timer = null;

function go(k) {
	kind.value = k;
	party.value = "";
	router.replace({ query: k === "supplier" ? {} : { tab: k } });
	load();
}
function later() {
	clearTimeout(timer);
	timer = setTimeout(() => load(), 300);
}

async function load(more = false) {
	loading.value = true;
	error.value = "";
	try {
		const r = await api("rx_ui.api.item_names.overview", { kind: kind.value, party: party.value || null, txt: txt.value || null, start: more ? o.value.rows.length : 0 });
		o.value = more ? { ...r, rows: [...o.value.rows, ...r.rows] } : r;
	} catch (e) {
		error.value = errorText(e);
	} finally {
		loading.value = false;
	}
}

function openAdd() {
	row.value = null;
	dError.value = "";
	Object.assign(v, { party: party.value || null, text: "", item_code: null, item_label: "" });
	dlg.value = true;
}
function openChange(r) {
	row.value = r;
	dError.value = "";
	Object.assign(v, { item_code: r.item_code, item_label: r.item_name });
	dlg.value = true;
}

async function save() {
	busy.value = true;
	dError.value = "";
	try {
		if (row.value) await api("rx_ui.api.item_names.save", { name: row.value.name, values: { item_code: v.item_code } });
		else await api("rx_ui.api.item_names.save", { values: { kind: kind.value, party: v.party, text: v.text, item_code: v.item_code } });
		toast.success("Saved: the next import matches it");
		dlg.value = false;
		load();
	} catch (e) {
		dError.value = errorText(e);
	} finally {
		busy.value = false;
	}
}

async function remove(r) {
	if (!(await confirmAction(`Remove "${r.text}"?`, "The next invoice with these words asks which item it is again.", "Remove"))) return;
	try {
		await api("rx_ui.api.item_names.remove", { name: r.name });
		toast.success("Removed");
		load();
	} catch (e) {
		error.value = errorText(e);
	}
}

load();
</script>
