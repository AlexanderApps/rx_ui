<!-- /supplier-return: stock back to the supplier it came from (rx_ui.api.supplier_returns).
     Choose the supplier (or come from their card, a batch or Write off), then what goes back by
     batch and where it is now — the shelves or the branch's Expired-Damaged — with why and the
     supplier's reference. One return per receipt it came in on: a Purchase Receipt return, or a
     debit note where the invoice moves stock. -->
<template>
	<PageTop :menu="false" :desk="ctx?.debit_note ? '/app/purchase-invoice?is_return=1' : '/app/purchase-receipt?is_return=1'" title="Return to supplier" :subtitle="data?.supplier_name || ''" :crumbs="crumbs">
		<template v-if="data && !done && data.lines.length" #actions>
			<div class="text-right text-sm">
				<div class="font-medium tabular-nums text-ink-gray-9">{{ money(total, currency) }}</div>
				<div class="text-xs text-ink-gray-5">{{ chosen.length }} {{ chosen.length === 1 ? "line" : "lines" }} back</div>
			</div>
			<Button variant="solid" size="sm" icon-left="lucide-package-minus" :loading="busy" :disabled="!ok" @click="go">Return</Button>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />

		<!-- 1. the supplier -->
		<section v-if="!supplier" class="mx-auto max-w-xl">
			<StickyBar>
				<div class="relative">
					<span class="lucide-search pointer-events-none absolute start-3 top-1/2 size-4 -translate-y-1/2 text-ink-gray-4" />
					<input v-model="txt" class="h-10 w-full rounded-6 border border-outline-gray-2 bg-surface-base ps-9 pe-3 text-sm placeholder:text-ink-gray-4" placeholder="Supplier" aria-label="Find a supplier" />
				</div>
			</StickyBar>
			<ListSkeleton v-if="suppliers === null" :rows="5" class="mt-3" />
			<div v-else-if="!suppliers.length" class="mt-3 rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-6 text-center text-sm text-ink-gray-5">No supplier has delivered to your branches in the last two years{{ txt ? ` matching "${txt}"` : "" }}.</div>
			<ul v-else class="mt-3 divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<li v-for="s in suppliers" :key="s.name">
					<RouterLink :to="{ query: { supplier: s.name } }" class="flex items-center gap-3 px-4 py-3 text-sm hover:bg-surface-gray-1">
						<span class="min-w-0 flex-1 truncate text-ink-gray-9">{{ s.supplier_name }}</span>
						<span class="text-xs text-ink-gray-5">last delivery {{ date(s.last) }}</span>
						<span class="lucide-chevron-right size-4 text-ink-gray-4" />
					</RouterLink>
				</li>
			</ul>
		</section>

		<template v-else>
			<DetailSkeleton v-if="!data && !error" :heading="false" :fields="2" :lines="5" />

			<!-- 3. done -->
			<section v-else-if="done" class="mx-auto max-w-md pt-6 text-center">
				<div class="mx-auto mb-4 size-14 grid place-items-center rounded-full bg-surface-green-2"><span class="lucide-package-minus size-6 text-ink-green-7" /></div>
				<h2 class="text-lg font-semibold text-ink-gray-9">{{ allIn ? "Returned to the supplier" : "Saved for a manager" }}</h2>
				<p class="mt-1 text-sm text-ink-gray-6">
					<template v-if="done.debit_note">{{ allIn ? `What you owe ${data.supplier_name} goes down by ${money(made, currency)}.` : "A manager submits it to send the stock out and take it off what you owe." }}</template>
					<template v-else>{{ allIn ? "The stock is out of your warehouses." : "A manager submits it to send the stock out." }}</template>
				</p>
				<ul class="mt-4 divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base text-start">
					<li v-for="m in done.made" :key="m.name" class="px-4 py-2.5 text-sm">
						<div class="flex items-center gap-2">
							<RouterLink v-if="m.doc?.to" :to="m.doc.to" class="min-w-0 flex-1 truncate text-ink-gray-9 hover:underline">{{ m.name }}</RouterLink>
							<a v-else :href="m.desk_url" class="min-w-0 flex-1 truncate text-ink-gray-9 hover:underline">{{ m.name }}</a>
							<Badge v-if="!m.submitted" theme="amber" label="Draft" />
							<span class="tabular-nums text-ink-gray-9">{{ money(m.amount, m.currency) }}</span>
						</div>
						<div class="text-xs text-ink-gray-5">against {{ m.against }}</div>
						<div v-if="!done.debit_note && m.billed && m.submitted" class="mt-1 text-xs text-ink-amber-7">
							{{ m.against }} is already on a supplier invoice: record their credit as a debit note. <a :href="m.desk_url" class="underline">In the desk</a>
						</div>
					</li>
				</ul>
				<div class="mt-6 flex flex-col gap-2">
					<Button variant="solid" size="md" icon-left="lucide-plus" @click="again">Return more</Button>
					<RouterLink :to="`/suppliers/${encodeURIComponent(supplier)}`" class="inline-flex items-center justify-center gap-1.5 py-2 text-sm text-ink-gray-6 hover:text-ink-gray-9"><span class="lucide-arrow-left size-4" />Back to {{ data.supplier_name }}</RouterLink>
					<RouterLink to="/returns?kind=suppliers" class="inline-flex items-center justify-center gap-1.5 py-1 text-sm text-ink-gray-6 hover:text-ink-gray-9"><span class="lucide-undo-2 size-4" />All returns to suppliers</RouterLink>
				</div>
			</section>

			<!-- 2. what goes back -->
			<template v-else-if="data">
				<div v-if="!data.lines.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-6 text-center text-sm text-ink-gray-5">
					Nothing from {{ data.supplier_name }} is in your warehouses to return: nothing received from them in the last two years is still in stock, or it has all gone back.
					<RouterLink :to="{ query: {} }" class="mt-2 block font-medium text-ink-gray-7">Choose another supplier</RouterLink>
				</div>
				<div v-else class="grid items-start gap-6 @3xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
					<div class="min-w-0">
						<StickyBar>
							<div class="relative">
								<span class="lucide-search pointer-events-none absolute start-3 top-1/2 size-4 -translate-y-1/2 text-ink-gray-4" />
								<input v-model="filter" class="h-9 w-full rounded-6 border border-outline-gray-2 bg-surface-base ps-9 pe-3 text-sm placeholder:text-ink-gray-4" placeholder="Item or batch" aria-label="Find an item or batch" />
							</div>
						</StickyBar>
						<div class="mt-2 grid gap-2">
							<div v-if="!shown.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-4 text-center text-sm text-ink-gray-5">Nothing matches "{{ filter }}".</div>
							<article v-for="l in shown" :key="l.key" class="rounded-6 border bg-surface-base p-3" :class="l.qty > 0 ? 'border-outline-gray-3' : 'border-outline-gray-1'">
								<div class="flex items-start gap-3">
									<div class="min-w-0 flex-1">
										<div class="text-sm font-medium text-ink-gray-9">{{ l.item_name }}</div>
										<div class="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-ink-gray-5">
											<RouterLink v-if="l.batch_no" :to="`/batches/${encodeURIComponent(l.batch_no)}`" class="hover:underline">{{ l.batch_no }}</RouterLink>
											<span v-if="l.expiry_date">exp. {{ date(l.expiry_date) }}</span>
											<Badge v-if="l.expired" theme="red" :label="`Expired ${-l.days} d ago`" />
											<Badge v-else-if="l.days != null && l.days <= 90" theme="amber" :label="`${l.days} d left`" />
										</div>
										<div class="text-xs text-ink-gray-5">
											<span :class="l.unfit ? 'text-ink-gray-7' : ''">{{ l.warehouse_label }}</span> · {{ qty(l.in_stock) }} {{ l.uom }} there · {{ money(l.rate, l.currency) }} each
										</div>
										<div v-if="l.left < l.in_stock" class="text-xs text-ink-gray-5">{{ qty(l.left) }} came from {{ data.supplier_name }} (the rest from elsewhere)</div>
									</div>
									<div class="flex shrink-0 flex-col items-end gap-1">
										<QtyStepper v-model="l.qty" :max="l.max" :label="`Returning ${l.item_name}`" />
										<button v-if="l.qty < l.max" type="button" class="text-xs text-ink-gray-5 hover:text-ink-gray-9" @click="l.qty = l.max">All {{ qty(l.max) }}</button>
									</div>
								</div>
							</article>
						</div>
					</div>
					<div class="grid gap-4 @3xl:sticky @3xl:top-4">
						<div>
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">Why is it going back?</span>
							<div class="mb-2 flex flex-wrap gap-1.5">
								<button
									v-for="r in ctx?.reasons || []"
									:key="r"
									type="button"
									class="rounded-full border px-2.5 py-1 text-xs"
									:class="reason === r ? 'border-outline-gray-5 bg-surface-gray-3 text-ink-gray-9' : 'border-outline-gray-2 text-ink-gray-6 hover:text-ink-gray-9'"
									@click="reason = r"
								>{{ r }}</button>
							</div>
							<input v-model="reason" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm placeholder:text-ink-gray-4" placeholder="Or say in a few words" aria-label="Reason" />
						</div>
						<label class="block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">Supplier's reference <span class="font-normal text-ink-gray-5">(optional)</span></span>
							<input v-model="reference" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm placeholder:text-ink-gray-4" placeholder="Their return or credit note number" />
						</label>
						<label class="block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">Note <span class="font-normal text-ink-gray-5">(optional)</span></span>
							<input v-model="note" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm placeholder:text-ink-gray-4" placeholder="Collected by, recall notice…" />
						</label>
						<p class="text-xs text-ink-gray-5">
							<template v-if="ctx?.debit_note">A debit note for each delivery it came on: the stock goes out and its value comes off what you owe {{ data.supplier_name }}.</template>
							<template v-else>A return for each delivery it came on: the stock goes out now; the supplier's credit is recorded on their invoice.</template>
							<template v-if="ctx && !ctx.can_submit"> A manager submits it.</template>
						</p>
					</div>
				</div>
			</template>
		</template>
	</div>
	<ActionBar v-if="data && !done && data.lines.length">
		<div class="flex items-center gap-3">
			<div class="min-w-0 flex-1 text-sm">
				<div class="font-medium tabular-nums text-ink-gray-9">{{ money(total, currency) }} back</div>
				<div class="truncate text-xs text-ink-gray-5">{{ chosen.length ? `${chosen.length} ${chosen.length === 1 ? "line" : "lines"}` : "Choose what's going back" }}{{ chosen.length && !reason.trim() ? " · say why" : "" }}</div>
			</div>
			<Button variant="solid" size="md" icon-left="lucide-package-minus" :loading="busy" :disabled="!ok" @click="go">Return</Button>
		</div>
	</ActionBar>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Badge, Button, toast } from "frappe-ui";
