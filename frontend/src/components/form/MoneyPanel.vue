<!-- The money of a form with taxes and discounts (rx_ui.forms.money): the Discounts switch
     (the screen's own: off, the form stays simple), the order discount (a % or an amount, on the
     total before tax) while it's edited, then the totals as saving makes
     them: the items, less the order discount, before tax, each tax, the total. While typing the
     totals come from the server (rx_ui.api.forms.preview), so taxes inside the price and ERPNext's
     rounding show as they'll be saved; until it answers, the lines' sum. A sales discount over
     the person's limit (rx_setup) is said here: confirming would be refused. -->
<template>
	<section class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3 text-sm">
		<!-- the Discounts switch: the screen's own (nothing saved); off, no discount boxes -->
		<div v-if="editable && (spec.order_discount || spec.line_discount)" class="mb-3 flex items-center gap-2.5 border-b border-outline-gray-1 pb-3">
			<Switch :model-value="discounts" size="md" label="Discounts" class="rx-disc-switch" @update:model-value="(v) => emit('discounts', v)" />
			<span v-if="!discounts" class="text-xs text-ink-gray-5">on a line or off the order</span>
		</div>
		<div v-if="editable && discounts && spec.order_discount" class="mb-3 flex flex-wrap items-center gap-x-3 gap-y-2 border-b border-outline-gray-1 pb-3">
			<span class="text-ink-gray-7">Order discount</span>
			<div class="flex items-center gap-1.5">
				<input
					:value="current || ''"
					type="number"
					inputmode="decimal"
					min="0"
					:max="mode === 'pct' ? 100 : undefined"
					step="any"
					placeholder="0"
					class="h-8 w-20 rounded-4 border border-outline-gray-2 bg-surface-base px-2 text-right text-sm tabular-nums placeholder:text-ink-gray-3 focus:border-outline-gray-4 focus:outline-none"
					aria-label="Order discount"
					@input="put($event.target.value)"
				/>
				<div class="flex rounded-4 bg-surface-gray-2 p-0.5" role="group" aria-label="Order discount as">
					<button
						v-for="m in modes"
						:key="m.value"
						type="button"
						class="h-7 rounded-[5px] px-2.5 text-xs"
						:class="mode === m.value ? 'bg-surface-base font-medium text-ink-gray-9 shadow-sm' : 'text-ink-gray-6 hover:text-ink-gray-8'"
						@click="switchTo(m.value)"
					>
						{{ m.label }}
					</button>
				</div>
			</div>
			<span class="text-xs text-ink-gray-5">off the total before tax</span>
		</div>

		<template v-if="t">
			<Row label="Items" :value="money(t.net_total + (t.discount_amount || 0), currency)" />
			<div v-if="t.line_discount" class="-mt-0.5 mb-1 text-xs text-ink-gray-5">
				{{ money(t.line_discount, currency) }} off the lines{{ t.included ? " (prices with tax)" : "" }}
			</div>
			<Row v-if="t.discount_amount" label="Order discount" :value="`− ${money(t.discount_amount, currency)}`" tone="green" />
			<Row v-if="t.discount_amount || (t.tax_rows || []).length" label="Before tax" :value="money(t.net_total, currency)" />
			<Row
				v-for="(x, i) in t.tax_rows || []"
				:key="i"
				:label="`${x.description}${x.rate ? ` · ${num(x.rate)}%` : ''}`"
				:value="`${x.deducted ? '− ' : ''}${money(x.amount, currency)}`"
			/>
			<div class="mt-1.5 flex items-baseline justify-between border-t border-outline-gray-1 pt-1.5">
				<span class="text-base font-semibold text-ink-gray-9">Total</span>
				<span class="text-base font-semibold tabular-nums text-ink-gray-9">{{ money(t.grand_total, currency) }}</span>
			</div>
			<div v-if="t.included" class="mt-0.5 text-right text-xs text-ink-gray-5">Prices include tax</div>
		</template>
		<div v-else class="flex items-baseline justify-between">
			<span class="text-ink-gray-6">Before tax</span>
			<span class="font-medium tabular-nums text-ink-gray-9">{{ money(fallback, currency) }}</span>
		</div>

		<div v-if="over" class="mt-3 flex gap-2 rounded-6 border border-outline-amber-2 bg-surface-amber-1 px-3 py-2 text-xs text-ink-amber-7">
			<span class="lucide-triangle-alert mt-0.5 size-3.5 shrink-0" />
			<span>
				This is discounted {{ num(discount.given) }}%: the most you can give is {{ num(discount.limit) }}%.
				Ask a manager to give more, or lower the discount.
			</span>
		</div>
	</section>
