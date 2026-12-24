<!-- Links to other screens, as a row of chips: those of `keys` the person may use (boot's
     actions), in that order, each with its icon and a count when something waits there.
     Nothing when none may be used. Used for screens kept out of the sidebar
     (rx_ui.api.boot.NOT_IN_SIDEBAR): Settings → Set up, the Items list. -->
<template>
	<nav v-if="links.length" class="rx-chips flex flex-wrap items-center gap-1.5" :aria-label="label">
		<span v-if="label" class="me-1 text-xs font-medium uppercase tracking-wide text-ink-gray-5">{{ label }}</span>
		<RouterLink
			v-for="a in links"
			:key="a.key"
			:to="`/${a.key}`"
			:title="a.description"
			class="inline-flex items-center gap-1.5 rounded-full border border-outline-gray-2 bg-surface-base px-2.5 py-1 text-sm text-ink-gray-7 hover:border-outline-gray-3 hover:text-ink-gray-9"
		>
			<span :class="[icon(a.icon), 'size-4 text-ink-gray-5']" aria-hidden="true" />
			{{ a.label }}
			<span v-if="badges[a.key]" class="rounded-full bg-surface-gray-3 px-1.5 text-xs tabular-nums text-ink-gray-7">{{ badges[a.key] }}</span>
		</RouterLink>
	</nav>
</template>

<script setup>
import { computed } from "vue";
import { bootNow } from "@/boot";
import { icon } from "@/icons";

const props = defineProps({ keys: { type: Array, default: () => [] }, label: { type: String, default: "" } });
const boot = computed(() => bootNow());
const badges = computed(() => boot.value?.badges || {});
const links = computed(() => {
	const by = Object.fromEntries((boot.value?.actions || []).map((a) => [a.key, a]));
	return props.keys.map((k) => by[k]).filter(Boolean);
});
</script>
