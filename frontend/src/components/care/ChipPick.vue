<!-- Pick one of a few answers by tapping (a segmented row of chips that wraps): the WeCare
     follow-up's "taking it?", symptoms, outcomes. options: strings or {value, label};
     tones: {value: "green" | "amber" | "red" | "blue"} for the chosen chip; clearable: tap the
     chosen one again to clear it. -->
<template>
	<div class="flex flex-wrap gap-1.5" role="radiogroup" :aria-label="label">
		<button
			v-for="o in opts"
			:key="o.value"
			type="button"
			role="radio"
			:aria-checked="modelValue === o.value"
			:disabled="disabled"
			class="rounded-full border px-2.5 py-1 text-sm disabled:opacity-60"
			:class="modelValue === o.value ? chosen(o.value) : 'border-outline-gray-2 bg-surface-base text-ink-gray-6 hover:bg-surface-gray-1'"
			@click="pick(o.value)"
		>{{ o.label }}</button>
	</div>
</template>

<script setup>
import { computed } from "vue";

const props = defineProps({ modelValue: { type: String, default: null }, options: { type: Array, default: () => [] }, tones: { type: Object, default: () => ({}) }, label: String, clearable: Boolean, disabled: Boolean });
const emit = defineEmits(["update:modelValue"]);
const opts = computed(() => props.options.map((o) => (typeof o === "string" ? { value: o, label: o } : o)));
const TONE = {
	green: "border-outline-green-2 bg-surface-green-2 text-ink-green-8",
	amber: "border-outline-amber-2 bg-surface-amber-2 text-ink-amber-8",
	red: "border-outline-red-2 bg-surface-red-2 text-ink-red-8",
	blue: "border-outline-blue-2 bg-surface-blue-2 text-ink-blue-8",
};
const chosen = (v) => TONE[props.tones[v]] || "border-outline-gray-5 bg-surface-gray-3 text-ink-gray-9";
function pick(v) {
	emit("update:modelValue", props.clearable && props.modelValue === v ? null : v);
}
</script>
