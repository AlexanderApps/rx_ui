<template>
	<!-- off (nothing received): dashed and quiet; something to fix: a red edge, marked for
	     the header's "to fix" to jump to -->
	<article
		class="rounded-6 border p-3 transition"
		:class="off ? 'border-dashed border-outline-gray-2 bg-surface-base' : issue ? 'rx-edge-red rx-tint-red border-outline-red-3' : 'border-outline-gray-1 bg-surface-base'"
		:data-rx-problem="!off && issue ? '' : undefined"
	>
		<div class="flex items-start gap-3">
			<div class="min-w-0 flex-1">
				<div class="flex items-start gap-1.5 font-semibold leading-snug" :class="off ? 'text-ink-gray-6' : 'text-ink-gray-9'">
					<span v-if="!off && issue" class="lucide-circle-alert mt-0.5 size-4 shrink-0 text-ink-red-7" role="img" aria-label="Needs fixing" />{{ line.item_name }}
				</div>
				<div class="mt-0.5 text-xs text-ink-gray-5">
					{{ line.item_code }}
					<span v-if="line.left != null"> · {{ qty(line.left) }} {{ line.uom }} left of {{ qty(line.ordered) }}</span>
					<span v-if="line.rate && !r.s.direct"> · {{ money(line.rate, currency) }}</span>
				</div>
			</div>
			<div class="flex items-center gap-1">
				<button class="size-9 grid place-items-center rounded-4 border border-outline-gray-2 text-ink-gray-7 hover:bg-surface-gray-2" aria-label="Less" @click="step(-1)">
					<span class="lucide-minus size-4" />
				</button>
				<input
					v-model.number="line.qty"
					type="number"
					inputmode="decimal"
					min="0"
					class="h-9 w-16 rounded-4 border border-outline-gray-2 bg-surface-base text-center text-sm tabular-nums text-ink-gray-9 focus:border-outline-gray-4 focus:outline-none"
					:aria-label="`Quantity of ${line.item_name}`"
				/>
				<button class="size-9 grid place-items-center rounded-4 border border-outline-gray-2 text-ink-gray-7 hover:bg-surface-gray-2" aria-label="More" @click="step(1)">
					<span class="lucide-plus size-4" />
				</button>
			</div>
		</div>

		<div v-if="line.has_batch_no && !off" class="relative mt-3 grid grid-cols-2 gap-2">
			<!-- the number on the pack, typed; or one of the item's batches not yet expired,
			     picked from the list that opens on focus, as wide as both fields (fills in its
			     expiry, still changeable) -->
			<div class="block">
				<label :for="`batch-${line.key}`" class="mb-1 block text-xs text-ink-gray-6">Batch no.<span v-if="line.create_new_batch" class="text-ink-gray-4"> (optional)</span></label>
				<div class="relative">
					<input
						:id="`batch-${line.key}`"
						v-model="line.batch_no"
						class="h-9 w-full rounded-4 border bg-surface-base ps-2.5 text-sm uppercase text-ink-gray-9 placeholder:normal-case focus:outline-none"
						:class="[line.batch_error ? 'border-outline-red-3' : 'border-outline-gray-2 focus:border-outline-gray-4', held.length ? 'pe-8' : 'pe-2.5']"
						autocapitalize="characters"
						autocomplete="off"
						role="combobox"
						:aria-expanded="open"
						:placeholder="held.length ? 'Type or pick' : ''"
						@focus="open = true"
						@blur="open = false"
						@keydown.esc="open = false"
						@change="r.checkBatch(line)"
					/>
					<button
						v-if="held.length"
						type="button"
						tabindex="-1"
						class="absolute inset-y-0 end-0 grid w-8 place-items-center text-ink-gray-5 hover:text-ink-gray-8"
						aria-label="Batches held"
						@mousedown.prevent="toggle"
					>
						<span class="lucide-chevron-down size-4" />
					</button>
				</div>
				<ul
					v-if="open && shown.length"
					class="absolute inset-x-0 top-full z-20 mt-1 max-h-60 overflow-y-auto rounded-6 border border-outline-gray-2 bg-surface-elevation-2 p-1 shadow-lg"
					role="listbox"
				>
					<li class="px-2 pb-1 pt-0.5 text-xs text-ink-gray-5">Batches held, not expired</li>
					<li
						v-for="b in shown"
						:key="b.batch_no"
						role="option"
						:aria-selected="b.batch_no === line.batch_no"
						class="flex cursor-pointer items-center gap-2 rounded-4 px-2 py-1.5 text-sm hover:bg-surface-gray-2"
						@mousedown.prevent="pick(b)"
					>
						<span class="min-w-0 flex-1 truncate font-medium tabular-nums text-ink-gray-9">{{ b.batch_no }}</span>
						<span class="shrink-0 text-xs text-ink-gray-5">{{ b.expiry_date ? `exp ${date(b.expiry_date)}` : "no expiry" }}<template v-if="b.qty"> · {{ qty(b.qty) }} held</template></span>
					</li>
				</ul>
			</div>
			<label class="block">
				<span class="mb-1 block text-xs text-ink-gray-6">Expiry<span v-if="!line.has_expiry_date" class="text-ink-gray-4"> (optional)</span></span>
				<DateField v-model="line.expiry_date" :min="tomorrow" />
			</label>
		</div>

		<div v-if="r.s.direct && !off" class="mt-2 flex items-center gap-2">
			<span class="text-xs text-ink-gray-6">Rate</span>
			<input
				v-model.number="line.rate"
				type="number"
				inputmode="decimal"
				min="0"
				step="0.01"
				class="h-8 w-28 rounded-4 border border-outline-gray-2 bg-surface-base px-2 text-sm tabular-nums focus:border-outline-gray-4 focus:outline-none"
			/>
			<span class="text-xs text-ink-gray-4">per {{ line.uom }}</span>
		</div>

		<div class="mt-2 flex min-h-5 items-center gap-3 text-xs">
			<span v-if="off" class="rounded-full bg-surface-gray-2 px-2 py-0.5 font-medium text-ink-gray-7">Not receiving</span>
			<span v-else-if="issue" class="font-medium text-ink-red-7">{{ issue }}</span>
			<span v-else-if="expiryChange" class="text-ink-amber-7">{{ expiryChange }}</span>
			<span v-else-if="line.batch_note && line.batch_no" class="text-ink-gray-5">{{ line.batch_note }}</span>
			<span class="flex-1" />
			<button v-if="line.has_batch_no && line.po_detail && !off" class="font-medium text-ink-gray-6 hover:text-ink-gray-9" @click="r.split(line)">+ Another batch</button>
			<button v-if="r.s.direct || isCopy" class="font-medium text-ink-gray-6 hover:text-ink-red-7" @click="r.remove(line)">Remove</button>
		</div>
	</article>
