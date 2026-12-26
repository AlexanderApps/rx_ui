<!-- How many items a document's lines hold, worked out on the screen (nothing stored): the
     distinct items, and the quantity in all, in its unit when every line has the same one.
     Lines with no quantity don't count; a return's (negative) quantities count as they are, without the sign. "3 items · 24 Nos", "3 items · 40 in all". -->
<template>
	<div v-if="n" class="flex items-center justify-end gap-1.5 px-0.5 text-xs text-ink-gray-5" aria-live="polite">
		<span class="lucide-package size-3.5" aria-hidden="true" />
		<span class="tabular-nums">{{ n }} {{ n === 1 ? "item" : "items" }} · {{ qty(total) }} {{ unit || "in all" }}</span>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { qty } from "@/format";

const props = defineProps({ lines: { type: Array, default: () => [] } });
const counted = computed(() => props.lines.filter((l) => l.item_code && Number(l.qty)));
const n = computed(() => new Set(counted.value.map((l) => l.item_code)).size);
const total = computed(() => counted.value.reduce((a, l) => a + Math.abs(Number(l.qty)), 0));
const unit = computed(() => {
	const units = new Set(counted.value.map((l) => l.uom || ""));
	return units.size === 1 ? [...units][0] : "";
});
</script>
