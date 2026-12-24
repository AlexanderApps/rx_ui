<!-- A document or card taking shape (frappe-ui Skeleton): an optional heading (title and a meta
     line), figure tiles, a card of label / value fields, and line rows, laid out as the app's
     detail panes and cards. For a detail's first load. Appears after `delay` ms so a quick
     answer doesn't flash.
       <DetailSkeleton />                             heading, 6 fields, 3 lines
       <DetailSkeleton :fields="0" :figures="3" />    a customer's card: tiles, then lines -->
<template>
	<div v-if="visible" role="status" aria-busy="true" aria-live="polite" class="space-y-4">
		<span class="sr-only">Loading…</span>
		<div v-if="heading" class="space-y-2" aria-hidden="true">
			<Skeleton class="h-5 w-56 max-w-[70%] rounded-3" />
			<Skeleton class="h-3.5 w-80 max-w-[85%] rounded-3 opacity-70" />
		</div>
		<div v-if="figures" class="grid gap-3" :class="figures > 2 ? 'grid-cols-2 @xl:grid-cols-3' : 'grid-cols-2'" aria-hidden="true">
			<div v-for="i in figures" :key="i" class="space-y-2 rounded-6 border border-outline-gray-1 bg-surface-base p-4">
				<Skeleton class="h-3 w-16 rounded-3 opacity-70" />
				<Skeleton class="h-5 w-24 rounded-3" />
			</div>
		</div>
		<div v-if="fields" class="grid gap-x-6 gap-y-4 rounded-6 border border-outline-gray-1 bg-surface-base p-4 @xl:grid-cols-2" aria-hidden="true">
			<div v-for="i in fields" :key="i" class="space-y-1.5">
				<Skeleton class="h-3 w-20 rounded-3 opacity-70" />
				<Skeleton class="h-4 rounded-3" :style="{ width: `${VALUE[(i - 1) % VALUE.length]}%` }" />
			</div>
		</div>
		<ul v-if="lines" class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base" aria-hidden="true">
			<li v-for="i in lines" :key="i" class="flex items-center gap-3 px-4 py-3">
				<div class="min-w-0 flex-1 space-y-1.5 py-0.5">
					<Skeleton class="h-3.5 rounded-3" :style="{ width: `${TITLE[(i - 1) % TITLE.length]}%` }" />
					<Skeleton class="h-3 rounded-3 opacity-70" :style="{ width: `${META[(i - 1) % META.length]}%` }" />
				</div>
				<Skeleton class="h-3.5 w-20 shrink-0 rounded-3" />
			</li>
		</ul>
	</div>
</template>

<script setup>
import { onBeforeUnmount, ref } from "vue";
import { Skeleton } from "frappe-ui";

const props = defineProps({
	heading: { type: Boolean, default: true },
	figures: { type: Number, default: 0 },
	fields: { type: Number, default: 6 },
	lines: { type: Number, default: 3 },
	delay: { type: Number, default: 150 },
});
const VALUE = [62, 48, 70, 40, 56, 66];
const TITLE = [44, 58, 36, 52];
const META = [30, 42, 26, 38];

const visible = ref(props.delay <= 0);
const timer = props.delay > 0 ? setTimeout(() => (visible.value = true), props.delay) : null;
onBeforeUnmount(() => clearTimeout(timer));
</script>
