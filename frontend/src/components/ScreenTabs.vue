<!-- Two or more screens shown as one, with tabs between them (each tab opens its screen's
     route). Only the screens the person may use; nothing when that's one. tabs: [{ key, l }]
     (key: the action, also its route). Counts from boot's badges (a hidden screen's own). -->
<template>
	<PageTabs v-if="shown.length > 1" :model-value="current" :tabs="shown" :label="label" @update:model-value="go" />
</template>

<script setup>
import { computed } from "vue";
import { useRouter } from "vue-router";
import PageTabs from "@/components/PageTabs.vue";
import { bootNow } from "@/boot";

const props = defineProps({ tabs: { type: Array, default: () => [] }, current: { type: String, default: "" }, label: { type: String, default: "" } });
const router = useRouter();
const boot = computed(() => bootNow());
const shown = computed(() => {
	const have = new Set((boot.value?.actions || []).map((a) => a.key));
	const own = (k) => {
		// the host's count includes the hidden screen's: show each tab its own
		const b = boot.value?.badges || {};
		const hosted = props.tabs.filter((t) => t.key !== k).reduce((n, t) => n + (b[t.key] || 0), 0);
		return Math.max((b[k] || 0) - (props.tabs[0]?.key === k ? hosted : 0), 0);
	};
	return props.tabs.filter((t) => have.has(t.key)).map((t) => ({ k: t.key, l: t.l, n: own(t.key) || undefined, tone: "bg-surface-amber-2 text-ink-amber-8" }));
});
const go = (k) => k !== props.current && router.push(`/${k}`);
</script>
