<!-- Item lines of a simple form: scan or search to add, quantity (and rate) per line, and a
     discount % when the form has discounts and its Discounts switch is on (spec.discount,
     discounts: the rate is the price before it). A
     line may say what's done with it (done: "30 received") and how low it may go (min_qty: it
     can't then be removed, nor its quantity go under it). -->
<template>
	<section class="space-y-2">
		<div v-if="editable" class="relative">
			<div class="flex h-10 items-center gap-2 rounded-4 border border-outline-gray-2 bg-surface-base px-3 focus-within:border-outline-gray-4">
				<span class="lucide-scan-barcode size-4 text-ink-gray-5" />
				<input
					v-model="find"
					class="border-0 p-0 shadow-none focus:ring-0 min-w-0 flex-1 bg-transparent text-sm text-ink-gray-9 placeholder:text-ink-gray-4 focus:outline-none"
					placeholder="Scan a barcode or search an item"
					autocomplete="off"
					@keydown.enter.prevent="lookup(true)"
					@input="lookup(false)"
				/>
			</div>
			<ul v-if="found.length" class="absolute inset-x-0 z-20 mt-1 max-h-72 overflow-auto rounded-6 border border-outline-gray-2 bg-surface-base py-1 shadow-lg">
				<li v-for="it in found" :key="it.item_code">
					<button class="w-full px-3 py-2 text-left hover:bg-surface-gray-1" @click="add(it)">
						<div class="text-sm text-ink-gray-9">{{ it.item_name }}</div>
						<div class="text-xs text-ink-gray-5">{{ it.item_code }}</div>
					</button>
				</li>
			</ul>
		</div>

		<ItemCount v-if="lines.length" :lines="lines" />
		<div v-if="!lines.length" class="rounded-6 border border-dashed border-outline-gray-3 px-4 py-6 text-center text-sm text-ink-gray-5">
			{{ spec.empty_text }}
		</div>

		<div v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
			<div v-for="l in lines" :key="l.key" class="flex flex-wrap items-center gap-x-3 gap-y-2 px-3 py-2.5">
				<div class="min-w-0 flex-1 basis-40">
					<div class="truncate text-sm font-semibold text-ink-gray-9">{{ l.item_name || l.item_code }}</div>
					<div class="text-xs text-ink-gray-5">{{ l.item_code }}<span v-if="l.uom && !picksUnit(l)"> · {{ l.uom }}</span><span v-if="l.done" class="text-ink-green-7"> · {{ l.done }}</span></div>
				</div>
				<template v-if="editable">
					<div class="flex items-center gap-1">
						<button class="size-8 grid place-items-center rounded-4 border border-outline-gray-2 text-ink-gray-7 hover:bg-surface-gray-2" aria-label="Less" @click="step(l, -1)">
							<span class="lucide-minus size-4" />
						</button>
						<input
							v-model.number="l.qty"
							type="number"
							inputmode="decimal"
							min="0"
							class="h-8 w-14 rounded-4 border border-outline-gray-2 bg-surface-base text-center text-sm tabular-nums focus:border-outline-gray-4 focus:outline-none"
							:aria-label="`${spec.qty_label} of ${l.item_name}`"
						/>
						<button class="size-8 grid place-items-center rounded-4 border border-outline-gray-2 text-ink-gray-7 hover:bg-surface-gray-2" aria-label="More" @click="step(l, 1)">
							<span class="lucide-plus size-4" />
						</button>
					</div>
					<!-- the unit: only when the item has more than one (Tablet, Box of 10…) -->
					<select
						v-if="picksUnit(l)"
						:value="l.uom"
						class="h-8 rounded-4 border border-outline-gray-2 bg-surface-base py-0 pe-7 ps-2 text-sm text-ink-gray-8 focus:border-outline-gray-4 focus:outline-none focus:ring-0"
						:aria-label="`Unit of ${l.item_name}`"
						@change="$emit('unit', l, $event.target.value)"
					>
						<option v-for="u in l.uoms" :key="u.uom" :value="u.uom">{{ unitLabel(u, l.uoms) }}</option>
					</select>
					<div v-if="spec.rate" class="flex items-center gap-1">
						<span class="text-xs text-ink-gray-5">@</span>
						<input
							v-if="!l.rate_locked"
							v-model.number="l.rate"
							type="number"
							inputmode="decimal"
							min="0"
							step="any"
							class="h-8 w-20 rounded-4 border border-outline-gray-2 bg-surface-base px-2 text-right text-sm tabular-nums focus:border-outline-gray-4 focus:outline-none"
							:aria-label="`${spec.rate_label} of ${l.item_name}`"
						/>
						<span v-else class="w-20 text-right text-sm tabular-nums text-ink-gray-7" :title="l.done ? 'Billed: its price stays' : 'The delivery\'s price (Maintain Same Rate)'">{{ money(l.rate, currency) }}</span>
					</div>
					<label v-if="spec.discount && discounts && !l.rate_locked && !changing" class="flex items-center gap-1" :title="`Discount on ${l.item_name || l.item_code}`">
						<span class="text-xs text-ink-gray-5">less</span>
						<input
							v-model.number="l.discount"
							type="number"
							inputmode="decimal"
							min="0"
							max="100"
							step="any"
							placeholder="0"
							class="h-8 w-14 rounded-4 border border-outline-gray-2 bg-surface-base px-2 text-right text-sm tabular-nums placeholder:text-ink-gray-3 focus:border-outline-gray-4 focus:outline-none"
							:aria-label="`Discount % on ${l.item_name}`"
						/>
						<span class="text-xs text-ink-gray-5">%</span>
					</label>
					<button
						class="size-8 grid place-items-center rounded-4 text-ink-gray-4 hover:bg-surface-gray-2 hover:text-ink-red-7 disabled:opacity-30 disabled:hover:bg-transparent disabled:hover:text-ink-gray-4"
						:disabled="Number(l.min_qty) > 0"
						:title="Number(l.min_qty) > 0 ? 'Part of it is received: it stays' : 'Remove'"
						aria-label="Remove"
						@click="$emit('remove', l)"
					>
						<span class="lucide-trash-2 size-4" />
					</button>
				</template>
				<template v-else>
					<!-- read only: the amount, and quantity × unit price under it (as on a saved document) -->
					<div v-if="spec.rate" class="shrink-0 text-end">
						<div class="text-sm tabular-nums text-ink-gray-8">{{ money(amount(l), currency) }}</div>
						<div class="text-xs tabular-nums text-ink-gray-5">
							{{ qty(l.qty) }} × {{ money(l.rate, currency) }}<span v-if="Number(l.discount)" class="text-ink-green-7"> less {{ pct(l.discount) }}%</span>
						</div>
					</div>
					<div v-else class="text-sm tabular-nums text-ink-gray-8">{{ qty(l.qty) }}</div>
				</template>
			</div>
		</div>
	</section>
