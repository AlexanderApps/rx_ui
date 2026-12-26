<!-- A field's value, read only. -->
<template>
	<div v-if="text" :class="{ 'sm:col-span-2': field.type === 'text' }">
		<div class="text-xs text-ink-gray-5">{{ field.label }}</div>
		<div class="whitespace-pre-line text-sm font-medium text-ink-gray-9">{{ text }}</div>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { date, money } from "@/format";

const props = defineProps({ field: Object, value: null, display: String, currency: String });
const text = computed(() => {
	const v = props.value;
	if (v == null || v === "") return "";
	switch (props.field.type) {
		case "select":
			return props.field.options?.find((o) => o.value === v)?.label || v;
		case "date":
			return date(v);
		case "currency":
			return money(v, props.currency);
		case "check":
			return v ? "Yes" : "No";
		case "link":
			return props.display || v;
		default:
			return String(v);
	}
});
</script>