import ActionBar from "@/components/ActionBar.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import QtyStepper from "@/components/QtyStepper.vue";
import StickyBar from "@/components/StickyBar.vue";
import DetailSkeleton from "@/components/skeletons/DetailSkeleton.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { api, errorText } from "@/api";
import { date, money, qty } from "@/format";
import { confirmAction, useLeaveGuard } from "@/leave";

const route = useRoute();
const router = useRouter();
const supplier = computed(() => route.query.supplier || "");
const error = ref("");

// 1. suppliers
const txt = ref("");
const suppliers = ref(null);
let timer;
async function findSuppliers() {
	try {
		suppliers.value = await api("rx_ui.api.supplier_returns.suppliers", { txt: txt.value });
	} catch (e) {
		error.value = errorText(e);
		suppliers.value = [];
	}
}
watch(txt, () => {
	clearTimeout(timer);
	timer = setTimeout(findSuppliers, 250);
});

// 2. what can go back
const ctx = ref(null);
const data = ref(null);
const lines = ref([]);
const filter = ref("");
const reason = ref("");
const reference = ref("");
const note = ref("");
const busy = ref(false);
const done = ref(null);

async function load() {
	error.value = "";
	done.value = null;
	data.value = null;
	if (!supplier.value) {
		if (suppliers.value === null) findSuppliers();
		return;
	}
	try {
		const [c, d] = await Promise.all([ctx.value || api("rx_ui.api.supplier_returns.context"), api("rx_ui.api.supplier_returns.returnable", { supplier: supplier.value })]);
		ctx.value = c;
		lines.value = d.lines.map((l) => ({ ...l, qty: 0 }));
		data.value = d;
		filter.value = route.query.batch || "";
		if (!reason.value && d.lines.some((l) => l.expired && l.batch_no === route.query.batch)) reason.value = "Expired";
	} catch (e) {
		error.value = errorText(e);
	}
}
watch(supplier, load, { immediate: true });

