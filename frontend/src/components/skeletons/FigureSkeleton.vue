<!-- A summary taking shape (frappe-ui Skeleton): sections of figure tiles (label, number, a
     caption line), then chart blocks, then line rows, laid out as Overview, Today's sales and
     Stock health. The tile grid takes the page's own classes so the shape matches. For a
     summary's first load. Appears after `delay` ms so a quick answer doesn't flash.
       <FigureSkeleton :sections="2" :figures="4" :charts="2" titled />   Overview
       <FigureSkeleton :figures="3" grid="grid-cols-3" :lines="5" />       Stock health -->
<template>
	<div v-if="visible" role="status" aria-busy="true" aria-live="polite" class="flex flex-col gap-6">
		<span class="sr-only">Loading…</span>
		<section v-for="s in sections" :key="s" aria-hidden="true">
			<Skeleton v-if="titled" class="mb-3 h-4 w-28 rounded-3" />
			<div class="grid gap-2 sm:gap-3" :class="grid">
				<div v-for="i in figures" :key="i" class="space-y-2 rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3" :class="i === 1 ? first : ''">
					<Skeleton class="h-3 rounded-3 opacity-70" :style="{ width: `${LABEL[(i - 1) % LABEL.length]}%` }" />
					<Skeleton class="h-6 w-24 max-w-full rounded-3" />
					<Skeleton class="h-3 rounded-3 opacity-50" :style="{ width: `${CAPTION[(i - 1) % CAPTION.length]}%` }" />
				</div>
			</div>
			<div v-if="charts" class="mt-3 grid grid-cols-1 gap-3" :class="charts > 1 ? '@3xl:grid-cols-2' : ''">
				<div v-for="i in charts" :key="i" class="flex flex-col rounded-6 border border-outline-gray-1 bg-surface-base p-4" :class="chartHeight">
					<Skeleton class="h-3.5 w-32 rounded-3" />
					<div class="mt-4 flex flex-1 items-end gap-2">
						<Skeleton v-for="(h, j) in BARS" :key="j" class="flex-1 rounded-t-3 rounded-b-none opacity-60" :style="{ height: `${h}%` }" />
					</div>
				</div>
			</div>
		</section>
		<ul v-if="lines" class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base" aria-hidden="true">
			<li v-for="i in lines" :key="i" class="flex items-center gap-3 px-4 py-3">
				<div class="min-w-0 flex-1 space-y-1.5 py-0.5">
					<Skeleton class="h-3.5 rounded-3" :style="{ width: `${TITLE[(i - 1) % TITLE.length]}%` }" />
					<Skeleton class="h-3 rounded-3 opacity-70" :style="{ width: `${META[(i - 1) % META.length]}%` }" />
				</div>
				<Skeleton class="h-3.5 w-16 shrink-0 rounded-3" />
			</li>
		</ul>
	</div>
</template>

<script setup>
import { onBeforeUnmount, ref } from "vue";
import { Skeleton } from "frappe-ui";

const props = defineProps({
	sections: { type: Number, default: 1 },
	titled: { type: Boolean, default: false },
	figures: { type: Number, default: 4 },
	grid: { type: String, default: "grid-cols-2 @4xl:grid-cols-4" },
	first: { type: String, default: "" },
	charts: { type: Number, default: 0 },
	chartHeight: { type: String, default: "h-64" },
	lines: { type: Number, default: 0 },
	delay: { type: Number, default: 150 },
});
const LABEL = [40, 52, 34, 46];
const CAPTION = [60, 44, 70, 50];
const BARS = [35, 55, 40, 70, 50, 85, 60, 45, 75, 55, 30, 65];
const TITLE = [44, 58, 36, 52, 40];
const META = [30, 42, 26, 38, 34];

const visible = ref(props.delay <= 0);
const timer = props.delay > 0 ? setTimeout(() => (visible.value = true), props.delay) : null;
onBeforeUnmount(() => clearTimeout(timer));
</script>
