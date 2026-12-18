<!-- A date, with frappe-ui's DatePicker: shown in the site's date format (System Settings),
     the week starting on the site's first day, typeable, a calendar to pick from. The value
     stays 'YYYY-MM-DD' (null when cleared). height: match the inputs beside it.
     Always clearable: frappe-ui fills an empty, unclearable picker with today when it loses
     focus, which would put a date nobody chose on a required field (an expiry). Whether a
     date is required is checked where it's saved. -->
<template>
	<DatePicker
		class="rx-date"
		:class="`rx-date-${height}`"
		:model-value="modelValue || ''"
		:format="format"
		:week-start="weekStart"
		:min="min || undefined"
		:max="max || undefined"
		clearable
		:placeholder="placeholder || format"
		:variant="variant"
		size="md"
		:disabled="disabled"
		@update:model-value="(v) => emit('update:modelValue', v || null)"
	/>
</template>

<script setup>
import { computed } from "vue";
import { DatePicker } from "frappe-ui";
import { bootNow } from "@/boot";

defineProps({
	modelValue: { type: String, default: null },
	min: String,
	max: String,
	placeholder: String,
	disabled: Boolean,
	variant: { type: String, default: "outline" },
	height: { type: String, default: "9" }, // 8, 9 or 10: the rx inputs' heights
});
const emit = defineEmits(["update:modelValue"]);
const format = computed(() => bootNow()?.date_format || "DD-MM-YYYY");
const weekStart = computed(() => bootNow()?.week_start || "sunday");
</script>

<style>
/* the trigger as tall as the plain inputs it sits with */
.rx-date-9 input,
.rx-date-9 [data-slot="trigger"],
.rx-date-9 .h-8 {
	height: 2.25rem;
}
.rx-date-10 input,
.rx-date-10 [data-slot="trigger"],
.rx-date-10 .h-8 {
	height: 2.5rem;
}
</style>
