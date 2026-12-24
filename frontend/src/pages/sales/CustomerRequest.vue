<!-- /requests/<name>: one customer request (rx_ui.api.customer_requests.request): who, phone
     (call, WhatsApp), branch, needed by, its products and how far each is; give (a hand-over
     without a sale: a sale to the customer gives lines by itself), something else instead
     (what the branch has now), not available; managers close it with a reason, or reopen. -->
<template>
	<PageTop :desk="`/app/rx-customer-request/${encodeURIComponent(name)}`" :title="d ? d.customer_name : name" :subtitle="d ? `${name} · ${d.status}` : name" back="/requests" :crumbs="[{ label: 'Customer requests', to: '/requests' }]" />
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<DetailSkeleton v-if="!d && !error" :heading="false" :fields="4" :lines="2" />
		<div v-else-if="d" class="grid items-start gap-5 @3xl:grid-cols-[minmax(0,1fr)_18rem]">
			<section class="overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<div class="flex items-center justify-between gap-2 border-b border-outline-gray-1 px-4 py-3">
					<h3 class="text-sm font-medium text-ink-gray-8">What they asked for</h3>
					<div class="flex flex-wrap gap-1">
						<Button v-if="canAsk && open && waiting" variant="ghost" size="sm" icon-left="lucide-radar" @click="msOpen = true">Ask other pharmacies</Button>
						<Button v-if="open && hasPending" variant="ghost" size="sm" icon-left="lucide-replace" :loading="busy === 'alts'" @click="loadAlts">Something else?</Button>
					</div>
				</div>
				<ul class="divide-y divide-outline-gray-1">
					<li v-for="l in d.lines" :key="l.row" class="px-4 py-3">
						<div class="flex flex-wrap items-center gap-2">
							<RouterLink v-if="l.item" :to="{ path: '/lookup', query: { item: l.item } }" class="text-sm text-ink-gray-9 hover:underline">{{ l.item_name || l.product }}</RouterLink>
							<span v-else class="text-sm text-ink-gray-9">{{ l.product }}</span>
							<Badge :theme="LTHEME[l.status] || 'gray'" :label="LLABEL[l.status] || l.status" />
							<span class="ms-auto text-sm tabular-nums text-ink-gray-7">{{ qty(l.given) }} of {{ qty(l.qty) }} given</span>
						</div>
						<p v-if="l.instead" class="mt-0.5 text-xs text-ink-gray-5">Took {{ l.instead_name || l.instead }} instead</p>
						<p v-else-if="!l.item" class="mt-0.5 text-xs text-ink-gray-5">Not one of our items yet</p>
						<div v-if="open && ['Pending', 'Arrived', 'Partly'].includes(l.status)" class="mt-2 flex flex-wrap items-center gap-2">
							<input v-model.number="give[l.row]" type="number" min="0" :max="l.qty" step="1" class="h-8 w-20 rounded-4 border border-outline-gray-2 bg-surface-base px-2 text-end text-sm tabular-nums" :aria-label="`Given in total of ${l.product}`" />
							<Button variant="subtle" size="sm" icon-left="lucide-hand-helping" :loading="busy === 'give' + l.row" :disabled="!(give[l.row] > l.given)" @click="act('give', l.row, { qty: give[l.row] })">Given</Button>
							<Button variant="ghost" size="sm" :loading="busy === 'unavailable' + l.row" @click="act('unavailable', l.row)">Not available</Button>
							<div v-if="alts[l.row]?.length" class="flex items-center gap-2">
								<div class="w-56"><Choice v-model="pickAlt[l.row]" :options="alts[l.row]" label="Instead" placeholder="Something else instead" /></div>
								<Button variant="subtle" size="sm" :disabled="!pickAlt[l.row]" :loading="busy === 'instead' + l.row" @click="act('instead', l.row, { item: pickAlt[l.row] })">Took it</Button>
							</div>
							<span v-else-if="alts[l.row]" class="text-xs text-ink-gray-5">Nothing similar in stock.</span>
						</div>
						<Button v-else-if="open && l.status === 'Unavailable'" variant="ghost" size="sm" class="mt-1" @click="act('available', l.row)">It's available after all</Button>
					</li>
				</ul>
				<p class="border-t border-outline-gray-1 px-4 py-2.5 text-xs text-ink-gray-5">A sale to {{ d.customer ? "this customer" : "a customer with this phone" }} gives the lines by itself. Stock arriving at the branch marks lines arrived and tells the branch.</p>
			</section>
			<aside class="space-y-3">
				<section class="space-y-2 rounded-6 border border-outline-gray-1 bg-surface-base p-4 text-sm">
					<div class="flex items-center gap-2"><Badge :theme="THEME[d.status] || 'gray'" :label="d.status" /><Badge v-if="d.late" theme="red" label="Late" /></div>
					<dl class="grid grid-cols-[6rem_minmax(0,1fr)] gap-x-2 gap-y-1">
						<dt class="text-ink-gray-5">Phone</dt><dd class="text-ink-gray-8">{{ d.phone || "—" }}</dd>
						<template v-if="d.customer"><dt class="text-ink-gray-5">Customer</dt><dd><RouterLink :to="`/customers/${encodeURIComponent(d.customer)}`" class="text-ink-gray-8 hover:underline">{{ d.customer }}</RouterLink></dd></template>
						<dt class="text-ink-gray-5">Branch</dt><dd class="text-ink-gray-8">{{ d.branch || "—" }}</dd>
						<dt class="text-ink-gray-5">Needed by</dt><dd :class="d.late ? 'text-ink-red-7' : 'text-ink-gray-8'">{{ d.needed_by ? date(d.needed_by) : "—" }}</dd>
						<dt class="text-ink-gray-5">Taken</dt><dd class="text-ink-gray-8">{{ dateTime(d.created) }}</dd>
						<template v-if="d.ready_on"><dt class="text-ink-gray-5">Arrived</dt><dd class="text-ink-gray-8">{{ dateTime(d.ready_on) }}</dd></template>
						<template v-if="d.address"><dt class="text-ink-gray-5">Address</dt><dd class="text-ink-gray-8">{{ d.address }}</dd></template>
						<template v-if="d.closed_reason"><dt class="text-ink-gray-5">Closed</dt><dd class="text-ink-gray-8">{{ d.closed_reason }}</dd></template>
					</dl>
					<p v-if="d.notes" class="rounded-4 bg-surface-gray-1 px-2.5 py-1.5 text-xs text-ink-gray-7">{{ d.notes }}</p>
					<div v-if="d.phone && !d.anonymised" class="flex gap-2 pt-1">
						<a :href="`tel:${d.phone}`" class="flex-1"><Button variant="subtle" size="sm" icon-left="lucide-phone" class="w-full">Call</Button></a>
						<a v-if="d.wa" :href="d.wa" target="_blank" rel="noopener" class="flex-1"><Button variant="subtle" size="sm" icon-left="lucide-message-circle" class="w-full">WhatsApp</Button></a>
					</div>
				</section>
				<section v-if="d.can_close" class="space-y-2 rounded-6 border border-outline-gray-1 bg-surface-base p-4">
					<template v-if="d.status === 'Closed'">
						<Button variant="subtle" size="sm" icon-left="lucide-rotate-ccw" class="w-full" :loading="busy === 'reopen'" @click="act('reopen')">Reopen</Button>
					</template>
					<template v-else>
						<span class="block text-xs font-medium text-ink-gray-6">Close it</span>
						<Choice v-model="reason" :options="d.reasons" label="Why" placeholder="Why" />
						<Button variant="subtle" size="sm" theme="red" class="w-full" :disabled="!reason" :loading="busy === 'close'" @click="act('close', null, { reason })">Close request</Button>
					</template>
				</section>
			</aside>
		</div>
	</div>
	<MediScopeAskDialog v-if="canAsk" v-model:open="msOpen" source-doctype="Rx Customer Request" :source-name="name" />
