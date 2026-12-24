<!-- System Managers only: apps out of step with this Rx UI (boot.compat from rx_ui.compat), e.g.
     rx_ui updated without rx_stock. The same check stops bench migrate; this bar covers code
     updated without a migrate. Close hides it for this tab's session. -->
<template>
	<div v-if="lines.length" role="alert" class="fixed inset-x-0 top-0 z-50 flex justify-center px-4 pt-2">
		<div class="flex max-w-2xl items-start gap-3 rounded-6 border border-outline-amber-2 bg-surface-amber-1 py-2 pe-2 ps-3 text-sm text-ink-amber-8 shadow-lg">
			<span class="lucide-triangle-alert mt-0.5 size-4 shrink-0" />
			<div class="min-w-0">
				<p class="font-medium">RxPharm Plus and its apps are out of step</p>
				<p v-for="l in lines" :key="l" class="text-xs">{{ l }}</p>
			</div>
			<button type="button" class="rounded p-1 hover:bg-surface-amber-2" aria-label="Close" @click="close">
				<span class="lucide-x size-4" />
			</button>
		</div>
	</div>
</template>

<script setup>
import { ref } from "vue";
import { bootNow } from "@/boot";

const KEY = "rx-compat-closed";
const all = bootNow()?.compat || [];
const sig = all.join("|");
let closed = "";
try {
	closed = sessionStorage.getItem(KEY) || "";
} catch {
	/* storage blocked: the bar shows until closed */
}
const lines = ref(sig && closed !== sig ? all : []);

function close() {
	lines.value = [];
	try {
		sessionStorage.setItem(KEY, sig);
	} catch {
		/* ignore */
	}
}
</script>
