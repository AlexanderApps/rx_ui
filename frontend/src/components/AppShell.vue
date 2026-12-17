<!-- The frame of every screen: a slim bar (back, title, desk link) and the page. -->
<template>
	<div class="min-h-dvh flex flex-col">
		<header class="sticky top-0 z-10 bg-surface-base/95 backdrop-blur border-b border-outline-gray-2">
			<div class="mx-auto max-w-3xl h-14 px-3 flex items-center gap-2">
				<button
					v-if="back"
					class="size-9 -ml-1 grid place-items-center rounded-4 hover:bg-surface-gray-2"
					:aria-label="'Back'"
					@click="$emit('back')"
				>
					<span class="lucide-arrow-left size-5 text-ink-gray-7" />
				</button>
				<RouterLink v-else to="/" class="font-semibold text-ink-gray-9 tracking-tight">RxPharm</RouterLink>
				<div class="min-w-0 flex-1">
					<div v-if="title" class="truncate font-medium text-ink-gray-9">{{ title }}</div>
					<div v-if="subtitle" class="truncate text-xs text-ink-gray-5">{{ subtitle }}</div>
				</div>
				<slot name="actions" />
				<a
					v-if="desk"
					:href="desk"
					class="text-sm text-ink-gray-6 hover:text-ink-gray-9 px-2 py-1 rounded-md hover:bg-surface-gray-2"
				>Desk</a>
			</div>
		</header>
		<main class="mx-auto w-full max-w-3xl flex-1 px-3 py-4 pb-32">
			<slot />
		</main>
		<div v-if="$slots.footer" class="fixed inset-x-0 bottom-0 z-10 bg-surface-base border-t border-outline-gray-2 pb-[env(safe-area-inset-bottom)]">
			<div class="mx-auto max-w-3xl px-3 py-3">
				<slot name="footer" />
			</div>
		</div>
	</div>
</template>

<script setup>
import { bootNow } from "@/boot";

defineProps({ title: String, subtitle: String, back: Boolean });
defineEmits(["back"]);
const desk = bootNow()?.home || "/app";
</script>
