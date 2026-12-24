<!-- A page's tabs: frappe-ui's Tabs, underline variant, each with an optional count.
     tabs: [{ k, l, n?, tone? }] (tone: classes for the count, e.g. amber for work waiting).
     Drawn afresh when the tabs or their counts change: the underline is placed when the
     tabs are drawn and doesn't follow a tab that moves because one appeared before it.
     Pinned under the header while the page scrolls (StickyBar); sticky=false inside a bar
     that holds the page's filters too. On a phone a sideways swipe across the page moves to the
     next or previous tab. -->
<template>
	<StickyBar ref="bar" :off="!sticky" class="mb-3">
	<Tabs :key="shape" :model-value="modelValue" variant="underline" @update:model-value="(v) => emit('update:modelValue', v)">
		<TabList class="overflow-x-auto [scrollbar-width:none]" :aria-label="label">
			<TabTrigger v-for="t in tabs" :key="t.k" :value="t.k" :label="t.l">
				<template v-if="t.n" #suffix>
					<span class="rounded-full px-1.5 text-xs tabular-nums" :class="t.tone || 'bg-surface-gray-3 text-ink-gray-7'">{{ t.n }}</span>
				</template>
			</TabTrigger>
		</TabList>
	</Tabs>
	</StickyBar>
</template>

<script setup>
import { TabList, Tabs, TabTrigger } from "frappe-ui";
import StickyBar from "@/components/StickyBar.vue";

import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import { isMobile } from "@/screen";

const props = defineProps({ modelValue: { type: String, default: "" }, tabs: { type: Array, default: () => [] }, label: { type: String, default: "" }, sticky: { type: Boolean, default: true } });
const shape = computed(() => props.tabs.map((t) => `${t.k}:${t.n || 0}`).join("|"));
const emit = defineEmits(["update:modelValue"]);

// a phone: swipe left for the next tab, right for the one before (not on a box that scrolls
// sideways, a field, or in a dialog)
const bar = ref(null);
let area = null;
let from = null;
function start(e) {
	const t = e.target;
	from = e.touches.length === 1 && !t.closest?.('[role="dialog"], input, textarea, select, .rx-chips, .overflow-x-auto, table') ? { x: e.touches[0].clientX, y: e.touches[0].clientY, at: Date.now() } : null;
}
function end(e) {
	if (!from) return;
	const dx = e.changedTouches[0].clientX - from.x;
	const dy = e.changedTouches[0].clientY - from.y;
	const quick = Date.now() - from.at < 600;
	from = null;
	if (!quick || Math.abs(dx) < 70 || Math.abs(dy) > 40) return;
	const i = props.tabs.findIndex((t) => t.k === props.modelValue);
	const next = props.tabs[i + (dx < 0 ? 1 : -1)];
	if (i >= 0 && next) emit("update:modelValue", next.k);
}
onMounted(() => {
	if (!isMobile.value) return;
	const root = bar.value?.$el;
	area = root?.closest('[class*="max-w-"]') || root?.parentElement;
	area?.addEventListener("touchstart", start, { passive: true });
	area?.addEventListener("touchend", end, { passive: true });
});
onBeforeUnmount(() => {
	area?.removeEventListener("touchstart", start);
	area?.removeEventListener("touchend", end);
});
</script>
