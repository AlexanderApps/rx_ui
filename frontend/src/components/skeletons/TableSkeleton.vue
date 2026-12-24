<!-- A table taking shape (frappe-ui Skeleton): a header row and `rows` rows of `cols` cells,
     the first column wider (the item or the name), the rest narrow and right-aligned like
     figures. For a table's first load. Appears after `delay` ms so a quick answer doesn't flash.
       <TableSkeleton :cols="6" :rows="8" /> -->
<template>
	<div v-if="visible" role="status" aria-busy="true" aria-live="polite" class="overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
		<span class="sr-only">Loading…</span>
		<div class="flex items-center gap-4 border-b border-outline-gray-1 px-4 py-2.5" aria-hidden="true">
			<Skeleton class="h-3 w-20 rounded-3 opacity-60" />
			<div class="ms-auto flex gap-4">
				<Skeleton v-for="c in cols - 1" :key="c" class="h-3 w-14 rounded-3 opacity-60" :class="c > 2 ? 'hidden sm:block' : ''" />
			</div>
		</div>
		<div v-for="i in rows" :key="i" class="flex items-center gap-4 border-b border-outline-gray-1 px-4 py-3 last:border-b-0" aria-hidden="true">
			<div class="min-w-0 flex-1 space-y-1.5">
				<Skeleton class="h-3.5 rounded-3" :style="{ width: `${NAME[(i - 1) % NAME.length]}%` }" />
				<Skeleton class="h-3 rounded-3 opacity-60" :style="{ width: `${META[(i - 1) % META.length]}%` }" />
			</div>
			<div class="flex shrink-0 gap-4">
				<Skeleton v-for="c in cols - 1" :key="c" class="h-3.5 w-14 rounded-3" :class="c > 2 ? 'hidden sm:block' : ''" />
			</div>
		</div>
	</div>
</template>

<script setup>
import { onBeforeUnmount, ref } from "vue";
import { Skeleton } from "frappe-ui";

const props = defineProps({
	cols: { type: Number, default: 5 },
	rows: { type: Number, default: 8 },
	delay: { type: Number, default: 150 },
});
const NAME = [46, 60, 38, 54, 42, 66, 50, 34];
const META = [26, 34, 22, 30, 28, 36, 24, 32];

const visible = ref(props.delay <= 0);
const timer = props.delay > 0 ? setTimeout(() => (visible.value = true), props.delay) : null;
onBeforeUnmount(() => clearTimeout(timer));
</script>
