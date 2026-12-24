<!-- A page's tabs: frappe-ui's Tabs, underline variant, each with an optional count.
     tabs: [{ k, l, n?, tone? }] (tone: classes for the count, e.g. amber for work waiting).
     Drawn afresh when the tabs or their counts change: the underline is placed when the
     tabs are drawn and doesn't follow a tab that moves because one appeared before it.
     Pinned under the header while the page scrolls (StickyBar); sticky=false inside a bar
     that holds the page's filters too. -->
<template>
	<StickyBar :off="!sticky" class="mb-3">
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

import { computed } from "vue";

const props = defineProps({ modelValue: { type: String, default: "" }, tabs: { type: Array, default: () => [] }, label: { type: String, default: "" }, sticky: { type: Boolean, default: true } });
const shape = computed(() => props.tabs.map((t) => `${t.k}:${t.n || 0}`).join("|"));
const emit = defineEmits(["update:modelValue"]);
</script>