const crumbs = computed(() => (supplier.value && data.value ? [{ label: "Suppliers", to: "/suppliers" }, { label: data.value.supplier_name, to: `/suppliers/${encodeURIComponent(supplier.value)}` }] : []));
const shown = computed(() => {
	const t = filter.value.trim().toLowerCase();
	if (!t) return lines.value;
	if (route.query.batch && filter.value === route.query.batch) return lines.value.filter((l) => l.batch_no === route.query.batch || l.qty > 0); // from its batch page
	return lines.value.filter((l) => [l.item_name, l.item_code, l.batch_no].some((v) => (v || "").toLowerCase().includes(t)) || l.qty > 0);
});
const chosen = computed(() => lines.value.filter((l) => Number(l.qty) > 0));
const currency = computed(() => lines.value[0]?.currency);
const total = computed(() => chosen.value.reduce((t, l) => t + Number(l.qty) * l.rate, 0));
const ok = computed(() => chosen.value.length > 0 && !!reason.value.trim() && !busy.value);
const allIn = computed(() => done.value?.made.every((m) => m.submitted));
const made = computed(() => (done.value?.made || []).reduce((t, m) => t + m.amount, 0));

async function go() {
	if (!ok.value) return;
	const n = chosen.value.length;
	const msg = `About ${money(total.value, currency.value)} of stock leaves your warehouses for ${data.value.supplier_name}.`;
	if (!(await confirmAction(`Return ${n} ${n === 1 ? "line" : "lines"} to ${data.value.supplier_name}?`, msg, "Return", "gray"))) return;
	busy.value = true;
	error.value = "";
	try {
		done.value = await api("rx_ui.api.supplier_returns.make", {
			supplier: supplier.value,
			lines: chosen.value.map((l) => ({ item_code: l.item_code, batch_no: l.batch_no, warehouse: l.warehouse, qty: Number(l.qty) })),
			reason: reason.value.trim(),
			reference: reference.value.trim(),
			note: note.value.trim(),
		});
		toast.success(done.value.made.length === 1 ? `${done.value.made[0].name}: ${done.value.made[0].submitted ? "returned" : "saved"}` : `${done.value.made.length} returns made`);
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}
async function again() {
	reason.value = reference.value = note.value = "";
	if (route.query.batch) await router.replace({ query: { supplier: supplier.value } });
	load();
}

useLeaveGuard(() => !done.value && chosen.value.length > 0);
</script>
