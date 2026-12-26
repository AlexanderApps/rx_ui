<!-- /invoice-imports: a supplier's invoice (Rx Stock's invoice import). Upload their PDF,
     photo or spreadsheet, with the supplier if known; it's read and matched to items, then
     reviewed on /invoice-imports/<name>, approved into the order and a draft delivery that
     Receive purchase checks and receives. /invoice-imports/new?order=…: from a purchase order
     (its supplier, that order offered first). Imports waiting first, then the latest done. -->
<template>
	<PageTop :desk="data?.desk_list_url || ''" title="Import supplier invoice" subtitle="Their PDF, photo or spreadsheet, into the order and the delivery" back="/">
		<template v-if="canReceive" #actions>
			<RouterLink to="/receive"><Button variant="subtle" size="sm" icon-left="lucide-truck">Receive purchase</Button></RouterLink>
		</template>
		<template v-if="canReceive" #mobile>
			<RouterLink to="/receive"><Button variant="ghost" size="md" icon="lucide-truck" label="Receive purchase" /></RouterLink>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />

		<section class="mb-5 rounded-6 border bg-surface-base p-4" :class="starting ? 'border-outline-gray-3' : 'border-outline-gray-1'">
			<h3 class="mb-3 text-sm font-medium text-ink-gray-9">New invoice<span v-if="order" class="font-normal text-ink-gray-6"> for order {{ order }}</span></h3>
			<div class="grid gap-3 @2xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto] @2xl:items-end">
				<div v-if="!order">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Supplier</span>
					<LinkInput v-model="supplier" class="w-full" :search="findSupplier" label="Supplier" placeholder="If you know it (else read from the file)" />
				</div>
				<label class="block" :class="order ? '@2xl:col-span-2' : ''">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Their invoice <span class="text-ink-red-6">*</span></span>
					<span class="flex h-9 cursor-pointer items-center gap-2 rounded-4 border border-dashed border-outline-gray-3 bg-surface-base px-2.5 text-sm hover:border-outline-gray-4">
						<span class="lucide-paperclip size-4 shrink-0 text-ink-gray-5" />
						<span class="min-w-0 flex-1 truncate" :class="file ? 'text-ink-gray-9' : 'text-ink-gray-4'">{{ file ? file.name : "PDF, photo, Excel or CSV" }}</span>
						<input type="file" class="sr-only" accept=".pdf,.png,.jpg,.jpeg,.webp,.tif,.tiff,.xlsx,.xls,.csv,.tsv" @change="(e) => (file = e.target.files[0] || null)" />
					</span>
				</label>
				<Button variant="solid" size="md" icon-left="lucide-scan-text" :loading="busy" :disabled="!file" @click="go">{{ busy ? stage : "Read it" }}</Button>
			</div>
			<p class="mt-2 text-xs text-ink-gray-5">A spreadsheet is read at once; a PDF or photo takes a minute (it carries on if you leave).</p>
		</section>

		<ListSkeleton v-if="!data && !error" class="mt-2" end="none" />
		<template v-else-if="data">
			<h3 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Waiting</h3>
			<div v-if="!data.waiting.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-6 text-center text-sm text-ink-gray-6">No invoice waiting.</div>
			<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<li v-for="r in data.waiting" :key="r.name"><Row :r="r" :currency="data.currency" /></li>
			</ul>
			<template v-if="data.done.length">
				<h3 class="mb-2 mt-6 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Lately</h3>
				<ul class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
					<li v-for="r in data.done" :key="r.name"><Row :r="r" :currency="data.currency" /></li>
				</ul>
			</template>
		</template>
	</div>
</template>

<script setup>
import { computed, h, ref } from "vue";
import { RouterLink, useRoute, useRouter } from "vue-router";
import { Badge, Button } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import LinkInput from "@/components/form/LinkInput.vue";
import PageTop from "@/components/PageTop.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { api, errorText } from "@/api";
import { bootNow } from "@/boot";
import { date, money } from "@/format";
import { uploadFile } from "@/upload";

const M = "rx_ui.api.invoice_imports.";
const route = useRoute();
const router = useRouter();
const canReceive = (bootNow()?.actions || []).some((a) => a.key === "receive");
const starting = computed(() => route.path.endsWith("/new"));
const order = computed(() => (route.query.order ? String(route.query.order) : null));
const data = ref(null);
const error = ref("");
const supplier = ref(null);
const file = ref(null);
const busy = ref(false);
const stage = ref("");
const TONE = { Draft: "gray", Reading: "blue", "Needs Review": "amber", "Waiting for Order Approval": "amber", Approved: "green", Rejected: "gray" };
const LABEL = { "Needs Review": "To review", "Waiting for Order Approval": "Order to approve" };

const findSupplier = (txt) => api(M + "suppliers", { txt });

async function go() {
	busy.value = true;
	error.value = "";
	try {
		stage.value = "Uploading…";
		const url = await uploadFile(file.value);
		stage.value = "Reading…";
		const v = await api(M + "start", { file_url: url, supplier: supplier.value, purchase_order: order.value });
		router.push(`/invoice-imports/${encodeURIComponent(v.name)}`);
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}

const Row = (p) => {
	const r = p.r;
	const made = r.purchase_invoice || r.purchase_receipt || r.purchase_order;
	return h(RouterLink, { to: `/invoice-imports/${encodeURIComponent(r.name)}`, class: "flex items-center gap-3 px-4 py-2.5 hover:bg-surface-gray-1" }, () => [
		h("div", { class: "min-w-0 flex-1" }, [
			h("div", { class: "truncate text-sm font-medium text-ink-gray-9" }, r.who),
			h(
				"div",
				{ class: "truncate text-xs text-ink-gray-5" },
				[r.invoice_no ? `Invoice ${r.invoice_no}` : null, `${r.lines} ${r.lines === 1 ? "line" : "lines"}`, r.total ? money(r.total, p.currency) : null, date((r.invoice_date || r.creation).slice(0, 10)), made].filter(Boolean).join(" · "),
			),
		]),
		h(Badge, { theme: TONE[r.status] || "gray", label: LABEL[r.status] || r.status }),
		h("span", { class: "lucide-chevron-right size-4 shrink-0 text-ink-gray-4" }),
	]);
};
Row.props = ["r", "currency"];

(async () => {
	try {
		data.value = await api(M + "listing");
	} catch (e) {
		error.value = errorText(e);
	}
})();
</script>
