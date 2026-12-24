<!-- /offline/<name>: one offline sale. Not saved: the error, how many times the till
     tried, and the sale as the till sent it (items, batches, payments) to enter it again;
     it closes itself once the till's retry saves it. Batch changed: the batch picked and
     the one recorded for each line. Mark resolved with a note (and the sale entered again). -->
<template>
	<PageTop :title="d ? d.name : 'Offline sale'" :subtitle="d ? `${d.till || ''} · ${d.cashier || ''}` : ''" :crumbs="[{ label: 'Offline sales', to: '/offline' }]">
		<template v-if="d" #actions>
			<a :href="d.desk_url"><Button variant="ghost" size="sm" icon="lucide-external-link" label="Open in the desk" /></a>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<DetailSkeleton v-if="!d && !error" :heading="false" :fields="4" :lines="3" />
		<template v-else-if="d">
			<section class="mb-4 rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3">
				<div class="flex flex-wrap items-center gap-2">
					<Badge v-if="d.status === 'Resolved'" theme="green" label="Resolved" />
					<Badge v-else-if="d.kind === 'Sync Failed'" theme="red" label="Not saved" />
					<Badge v-else theme="amber" label="Saved with another batch" />
					<span class="text-sm text-ink-gray-6">{{ money(d.total) }}{{ d.customer ? ` · ${d.customer}` : "" }} · {{ dateTime(d.sold_on) }}</span>
					<RouterLink v-if="d.sales_invoice" :to="`/doc/sales-invoice/${encodeURIComponent(d.sales_invoice)}`" class="text-sm font-medium text-ink-gray-8 underline underline-offset-2">{{ d.sales_invoice }}</RouterLink>
				</div>
				<template v-if="d.kind === 'Sync Failed' && d.status === 'Open'">
					<p class="mt-2 text-sm text-ink-red-7">{{ d.error }}</p>
					<p class="mt-1 text-xs text-ink-gray-5">Tried {{ d.attempts }} {{ d.attempts === 1 ? "time" : "times" }}, last {{ dateTime(d.last_try) }}. The sale is only on that till, which tries again each time it syncs: fix the cause (usually stock) and it saves and closes by itself. If the cashier deleted it on the till, enter it again from what's below.</p>
				</template>
				<p v-else-if="d.kind === 'Batch Changed' && d.status === 'Open'" class="mt-2 text-xs text-ink-gray-5">The batch picked offline was short or had expired, so the sale was recorded against another. Check the shelf: the stock of these batches may be off.</p>
				<p v-if="d.note" class="mt-2 whitespace-pre-line text-sm text-ink-gray-7">{{ d.note }}</p>
				<p v-if="d.resolved_by" class="mt-1 text-xs text-ink-gray-5">Resolved by {{ d.resolved_by }}, {{ dateTime(d.resolved_on) }}</p>
			</section>

			<template v-if="d.changes.length">
				<h3 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Batches</h3>
				<ul class="mb-4 divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
					<li v-for="(c, i) in d.changes" :key="i" class="px-4 py-2.5 text-sm">
						<RouterLink :to="{ path: '/lookup', query: { item: c.item_code } }" class="text-ink-gray-9 hover:underline">{{ c.item_name || c.item_code }}</RouterLink>
						<span class="text-ink-gray-5"> × {{ qty(c.qty) }} {{ c.uom }}</span>
						<div class="mt-0.5 text-xs text-ink-gray-6">Picked <span class="font-medium">{{ c.picked || "—" }}</span> → recorded <span class="font-medium">{{ c.recorded || "—" }}</span>{{ c.reason ? ` · ${c.reason}` : "" }}</div>
					</li>
				</ul>
			</template>

			<template v-if="d.cart.items?.length">
				<h3 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">The sale as the till sent it</h3>
				<ul class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
					<li v-for="(it, i) in d.cart.items" :key="i" class="flex items-center gap-3 px-4 py-2 text-sm">
						<div class="min-w-0 flex-1">
							<div class="truncate text-ink-gray-9">{{ it.item_name }}</div>
							<div class="truncate text-xs text-ink-gray-5">{{ [it.item_code, it.batch_no ? `batch ${it.batch_no}` : null].filter(Boolean).join(" · ") }}</div>
						</div>
						<span class="tabular-nums text-ink-gray-7">{{ qty(it.qty) }} {{ it.uom }} × {{ money(it.rate) }}</span>
					</li>
					<li v-for="p in d.cart.payments" :key="p.mode" class="flex items-center gap-3 bg-surface-gray-1 px-4 py-2 text-sm">
						<span class="flex-1 text-ink-gray-6">Paid {{ p.mode }}</span>
						<span class="tabular-nums text-ink-gray-8">{{ money(p.amount) }}</span>
					</li>
				</ul>
			</template>

			<section v-if="d.can_resolve" class="mt-5 space-y-3 border-t border-outline-gray-1 pt-4">
				<div class="grid gap-3 @2xl:grid-cols-[minmax(0,2fr)_minmax(0,1fr)]">
					<label class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">What was done{{ d.kind === "Sync Failed" ? " *" : "" }}</span>
						<input v-model="note" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" :placeholder="d.kind === 'Sync Failed' ? 'e.g. Entered again at the till' : 'e.g. Shelf checked, counts fine'" />
					</label>
					<label v-if="d.kind === 'Sync Failed'" class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Entered again as</span>
						<input v-model="invoice" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm uppercase" placeholder="SINV-… (optional)" />
					</label>
				</div>
				<div class="flex justify-end">
					<Button variant="solid" size="md" icon-left="lucide-check" :loading="busy" :disabled="d.kind === 'Sync Failed' && !note.trim() && !invoice.trim()" @click="resolve">Mark resolved</Button>
				</div>
			</section>
		</template>
	</div>
</template>

<script setup>
import { ref, watch } from "vue";
import { Badge, Button, toast } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import DetailSkeleton from "@/components/skeletons/DetailSkeleton.vue";
import { api, errorText } from "@/api";
import { dateTime, money, qty } from "@/format";

const props = defineProps({ name: String });
const d = ref(null);
const error = ref("");
const busy = ref(false);
const note = ref("");
const invoice = ref("");

async function resolve() {
	busy.value = true;
	error.value = "";
	try {
		d.value = await api("rx_ui.api.offline.resolve", { name: d.value.name, note: note.value, sales_invoice: invoice.value.trim() || null });
		toast.success("Resolved");
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}

watch(
	() => props.name,
	async (n) => {
		d.value = null;
		error.value = "";
		try {
			d.value = await api("rx_ui.api.offline.get", { name: n });
		} catch (e) {
			error.value = errorText(e);
		}
	},
	{ immediate: true },
);
</script>
