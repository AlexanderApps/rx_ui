<!-- A list taking shape: frappe-ui Skeleton rows laid out as the app's list rows (an optional
     avatar / icon circle, a title and a meta line, an optional badge or amount on the right),
     in the same bordered card. For a list's first load; a list already shown keeps RxLoader's
     cover while it refreshes. Appears after `delay` ms so a quick answer doesn't flash.
       <ListSkeleton />                         title + meta, a badge on the right
       <ListSkeleton avatar end="amount" />    a circle first, an amount on the right -->
<template>
	<div v-if="visible" role="status" aria-busy="true" aria-live="polite">
		<span class="sr-only">Loading…</span>
		<ul class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base" aria-hidden="true">
			<li v-for="i in rows" :key="i" class="flex items-center gap-3 px-4" :class="dense ? 'py-2.5' : 'py-3'">
				<Skeleton v-if="avatar" class="size-8 shrink-0 rounded-full" />
				<div class="min-w-0 flex-1 space-y-1.5 py-0.5">
					<Skeleton class="h-3.5 rounded-3" :style="{ width: `${TITLE[(i - 1) % TITLE.length]}%` }" />
					<Skeleton class="h-3 rounded-3 opacity-70" :style="{ width: `${META[(i - 1) % META.length]}%` }" />
				</div>
				<Skeleton v-if="end === 'badge'" class="h-5 w-16 shrink-0 rounded-full" />
				<Skeleton v-else-if="end === 'amount'" class="h-3.5 w-20 shrink-0 rounded-3" />
			</li>
		</ul>
	</div>
</template>

<script setup>
import { onBeforeUnmount, ref } from "vue";
import { Skeleton } from "frappe-ui";

const props = defineProps({
	rows: { type: Number, default: 7 },
	avatar: Boolean,
	end: { type: String, default: "badge" }, // badge | amount | none
	dense: Boolean, // the tighter rows (py-2.5) of lists with an avatar
	delay: { type: Number, default: 150 },
});
// widths that read as real titles and meta lines (not all the same)
const TITLE = [46, 62, 38, 55, 70, 42, 58, 50];
const META = [34, 48, 28, 40, 52, 30, 44, 36];

const visible = ref(props.delay <= 0);
const timer = props.delay > 0 ? setTimeout(() => (visible.value = true), props.delay) : null;
onBeforeUnmount(() => clearTimeout(timer));
</script>
