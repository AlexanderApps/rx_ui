<template>
	<div role="alert" class="flex gap-2 rounded-4 border border-outline-red-1 bg-surface-red-2 px-3 py-2.5 text-sm text-ink-red-7">
		<span class="lucide-circle-alert size-4 mt-0.5 shrink-0" />
		<span>{{ text }}</span>
	</div>
</template>

<script setup>
defineProps({ text: String });
</script>
