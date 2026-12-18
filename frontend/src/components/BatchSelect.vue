<!-- Choose a batch at hand: earliest expiry first, with what's left of it. -->
<template>
	<select
		:value="modelValue || ''"
		class="h-9 w-full rounded-4 border bg-surface-base px-2.5 text-sm text-ink-gray-9 focus:border-outline-gray-4 focus:outline-none"
		:class="invalid ? 'border-outline-red-3' : 'border-outline-gray-2'"
		:aria-label="label"
		@change="$emit('update:modelValue', $event.target.value || null)"
	>
		<option value="" disabled>{{ batches.length ? "Choose a batch" : "No batch in stock" }}</option>
		<option v-for="b in batches" :key="b.batch_no" :value="b.batch_no">
			{{ b.batch_no }} · {{ qty(b.qty) }} left{{ b.expiry_date ? ` · exp ${date(b.expiry_date)}` : "" }}
		</option>
	</select>
</template>

<script setup>
import { date, qty } from "@/format";

defineProps({ modelValue: [String, null], batches: { type: Array, default: () => [] }, label: String, invalid: Boolean });
defineEmits(["update:modelValue"]);
</script>
