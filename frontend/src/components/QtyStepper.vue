<template>
	<div class="flex items-center gap-1">
		<button class="size-8 grid place-items-center rounded-4 border border-outline-gray-2 text-ink-gray-7 hover:bg-surface-gray-2" aria-label="Less" @click="set((Number(modelValue) || 0) - 1)">
			<span class="lucide-minus size-4" />
		</button>
		<input
			:value="modelValue"
			type="number"
			inputmode="decimal"
			min="0"
			class="h-8 w-16 rounded-4 border border-outline-gray-2 bg-surface-base px-1 text-center text-sm tabular-nums focus:border-outline-gray-4 focus:outline-none"
			:aria-label="label"
			@input="set($event.target.value === '' ? 0 : Number($event.target.value))"
		/>
		<button class="size-8 grid place-items-center rounded-4 border border-outline-gray-2 text-ink-gray-7 hover:bg-surface-gray-2" aria-label="More" @click="set((Number(modelValue) || 0) + 1)">
			<span class="lucide-plus size-4" />
		</button>
	</div>
</template>

<script setup>
const props = defineProps({ modelValue: [Number, String], label: String, max: Number });
const emit = defineEmits(["update:modelValue"]);
function set(v) {
	let n = Math.max(0, Number(v) || 0);
	if (props.max != null && n > props.max) n = props.max;
	emit("update:modelValue", n);
}
</script>
