<!-- /quotes: quote a customer's request (Rx Stock's quotation import). Upload their LPO,
     tender list or a photo of a written list, with the customer if known; it's read and
     matched to items, then reviewed on /quotes/<name>. Requests waiting first, then the
     latest approved or rejected. -->
<template>
	<PageTop title="Quote from a request" subtitle="A customer's LPO, tender or list, into a quotation" back="/">
		<template v-if="canQuote" #actions>
			<RouterLink to="/f/quotation"><Button variant="subtle" size="sm" icon-left="lucide-file-text">Quotations</Button></RouterLink>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />

		<section class="mb-5 rounded-6 border border-outline-gray-1 bg-surface-base p-4">
			<h3 class="mb-3 text-sm font-medium text-ink-gray-9">New request</h3>
			<div class="grid gap-3 @2xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto] @2xl:items-end">
				<div>
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Customer</span>
					<LinkInput v-model="customer" class="w-full" :search="findCustomer" label="Customer" placeholder="If you know it (else read from the file)" />
				</div>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">The request <span class="text-ink-red-6">*</span></span>
					<span class="flex h-9 cursor-pointer items-center gap-2 rounded-4 border border-dashed border-outline-gray-3 bg-surface-base px-2.5 text-sm hover:border-outline-gray-4">
						<span class="lucide-paperclip size-4 shrink-0 text-ink-gray-5" />
						<span class="min-w-0 flex-1 truncate" :class="file ? 'text-ink-gray-9' : 'text-ink-gray-4'">{{ file ? file.name : "PDF, photo, Excel or CSV" }}</span>
						<input type="file" class="sr-only" accept=".pdf,.png,.jpg,.jpeg,.webp,.xlsx,.xls,.csv" @change="(e) => (file = e.target.files[0] || null)" />
					</span>
				</label>
				<Button variant="solid" size="md" icon-left="lucide-scan-text" :loading="busy" :disabled="!file" @click="go">{{ busy ? stage : "Read it" }}</Button>
			</div>
			<p class="mt-2 text-xs text-ink-gray-5">A spreadsheet is read at once; a PDF or photo takes a minute (it carries on if you leave).</p>
		</section>

		<ListSkeleton v-if="!data && !error" class="mt-2" end="none" />
		<template v-else-if="data">
			<h3 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Waiting</h3>
			<div v-if="!data.waiting.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-6 text-center text-sm text-ink-gray-6">No request waiting to be quoted.</div>
			<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<li v-for="r in data.waiting" :key="r.name"><Row :r="r" /></li>
			</ul>
			<template v-if="data.done.length">
				<h3 class="mb-2 mt-6 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Lately</h3>
				<ul class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
					<li v-for="r in data.done" :key="r.name"><Row :r="r" /></li>
				</ul>
			</template>
			<a :href="data.desk_list_url" class="mt-4 inline-flex items-center gap-1.5 text-sm text-ink-gray-6 hover:text-ink-gray-9"><span class="lucide-external-link size-4" />All requests in the desk</a>
		</template>
	</div>
</template>

<script setup>
import { h, ref } from "vue";
import { RouterLink, useRouter } from "vue-router";
import { Badge, Button } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import LinkInput from "@/components/form/LinkInput.vue";
import PageTop from "@/components/PageTop.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { api, errorText } from "@/api";
import { date } from "@/format";
import { bootNow } from "@/boot";

// the quotations themselves (rx_ui.forms.quotation), typed in or made here
const canQuote = (bootNow()?.actions || []).some((a) => a.key === "f/quotation");
import { uploadFile } from "@/upload";

const router = useRouter();
const data = ref(null);
const error = ref("");
const customer = ref(null);
const file = ref(null);
const busy = ref(false);
const stage = ref("");
const TONE = { Draft: "gray", Reading: "blue", "Needs Review": "amber", Approved: "green", Rejected: "gray" };

async function findCustomer(txt) {
	const r = await api("rx_ui.api.customers.search", { txt });
	return r.map((c) => ({ value: c.name, label: c.customer_name, description: c.mobile_no || c.customer_group }));
}

async function go() {
	busy.value = true;
	error.value = "";
	try {
		stage.value = "Uploading…";
		const url = await uploadFile(file.value);
		stage.value = "Reading…";
		const v = await api("rx_ui.api.quotes.start", { file_url: url, customer: customer.value });
		router.push(`/quotes/${encodeURIComponent(v.name)}`);
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}

const Row = (p) => {
	const r = p.r;
	return h(RouterLink, { to: `/quotes/${encodeURIComponent(r.name)}`, class: "flex items-center gap-3 px-4 py-2.5 hover:bg-surface-gray-1" }, () => [
		h("div", { class: "min-w-0 flex-1" }, [
			h("div", { class: "truncate text-sm font-medium text-ink-gray-9" }, r.who),
			h("div", { class: "truncate text-xs text-ink-gray-5" }, [r.reference_no ? `Ref ${r.reference_no}` : null, `${r.lines} ${r.lines === 1 ? "line" : "lines"}`, date(r.creation.slice(0, 10)), r.quotation].filter(Boolean).join(" · ")),
		]),
		h(Badge, { theme: TONE[r.status] || "gray", label: r.status === "Needs Review" ? "To review" : r.status }),
		h("span", { class: "lucide-chevron-right size-4 shrink-0 text-ink-gray-4" }),
	]);
};
Row.props = ["r"];

(async () => {
	try {
		data.value = await api("rx_ui.api.quotes.listing");
	} catch (e) {
		error.value = errorText(e);
	}
})();
</script>
