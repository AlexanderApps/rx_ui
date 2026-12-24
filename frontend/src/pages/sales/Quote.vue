<!-- /quotes/<name>: a customer's request, read and matched (Rx Stock's quotation import),
     to review: the customer, then each line, their wording beside our item, the quantity,
     our price and stock, the checks (red ones stop the quote), something to offer instead
     when it's short, and whether it's quoted. Check again works the prices and stock out
     afresh; Make the quotation gives a draft Quotation (lines left off listed as not
     available). While a PDF or photo is being read, the page waits for it. -->
<template>
	<PageTop :title="d ? d.customer_name || d.party_text || d.name : 'Request'" :subtitle="subtitle" :crumbs="[{ label: 'Quote from a request', to: '/quotes' }]">
		<template v-if="d" #actions>
			<a v-if="d.file" :href="d.file" target="_blank" rel="noopener"><Button variant="subtle" size="sm" icon-left="lucide-paperclip">Their request</Button></a>
			<a :href="d.desk_url" title="Price list, warehouse, teaching the columns"><Button variant="ghost" size="sm" icon="lucide-external-link" label="Open in the desk" /></a>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<DetailSkeleton v-if="!d && !error" :heading="false" :fields="2" :lines="5" />

		<section v-else-if="d && (d.status === 'Reading' || d.status === 'Draft')" class="mx-auto max-w-md pt-8 text-center">
			<RxLoader v-if="d.status === 'Reading'" compact />
			<h2 class="mt-3 text-base font-medium text-ink-gray-9">{{ d.status === "Reading" ? "Reading the request…" : "Not read yet" }}</h2>
			<p class="mt-1 text-sm text-ink-gray-6">{{ d.status === "Reading" ? "A PDF or photo takes a minute. You can leave: it carries on." : d.warnings.join(" ") || "Open it in the desk to read it again." }}</p>
		</section>

		<template v-else-if="d">
			<!-- approved: the quotation -->
			<section v-if="d.status === 'Approved'" class="mb-4 flex flex-wrap items-center gap-3 rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3">
				<span class="lucide-circle-check size-5 text-ink-green-7" />
				<div class="min-w-0 flex-1 text-sm text-ink-gray-8">Draft quotation <span class="font-medium">{{ d.quotation }}</span>: check it and confirm it{{ canQuote ? "" : " in the desk" }}.</div>
				<a :href="d.quotation_pdf"><Button variant="subtle" size="sm" icon-left="lucide-file-down">PDF</Button></a>
				<RouterLink v-if="canQuote" :to="`/f/quotation/${encodeURIComponent(d.quotation)}`"><Button variant="solid" size="sm" icon-left="lucide-file-text">Open the quotation</Button></RouterLink>
				<a v-else :href="d.quotation_url"><Button variant="solid" size="sm" icon-left="lucide-external-link">Open the quotation</Button></a>
			</section>
			<section v-else-if="d.status === 'Rejected'" class="mb-4 rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3 text-sm text-ink-gray-6">Rejected: not quoted.</section>

			<!-- the customer -->
			<section class="mb-4 grid gap-3 @2xl:grid-cols-2">
				<div v-if="d.editable">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Customer <span class="text-ink-red-6">*</span></span>
					<LinkInput v-model="customer" :display="d.customer_name" :search="findCustomer" label="Customer" placeholder="Choose the customer" />
					<div v-if="!customer && d.party_text" class="mt-1.5 text-xs text-ink-gray-6">
						Read as “{{ d.party_text }}”.
						<button v-if="d.can_create_customer" type="button" class="font-medium text-ink-gray-8 underline underline-offset-2" :disabled="!!busy" @click="newCustomer">Add them as a customer</button>
					</div>
				</div>
				<div class="text-sm text-ink-gray-6 @2xl:pt-6">
					<div v-if="d.reference_no">Their reference {{ d.reference_no }}{{ d.reference_date ? ` of ${date(d.reference_date)}` : "" }}</div>
					<div>Prices from {{ d.price_list || "—" }} · stock at {{ d.warehouse || "your warehouse" }}</div>
				</div>
			</section>
			<div v-if="d.warnings.length" class="mb-4 space-y-1 rounded-6 bg-surface-amber-1 px-4 py-2.5 text-sm text-ink-amber-8">
				<div v-for="w in d.warnings" :key="w" class="flex gap-2"><span class="lucide-triangle-alert mt-0.5 size-4 shrink-0" />{{ w }}</div>
			</div>

			<!-- the lines -->
			<ul class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<li v-for="l in lines" :key="l.idx" class="px-4 py-3" :class="l.include ? '' : 'bg-surface-gray-1'">
					<div class="flex items-start gap-3">
						<Checkbox v-if="d.editable" v-model="l.include" size="md" :aria-label="`Quote line ${l.idx}`" class="mt-0.5" />
						<div class="min-w-0 flex-1">
							<div class="text-xs text-ink-gray-5">{{ l.idx }}. They asked for <span class="text-ink-gray-8">“{{ l.description }}”</span>{{ l.customer_code ? ` (their code ${l.customer_code})` : "" }}{{ l.target_rate ? ` · their price ${money(l.target_rate, d.currency)}` : "" }}</div>
							<div v-if="d.editable && l.include" class="mt-2 grid grid-cols-[minmax(0,1fr)_5rem] gap-2 @2xl:grid-cols-[minmax(0,1fr)_6rem]">
								<LinkInput v-model="l.item_code" :display="l.item_name" :search="findItem" :label="`Item for line ${l.idx}`" placeholder="Choose our item" />
								<input v-model.number="l.qty" type="number" inputmode="decimal" min="0" step="1" class="h-9 rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-right text-sm tabular-nums" :aria-label="`Quantity, line ${l.idx}`" />
							</div>
							<div v-else class="mt-1 text-sm" :class="l.include ? 'text-ink-gray-9' : 'text-ink-gray-5 line-through'">{{ l.item_name || "No item" }} × {{ qty(l.qty) }}</div>
							<div v-if="l.include" class="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs">
								<span v-if="l.rate" class="tabular-nums text-ink-gray-7">{{ money(l.rate, d.currency) }} each · {{ money(l.rate * l.qty, d.currency) }}</span>
								<span v-if="l.available !== null && l.item_code" class="tabular-nums" :class="l.available >= l.qty ? 'text-ink-gray-6' : 'text-ink-red-7'">{{ qty(l.available) }} in stock</span>
								<Badge v-for="c in l.checks" :key="c.text" size="sm" :theme="c.blocking ? 'red' : 'amber'" :label="c.text" />
							</div>
							<div v-if="l.include && (l.alternatives.length || l.alternative)" class="mt-2 max-w-md">
								<Choice
									v-if="d.editable"
									v-model="l.alternative"
									:options="[{ value: '', label: 'Nothing instead' }, ...altOptions(l)]"
									:label="`Offer instead, line ${l.idx}`"
									placeholder="Offer something instead"
								/>
								<div v-else-if="l.alternative" class="text-xs text-ink-gray-6">Offered instead: {{ l.alternative_name || l.alternative }}</div>
							</div>
						</div>
					</div>
				</li>
			</ul>

			<div v-if="d.editable" class="sticky bottom-0 mt-4 flex flex-wrap items-center gap-2 border-t border-outline-gray-1 bg-surface-base px-1 py-3">
				<div class="me-auto text-sm text-ink-gray-7">{{ quoted }} of {{ lines.length }} quoted<span v-if="d.total"> · about <span class="font-medium tabular-nums">{{ money(d.total, d.currency) }}</span></span><span v-if="dirty" class="text-ink-gray-5"> (before checking again)</span></div>
				<Button variant="ghost" size="md" :loading="busy === 'reject'" @click="reject">Reject</Button>
				<Button variant="subtle" size="md" icon-left="lucide-refresh-cw" :loading="busy === 'save'" :disabled="!!busy" @click="save">Check again</Button>
				<Button variant="solid" size="md" icon-left="lucide-file-check" :loading="busy === 'approve'" :disabled="!!busy || !customer || !quoted" @click="approve">Make the quotation</Button>
			</div>
		</template>
	</div>
