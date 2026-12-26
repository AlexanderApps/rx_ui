<!-- A list with nothing in it: a quiet icon, what that means (the default slot, or text), an
     optional hint under it, and the next thing to do (the actions slot: a button or link),
     where there is one. compact: less padding, for a panel or a card's inside. -->
<template>
	<div class="rounded-6 border border-outline-gray-1 bg-surface-base text-center" :class="compact ? 'px-4 py-6' : 'px-4 py-10'">
		<div class="mx-auto grid place-items-center rounded-full bg-surface-gray-2" :class="compact ? 'mb-2 size-9' : 'mb-3 size-11'">
			<span :class="[icon, compact ? 'size-4' : 'size-5']" class="text-ink-gray-5" aria-hidden="true" />
		</div>
		<div class="mx-auto max-w-md text-sm font-medium text-ink-gray-8"><slot>{{ text }}</slot></div>
		<div v-if="hint" class="mx-auto mt-1 max-w-sm text-xs text-ink-gray-5">{{ hint }}</div>
		<div v-if="$slots.actions" class="mt-4 flex flex-wrap justify-center gap-2"><slot name="actions" /></div>
	</div>
</template>

<script setup>
defineProps({ icon: { type: String, default: "lucide-inbox" }, text: String, hint: String, compact: Boolean });
</script>