</template>

<script setup>
import DateField from "@/components/DateField.vue";
import { computed, ref } from "vue";
import { bootNow } from "@/boot";
import { date, money, qty } from "@/format";

const props = defineProps({ line: Object, r: Object });
const off = computed(() => !(Number(props.line.qty) > 0));
const issue = computed(() => props.r.problem(props.line));
const currency = computed(() => props.r.s.order?.currency || bootNow()?.currency);
// a second row for an order line (made with "Another batch") can be removed
const isCopy = computed(() => {
	const rows = props.r.s.lines.filter((l) => l.po_detail && l.po_detail === props.line.po_detail);
	return rows.length > 1 && rows[0] !== props.line;
});
const tomorrow = new Date(Date.now() + 864e5).toISOString().slice(0, 10);

// the item's batches held and not expired; while typing, those that match
const held = computed(() => props.line.batches || []);
const open = ref(false);
const shown = computed(() => {
	const t = String(props.line.batch_no || "").trim().toUpperCase();
	if (!t || held.value.some((b) => b.batch_no.toUpperCase() === t)) return held.value;
	return held.value.filter((b) => b.batch_no.toUpperCase().includes(t));
});
function toggle() {
	open.value = !open.value;
	if (open.value) document.getElementById(`batch-${props.line.key}`)?.focus();
}
function pick(b) {
	props.r.pickBatch(props.line, b);
	open.value = false;
}
// an existing batch given another expiry: the batch takes it when received
const expiryChange = computed(() => {
	const l = props.line;
	if (!l.batch_no || !l.batch_expiry || !l.expiry_date || l.expiry_date === l.batch_expiry) return "";
	return `Changes this batch's expiry from ${date(l.batch_expiry)}`;
});

function step(d) {
	props.line.qty = Math.max(0, (Number(props.line.qty) || 0) + d);
}
</script>
