<!-- "RxPharm was updated": like the desk's Version Updated notice. The page notes the build it
     was loaded with (boot.build: the built page and the apps' versions) and checks it when the
     tab comes back into view and every 10 minutes (rx_ui.api.boot.version: no database).
     When it changed, a bar offers Refresh; Later hides it until the next change. -->
<template>
	<div v-if="show" role="status" class="fixed inset-x-0 z-50 flex justify-center px-4" :class="mobile ? 'bottom-20' : 'bottom-5'">
		<div class="flex items-center gap-3 rounded-full bg-surface-gray-9 py-1.5 pe-1.5 ps-4 text-sm text-ink-gray-1 shadow-xl">
			<span class="lucide-sparkles size-4 shrink-0" />
			<span>RxPharm Plus has been updated.</span>
			<button type="button" class="rounded-full bg-surface-base px-3 py-1 text-sm font-medium text-ink-gray-9 hover:bg-surface-gray-2" @click="refresh">Refresh</button>
			<button type="button" class="rounded-full px-2 py-1 text-xs text-ink-gray-4 hover:text-ink-gray-1" @click="later">Later</button>
		</div>
	</div>
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref } from "vue";
import { api } from "@/api";
import { bootNow } from "@/boot";

defineProps({ mobile: Boolean });
const EVERY = 10 * 60 * 1000;
const AT_MOST = 60 * 1000; // coming back into view: not more than once a minute
const loaded = bootNow()?.build || null;
const show = ref(false);
let seen = loaded;
let last = 0;
let timer = null;

async function check() {
	if (!loaded || Date.now() - last < AT_MOST) return;
	last = Date.now();
	try {
		const r = await api("rx_ui.api.boot.version");
		if (r?.build && r.build !== loaded && r.build !== seen) show.value = true;
	} catch {
		/* offline or signed out: the next check tries again */
	}
}

function refresh() {
	window.location.reload();
}

function later() {
	show.value = false;
	last = Date.now();
	api("rx_ui.api.boot.version").then((r) => (seen = r?.build || seen)).catch(() => {});
}

const onVisible = () => document.visibilityState === "visible" && check();

onMounted(() => {
	timer = setInterval(check, EVERY);
	document.addEventListener("visibilitychange", onVisible);
	window.addEventListener("focus", onVisible);
});
onBeforeUnmount(() => {
	clearInterval(timer);
	document.removeEventListener("visibilitychange", onVisible);
	window.removeEventListener("focus", onVisible);
});
</script>