</template>

<script setup>
import { computed, defineAsyncComponent, reactive, ref } from "vue";
import { Badge, Button, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import DetailSkeleton from "@/components/skeletons/DetailSkeleton.vue";
import { api, errorText } from "@/api";
import { bootNow } from "@/boot";
import { date, dateTime } from "@/format";

const props = defineProps({ name: String });
const THEME = { Open: "gray", Ready: "green", "Partly Fulfilled": "blue", Fulfilled: "gray", Closed: "gray" };
const LTHEME = { Pending: "gray", Arrived: "green", Partly: "blue", Fulfilled: "gray", Unavailable: "red", Substituted: "gray" };
const LLABEL = { Pending: "Waiting", Arrived: "Arrived", Partly: "Partly given", Fulfilled: "Given", Unavailable: "Not available", Substituted: "Something else" };
const d = ref(null);
const error = ref("");
const busy = ref("");
const give = reactive({});
const alts = reactive({});
const pickAlt = reactive({});
const reason = ref(null);

const qty = (v) => (Math.round(v * 100) / 100).toLocaleString();
const open = computed(() => d.value && ["Open", "Ready", "Partly Fulfilled"].includes(d.value.status));
const hasPending = computed(() => d.value?.lines.some((l) => l.item && ["Pending", "Partly"].includes(l.status)));
// RxPharmily: ask the other pharmacies (MediScope) for a line still waiting
const canAsk = !!bootNow()?.can?.mediscope_ask;
const MediScopeAskDialog = defineAsyncComponent(() => import("@/components/MediScopeAskDialog.vue"));
const msOpen = ref(false);
const waiting = computed(() => d.value?.lines.some((l) => ["Pending", "Partly"].includes(l.status)));

function show(v) {
	d.value = v;
	for (const l of v.lines) give[l.row] = l.qty;
}

async function load() {
	try {
		show(await api("rx_ui.api.customer_requests.request", { name: props.name }));
	} catch (e) {
		error.value = errorText(e);
	}
}

async function act(action, row = null, extra = {}) {
	busy.value = action + (row || "");
	error.value = "";
	try {
		show(await api("rx_ui.api.customer_requests.act", { name: props.name, action, row, ...extra }));
		toast.success({ give: "Given", unavailable: "Marked not available", available: "Waiting again", instead: "Done", close: "Closed", reopen: "Reopened" }[action]);
		if (action === "instead") delete alts[row];
		reason.value = null;
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = "";
	}
}

async function loadAlts() {
	busy.value = "alts";
	try {
		const r = await api("rx_ui.api.customer_requests.instead", { name: props.name });
		for (const l of d.value.lines) if (l.item && ["Pending", "Partly"].includes(l.status)) alts[l.row] = [];
		for (const x of r) alts[x.row] = x.alts;
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = "";
	}
}

load();
</script>
