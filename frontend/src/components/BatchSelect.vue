<!-- Choose a batch at hand: earliest expiry first, with what's left of it. -->
<template>
	<Choice
		:model-value="modelValue || null"
		:options="batches.map((b) => ({ value: b.batch_no, label: `${b.batch_no} · ${qty(b.qty)} left${b.expiry_date ? ` · exp ${date(b.expiry_date)}` : ''}` }))"
		:placeholder="batches.length ? 'Choose a batch' : 'No batch in stock'"
		:label="label"
		:invalid="invalid"
		@update:model-value="(v) => $emit('update:modelValue', v || null)"
	/>
</template>

<script setup>
import Choice from "@/components/Choice.vue";
import { date, qty } from "@/format";

defineProps({ modelValue: [String, null], batches: { type: Array, default: () => [] }, label: String, invalid: Boolean });
defineEmits(["update:modelValue"]);
</script>
