<!-- A page's tabs: frappe-ui's Tabs, underline variant, each with an optional count.
     tabs: [{ k, l, n?, tone? }] (tone: classes for the count, e.g. amber for work waiting). -->
<template>
	<Tabs :model-value="modelValue" variant="underline" class="mb-3" @update:model-value="(v) => emit('update:modelValue', v)">
		<TabList class="overflow-x-auto [scrollbar-width:none]" :aria-label="label">
			<TabTrigger v-for="t in tabs" :key="t.k" :value="t.k" :label="t.l">
				<template v-if="t.n" #suffix>
					<span class="rounded-full px-1.5 text-xs tabular-nums" :class="t.tone || 'bg-surface-gray-3 text-ink-gray-7'">{{ t.n }}</span>
				</template>
			</TabTrigger>
		</TabList>
	</Tabs>
</template>

<script setup>
import { TabList, Tabs, TabTrigger } from "frappe-ui";

defineProps({ modelValue: { type: String, default: "" }, tabs: { type: Array, default: () => [] }, label: { type: String, default: "" } });
const emit = defineEmits(["update:modelValue"]);
</script>
