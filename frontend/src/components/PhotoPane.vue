<!-- A photo docked beside a list (RxPharmily's MediScope requests, as on the POS): on a wide
     screen it sits on the right and stays in view as the list scrolls; on a phone it covers
     the list. A title and a line under it, the photo fitted in, open it in a new tab, close
     (or Esc). The page shows another photo by changing `photo`; null closes it.
       <PhotoPane :photo="{ src, title, sub }" @close="photo = null" /> -->
<template>
	<aside
		v-if="photo"
		class="fixed inset-0 z-40 flex flex-col bg-surface-base lg:sticky lg:inset-auto lg:top-3 lg:z-auto lg:h-[calc(100vh-6.5rem)] lg:w-[42%] lg:shrink-0 lg:rounded-6 lg:border lg:border-outline-gray-1"
		role="dialog"
		:aria-label="`Photo: ${photo.title}`"
	>
		<header class="flex items-center gap-2 border-b border-outline-gray-1 px-4 py-3">
			<div class="min-w-0 flex-1">
				<div class="truncate text-sm font-semibold text-ink-gray-9">{{ photo.title }}</div>
				<div v-if="photo.sub" class="truncate text-xs text-ink-gray-5">{{ photo.sub }}</div>
			</div>
			<a :href="photo.src" target="_blank" rel="noopener"><Button variant="ghost" size="sm" icon="lucide-external-link" label="Open in a new tab" /></a>
			<Button ref="closer" variant="ghost" size="sm" icon="lucide-x" label="Close the photo" @click="emit('close')" />
		</header>
		<div class="flex min-h-0 flex-1 items-center justify-center overflow-auto p-4 sm:p-6">
			<img :src="photo.src" alt="" class="max-h-full max-w-full rounded-6 object-contain" />
		</div>
	</aside>
</template>

<script setup>
import { onBeforeUnmount, onMounted } from "vue";
import { Button } from "frappe-ui";

defineProps({ photo: { type: Object, default: null } });
const emit = defineEmits(["close"]);

function onKey(e) {
	if (e.key === "Escape") emit("close");
}
onMounted(() => window.addEventListener("keydown", onKey));
onBeforeUnmount(() => window.removeEventListener("keydown", onKey));
</script>