</template>

<script setup>
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { Badge, Button, Checkbox, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import LinkInput from "@/components/form/LinkInput.vue";
import PageTop from "@/components/PageTop.vue";
import RxLoader from "@/components/RxLoader.vue";
import DetailSkeleton from "@/components/skeletons/DetailSkeleton.vue";
import { api, errorText } from "@/api";
import { bootNow } from "@/boot";
import { date, money, qty } from "@/format";
// the quotation opens in its own form (rx_ui.forms.quotation) for those who have it
const canQuote = (bootNow()?.actions || []).some((a) => a.key === "f/quotation");
import { confirmAction, useLeaveGuard } from "@/leave";

const props = defineProps({ name: String });
const d = ref(null);
const lines = ref([]);
const customer = ref(null);
const error = ref("");
const busy = ref("");
const saved = ref("");
let timer = null;

const subtitle = computed(() => (d.value ? `${d.value.name} · ${d.value.status === "Needs Review" ? "to review" : d.value.status.toLowerCase()}` : ""));
const quoted = computed(() => lines.value.filter((l) => l.include).length);
const picks = () => JSON.stringify([customer.value, lines.value.map((l) => [l.idx, l.item_code, l.qty, l.alternative, l.include])]);
const dirty = computed(() => !!d.value?.editable && picks() !== saved.value);

const altOptions = (l) => l.alternatives.map((a) => ({ value: a.value, label: a.item_name, description: `${qty(a.qty)} in stock${a.label ? ` · ${a.label}` : ""}` }));

async function findCustomer(txt) {
	const r = await api("rx_ui.api.customers.search", { txt });
	return r.map((c) => ({ value: c.name, label: c.customer_name, description: c.mobile_no || c.customer_group }));
}
const findItem = (txt) => api("rx_ui.api.quotes.items", { txt });

function load(v) {
	d.value = v;
	lines.value = v.lines.map((l) => ({ ...l, include: !!l.include, alternative: l.alternative || "" }));
	customer.value = v.quotation_to === "Customer" ? v.party : null;
	saved.value = picks();
	clearTimeout(timer);
	if (v.status === "Reading") timer = setTimeout(refresh, 3000);
}

const payload = () => ({
	name: d.value.name,
	customer: customer.value || "",
	modified: d.value.modified,
	lines: lines.value.map((l) => ({ idx: l.idx, item_code: l.item_code, qty: l.qty, alternative: l.alternative, include: l.include ? 1 : 0 })),
});

async function run(kind, method, args, ok) {
	busy.value = kind;
	error.value = "";
	try {
		load(await api(method, args));
		if (ok) toast.success(ok);
	} catch (e) {
		error.value = errorText(e);
		window.scrollTo({ top: 0 });
	} finally {
		busy.value = "";
	}
}

const save = () => run("save", "rx_ui.api.quotes.save", payload(), "Checked again");
const approve = () => run("approve", "rx_ui.api.quotes.approve", payload(), "Quotation made");
async function reject() {
	if (await confirmAction("Reject this request?", "It won't be quoted. It stays in the list.", "Reject")) run("reject", "rx_ui.api.quotes.reject", { name: d.value.name }, "Rejected");
}
const newCustomer = () => run("customer", "rx_ui.api.quotes.create_customer", { name: d.value.name, customer_name: d.value.party_text }, "Customer added");

async function refresh() {
	try {
		load(await api("rx_ui.api.quotes.get", { name: props.name }));
	} catch (e) {
		error.value = errorText(e);
	}
}

useLeaveGuard(() => dirty.value && !busy.value);
onBeforeUnmount(() => clearTimeout(timer));
watch(() => props.name, refresh, { immediate: true });
</script>