</template>

<script setup>
import ItemCount from "@/components/ItemCount.vue";
import { ref } from "vue";
import { money, qty } from "@/format";

const props = defineProps({ lines: Array, spec: Object, editable: Boolean, currency: String, searchItems: Function, changing: Boolean, discounts: Boolean });
const emit = defineEmits(["add", "remove", "unit"]);
const find = ref("");
const found = ref([]);
let n = 0;
let timer = null;

function lookup(now) {
	clearTimeout(timer);
	const run = async () => {
		const q = find.value.trim();
		const me = ++n;
		if (!q) return (found.value = []);
		const got = await props.searchItems(q);
		if (me !== n) return;
		if (now && got.length === 1) return add(got[0]); // a scanned barcode goes straight in
		found.value = got;
	};
	if (now) run();
	else timer = setTimeout(run, 250);
}

function add(it) {
	emit("add", it);
	find.value = "";
	found.value = [];
}

// a unit picker: the form has units, the item more than one, and the line may change its unit
// (not one from a delivery or order, nor a kept line of a placed order being changed)
function picksUnit(l) {
	return props.spec.units && (l.uoms?.length || 0) > 1 && !l.uom_locked && !(props.changing && l.name);
}
// "Box (10)": how many stock units a unit holds, beside any but the stock unit
function unitLabel(u, all) {
	const f = Number(u.factor) || 1;
	return f === 1 ? u.uom : `${u.uom} (${Number(f.toFixed(3))} ${all[0]?.uom || ""})`.replace(/ \)$/, ")");
}

// a line's amount: quantity × price, less its discount
function amount(l) {
	return (Number(l.qty) || 0) * (Number(l.rate) || 0) * (1 - (Number(l.discount) || 0) / 100);
}
const pct = (v) => Number(v).toLocaleString(undefined, { maximumFractionDigits: 2 });

function step(l, d) {
	l.qty = Math.max(Number(l.min_qty) || 0, (Number(l.qty) || 0) + d);
}
</script>
