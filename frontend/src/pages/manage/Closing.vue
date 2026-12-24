<!-- /shifts/<closing>: one shift's closing (POS Next): by way of payment, the opening
     float, what was expected, what was counted and the difference; then the shift's sales,
     returns, credit sales and expenses. Print / PDF and the desk for the rest. -->
<template>
	<PageTop :title="c ? `${c.till} · ${c.cashier}` : 'Closing'" :subtitle="c ? `${dateTime(c.start)} – ${dateTime(c.end)}` : ''" :crumbs="[{ label: 'Tills and shifts', to: '/shifts' }]">
		<template v-if="c" #actions>
			<a :href="c.pdf_url"><Button variant="subtle" size="sm" icon-left="lucide-file-down">PDF</Button></a>
			<a :href="c.print_url" target="_blank" rel="noopener"><Button variant="subtle" size="sm" icon-left="lucide-printer">Print</Button></a>
			<a :href="c.desk_url"><Button variant="ghost" size="sm" icon="lucide-external-link" label="Open in the desk" /></a>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<DetailSkeleton v-if="!c && !error" :heading="false" :figures="4" :fields="0" :lines="4" />
		<template v-else-if="c">
			<section class="mb-4 grid grid-cols-2 gap-2 @2xl:grid-cols-4">
				<div v-for="t in tiles" :key="t.l" class="rounded-6 border border-outline-gray-1 bg-surface-base px-3 py-2.5">
					<div class="text-xs text-ink-gray-5">{{ t.l }}</div>
					<div class="mt-0.5 text-sm font-semibold tabular-nums sm:text-base" :class="t.c || 'text-ink-gray-9'">{{ t.v }}</div>
					<div v-if="t.s" class="text-xs text-ink-gray-5">{{ t.s }}</div>
				</div>
			</section>

			<h3 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">The count</h3>
			<div class="overflow-x-auto rounded-6 border border-outline-gray-1 bg-surface-base">
				<table class="w-full text-sm">
					<thead class="border-b border-outline-gray-1 text-xs text-ink-gray-5">
						<tr>
							<th class="px-4 py-2 text-start font-normal">Payment</th>
							<th class="px-3 py-2 text-end font-normal">Float</th>
							<th class="px-3 py-2 text-end font-normal">Expected</th>
							<th class="px-3 py-2 text-end font-normal">Counted</th>
							<th class="px-4 py-2 text-end font-normal">Difference</th>
						</tr>
					</thead>
					<tbody class="divide-y divide-outline-gray-1">
						<tr v-for="p in c.payments" :key="p.mode">
							<td class="px-4 py-2 text-ink-gray-8">{{ p.mode }}</td>
							<td class="px-3 py-2 text-end tabular-nums text-ink-gray-6">{{ money(p.opening, c.currency) }}</td>
							<td class="px-3 py-2 text-end tabular-nums text-ink-gray-7">{{ money(p.expected, c.currency) }}</td>
							<td class="px-3 py-2 text-end tabular-nums text-ink-gray-9">{{ money(p.counted, c.currency) }}</td>
							<td class="px-4 py-2 text-end font-medium tabular-nums" :class="tone(p.difference)">{{ signed(p.difference) }}</td>
						</tr>
					</tbody>
				</table>
			</div>
			<p v-if="c.closed_by" class="mt-2 text-xs text-ink-gray-5">Closed for the cashier by {{ c.closed_by }}.</p>

			<template v-if="c.expense_rows.length">
				<h3 class="mb-2 mt-6 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Paid out of the till</h3>
				<ul class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
					<li v-for="(e, i) in c.expense_rows" :key="i" class="flex items-center gap-3 px-4 py-2 text-sm">
						<span class="min-w-0 flex-1 truncate text-ink-gray-8">{{ e.remarks || e.account }}</span>
						<span class="tabular-nums text-ink-gray-7">{{ money(e.amount, c.currency) }}</span>
					</li>
				</ul>
			</template>
		</template>
	</div>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { Button } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import DetailSkeleton from "@/components/skeletons/DetailSkeleton.vue";
import { api, errorText } from "@/api";
import { dateTime, money } from "@/format";

const props = defineProps({ name: String });
const c = ref(null);
const error = ref("");

const total = computed(() => (c.value ? Math.round(c.value.payments.reduce((s, p) => s + p.difference, 0) * 100) / 100 : 0));
const tone = (n) => (Math.abs(n) < 0.005 ? "text-ink-green-7" : n < 0 ? "text-ink-red-7" : "text-ink-amber-7");
const signed = (n) => (Math.abs(n) < 0.005 ? "Balanced" : (n > 0 ? "+" : "−") + money(Math.abs(n), c.value.currency));
const tiles = computed(() => {
	const x = c.value;
	return [
		{ l: "Sales", v: money(x.grand_total, x.currency), s: `${x.invoices} ${x.invoices === 1 ? "invoice" : "invoices"}` },
		{ l: "Returns", v: money(Math.abs(x.returns_total), x.currency), s: `${x.returns} ${x.returns === 1 ? "return" : "returns"}` },
		{ l: "On account", v: money(x.on_account, x.currency), s: x.expenses ? `${money(x.expenses, x.currency)} paid out` : "credit sales" },
		{ l: "The count", v: Math.abs(total.value) < 0.005 ? "Balanced" : `${total.value < 0 ? "Short" : "Over"} ${money(Math.abs(total.value), x.currency)}`, c: tone(total.value) },
	];
});

watch(
	() => props.name,
	async (n) => {
		c.value = null;
		error.value = "";
		try {
			c.value = await api("rx_ui.api.shifts.closing", { name: n });
		} catch (e) {
			error.value = errorText(e);
		}
	},
	{ immediate: true },
);
</script>
