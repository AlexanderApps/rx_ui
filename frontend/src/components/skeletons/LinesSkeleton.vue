<!-- Settings taking shape (frappe-ui Skeleton), in one of three looks:
       form   a label over a field, `rows` times (a settings section's fields, a profile form)
       rows   a bordered list of label / value rows (a read-only record, the profile's role card)
       cards  bordered section cards, a title and a description each (a settings index, setup tabs)
     For a settings screen's first load. Appears after `delay` ms so a quick answer doesn't flash.
       <LinesSkeleton look="form" :rows="3" />
       <LinesSkeleton look="cards" :rows="5" /> -->
<template>
	<div v-if="visible" role="status" aria-busy="true" aria-live="polite">
		<span class="sr-only">Loading…</span>
		<div v-if="look === 'form'" class="space-y-3" aria-hidden="true">
			<div v-for="i in rows" :key="i" class="space-y-1.5">
				<Skeleton class="h-3 rounded-3 opacity-70" :style="{ width: `${LABEL[(i - 1) % LABEL.length]}%` }" />
				<Skeleton class="h-9 w-full rounded-4 opacity-50" />
			</div>
		</div>
		<ul v-else-if="look === 'rows'" class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1" aria-hidden="true">
			<li v-for="i in rows" :key="i" class="flex items-center gap-3 px-4 py-3">
				<Skeleton class="h-3.5 w-20 shrink-0 rounded-3 opacity-70" />
				<Skeleton class="h-3.5 rounded-3" :style="{ width: `${VALUE[(i - 1) % VALUE.length]}%` }" />
			</li>
		</ul>
		<div v-else class="space-y-2" aria-hidden="true">
			<div v-for="i in rows" :key="i" class="space-y-2 rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3">
				<Skeleton class="h-3.5 rounded-3" :style="{ width: `${TITLE[(i - 1) % TITLE.length]}%` }" />
				<Skeleton class="h-3 rounded-3 opacity-60" :style="{ width: `${VALUE[(i - 1) % VALUE.length]}%` }" />
			</div>
		</div>
	</div>
</template>

<script setup>
import { onBeforeUnmount, ref } from "vue";
import { Skeleton } from "frappe-ui";

const props = defineProps({
	look: { type: String, default: "form" },
	rows: { type: Number, default: 3 },
	delay: { type: Number, default: 150 },
});
const LABEL = [22, 30, 18, 26];
const VALUE = [46, 34, 58, 40, 52];
const TITLE = [24, 32, 20, 28, 36];

const visible = ref(props.delay <= 0);
const timer = props.delay > 0 ? setTimeout(() => (visible.value = true), props.delay) : null;
onBeforeUnmount(() => clearTimeout(timer));
</script>
