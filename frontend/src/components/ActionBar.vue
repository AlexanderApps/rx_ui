<!-- A page's main actions on a phone: a bar fixed to the bottom (the tab bar is hidden
     on these pages), with room left under the page so nothing hides behind it.
     On desktop the page puts the same actions in its header (PageTop #actions). -->
<template>
	<template v-if="isMobile">
		<div class="h-24" aria-hidden="true" />
		<Teleport to="body">
			<div class="fixed inset-x-0 bottom-0 z-20 border-t border-outline-gray-2 bg-surface-base px-3 pt-3 pb-[max(0.75rem,env(safe-area-inset-bottom))]">
				<slot />
			</div>
		</Teleport>
	</template>
</template>

<script setup>
import { isMobile } from "@/screen";
</script>
