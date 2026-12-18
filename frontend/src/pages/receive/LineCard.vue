<template>
	<article
		class="rounded-6 border bg-surface-base p-3 transition"
		:class="off ? 'border-outline-gray-1 opacity-60' : issue ? 'border-outline-red-3' : 'border-outline-gray-1'"
	>
		<div class="flex items-start gap-3">
			<div class="min-w-0 flex-1">
				<div class="font-medium leading-snug text-ink-gray-9">{{ line.item_name }}</div>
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

		<div v-if="line.has_batch_no && !off" class="mt-3 grid grid-cols-2 gap-2">
			<label class="block">
				<span class="mb-1 block text-xs text-ink-gray-6">Batch no.<span v-if="line.create_new_batch" class="text-ink-gray-4"> (optional)</span></span>
				<input
					v-model="line.batch_no"
					class="h-9 w-full rounded-4 border bg-surface-base px-2.5 text-sm uppercase text-ink-gray-9 focus:outline-none"
					:class="line.batch_error ? 'border-outline-red-3' : 'border-outline-gray-2 focus:border-outline-gray-4'"
					autocapitalize="characters"
					autocomplete="off"
					@change="r.checkBatch(line)"
				/>
			</label>
			<label class="block">
				<span class="mb-1 block text-xs text-ink-gray-6">Expiry<span v-if="!line.has_expiry_date" class="text-ink-gray-4"> (optional)</span></span>
				<input
					v-model="line.expiry_date"
					type="date"
					:min="tomorrow"
					class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm text-ink-gray-9 focus:border-outline-gray-4 focus:outline-none"
				/>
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
			<span v-if="issue" class="text-ink-red-7">{{ issue }}</span>
			<span v-else-if="line.batch_note && line.batch_no" class="text-ink-gray-5">{{ line.batch_note }}</span>
			<span class="flex-1" />
			<button v-if="line.has_batch_no && line.po_detail && !off" class="font-medium text-ink-gray-6 hover:text-ink-gray-9" @click="r.split(line)">+ Another batch</button>
			<button v-if="r.s.direct || isCopy" class="font-medium text-ink-gray-6 hover:text-ink-red-7" @click="r.remove(line)">Remove</button>
		</div>
	</article>
</template>

<script setup>
import { computed } from "vue";
import { bootNow } from "@/boot";
import { money, qty } from "@/format";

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

function step(d) {
	props.line.qty = Math.max(0, (Number(props.line.qty) || 0) + d);
}
</script>