</template>

<script setup>
import { computed, h, ref, watch } from "vue";
import { Switch } from "frappe-ui";
import { money } from "@/format";

const props = defineProps({
	spec: Object, // definition.money
	totals: Object, // the saved document's, or the preview's
	discount: Object, // {given, limit} (preview, sales)
	values: Object,
	editable: Boolean,
	currency: String,
	fallback: Number, // the lines' sum before the preview answers
	discounts: Boolean, // the Discounts switch
});
const emit = defineEmits(["set", "discounts"]);
const t = computed(() => props.totals || null);
const num = (v) => Number(v || 0).toLocaleString(undefined, { maximumFractionDigits: 2 });

const PCT = "additional_discount_percentage";
const AMOUNT = "discount_amount";
const modes = computed(() => [
	{ value: "pct", label: "%" },
	{ value: "amount", label: props.currency || "Amount" },
]);
const mode = ref(Number(props.values?.[AMOUNT]) > 0 ? "amount" : "pct");
watch(
	() => [props.values?.[PCT], props.values?.[AMOUNT]],
	([p, a]) => {
		if (Number(a) > 0 && !Number(p)) mode.value = "amount";
		else if (Number(p) > 0) mode.value = "pct";
	},
);
const current = computed(() => Number(props.values?.[mode.value === "pct" ? PCT : AMOUNT]) || 0);

function put(raw) {
	const v = raw === "" ? 0 : Math.max(0, Number(raw) || 0);
	if (mode.value === "pct") {
		emit("set", PCT, Math.min(v, 100));
		if (Number(props.values?.[AMOUNT])) emit("set", AMOUNT, 0);
	} else {
		emit("set", AMOUNT, v);
		if (Number(props.values?.[PCT])) emit("set", PCT, 0);
	}
}
// switching keeps the discount there is, in the other form (5% of 200 ↔ 10.00)
function switchTo(m) {
	if (m === mode.value) return;
	const base = (t.value?.net_total || 0) + (t.value?.discount_amount || 0);
	const was = current.value;
	mode.value = m;
	if (!was) return;
	if (m === "amount") put(base ? Math.round(((base * was) / 100) * 100) / 100 : 0);
	else put(base ? Math.round(((was / base) * 100) * 100) / 100 : 0);
}

const over = computed(() => {
	const d = props.discount;
	return props.editable && d && d.limit != null && Number(d.given) > Number(d.limit) + 0.005;
});

const Row = (p) =>
	h("div", { class: "flex items-baseline justify-between py-0.5" }, [
		h("span", { class: "min-w-0 truncate pe-3 text-ink-gray-6" }, p.label),
		h("span", { class: ["shrink-0 tabular-nums", p.tone === "green" ? "text-ink-green-7" : "text-ink-gray-8"] }, p.value),
	]);
Row.props = ["label", "value", "tone"];
</script>

<style scoped>
/* frappe-ui's Switch, its off state made plain in both themes: a light grey track on the white
   panel (or a dark one on the dark panel) is under 2:1 and hard to see, so off is drawn as an
   outline with a grey thumb (ink-gray-5: 4:1 against the panel in light and dark); on stays
   frappe-ui's own (near-black / near-white track). */
.rx-disc-switch :deep(button[role="switch"][data-state="unchecked"]) {
	background-color: var(--surface-base);
	box-shadow: inset 0 0 0 1.5px var(--ink-gray-5);
}
.rx-disc-switch :deep(button[role="switch"][data-state="unchecked"] > span) {
	background-color: var(--ink-gray-5);
	box-shadow: none;
}
</style>

