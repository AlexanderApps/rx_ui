<!-- "2 to fix", a red pill: pressed, it brings the first thing to fix into view (the element
     marked data-rx-problem) and puts the cursor in its first field. Nothing when count is 0. -->
<template>
	<button
		v-if="count"
		type="button"
		class="inline-flex h-6 shrink-0 items-center gap-1.5 rounded-full bg-surface-red-2 px-2.5 text-xs font-medium text-ink-red-7 hover:bg-surface-red-3"
		:title="title || 'Show the first one'"
		@click="jump"
	>
		<span class="lucide-circle-alert size-3.5" aria-hidden="true" />{{ count }} to fix
	</button>
</template>

<script setup>
defineProps({ count: { type: Number, default: 0 }, title: String });

function jump() {
	const el = document.querySelector("[data-rx-problem]");
	if (!el) return;
	el.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "center" });
	el.querySelector("input, button, [tabindex]")?.focus({ preventScroll: true });
}
</script>
