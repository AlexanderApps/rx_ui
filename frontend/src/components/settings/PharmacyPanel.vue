<!-- Settings → the pharmacy's own options (rx_ui.api.settings), one group per tab, or every
     group with a search ("All settings"): each section collapsed and loaded when opened. -->
<template>
	<SettingsHeader>
		<div class="flex items-start justify-between gap-3 pb-4" :class="{ 'pb-0': !group }">
			<div class="min-w-0">
				<h2 class="text-lg font-semibold text-ink-gray-8">{{ group ? (group.advanced ? "Platform" : group.label) : "All settings" }}</h2>
				<p class="mt-1 text-base text-ink-gray-6">{{ group ? (group.advanced ? "How the system is built: for the RxPharm administrator. Most of it reaches the system at the next Preview & Apply." : group.description || "What the pharmacy sets for itself") : "Find any option by its name or its help" }}</p>
			</div>
			<a :href="group?.desk_url || idx.desk_url" class="inline-flex shrink-0 items-center gap-1 text-sm text-ink-gray-6 hover:text-ink-gray-9">{{ group?.desk_label || "Rx Setup in the desk" }} <span class="lucide-external-link size-3.5" /></a>
		</div>
		<label v-if="!group" class="mb-4 mt-3 flex h-9 items-center gap-2 rounded-4 border border-outline-gray-2 bg-surface-base px-3 focus-within:border-outline-gray-4">
			<span class="lucide-search size-4 shrink-0 text-ink-gray-5" />
			<input v-model="typed" type="search" class="min-w-0 flex-1 border-0 bg-transparent p-0 text-sm shadow-none focus:ring-0" placeholder="Find a setting: receipt, VAT, shelf, offline…" aria-label="Find a setting" autocomplete="off" />
			<span v-if="query" class="shrink-0 text-xs text-ink-gray-5">{{ found }} {{ found === 1 ? "section" : "sections" }}</span>
		</label>
	</SettingsHeader>
	<SettingsBody>
		<div v-if="query && !found" class="rounded-6 border border-outline-gray-1 px-4 py-8 text-center text-sm text-ink-gray-5">No setting matches “{{ query }}”. <a :href="idx.desk_url" class="font-medium underline">Look in Rx Setup</a></div>
		<template v-for="g in groups" :key="g.label">
			<div v-show="!query || g.sections.some(match)" class="mb-5">
				<h3 v-if="!group" class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">{{ g.advanced ? "Platform (advanced)" : g.label }}</h3>
				<div class="space-y-2">
					<SettingsSection v-for="s in g.sections" v-show="match(s)" :key="s.key" :meta="s" :query="query" :start-open="s.key === section" @dirty="(k, d) => emit('dirty', k, d)" />
				</div>
			</div>
		</template>
	</SettingsBody>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { SettingsBody, SettingsHeader } from "frappe-ui";
import SettingsSection from "@/components/settings/SettingsSection.vue";

const props = defineProps({ idx: Object, group: Object, section: String });
const emit = defineEmits(["dirty"]);
const groups = computed(() => (props.group ? [props.group] : props.idx.groups));
const typed = ref("");
// matching follows the typing after a short pause: sections open (and load) on a word, not on each letter
const query = ref("");
let timer = null;
watch(typed, (v) => {
	clearTimeout(timer);
	timer = setTimeout(() => (query.value = v), v.trim().length < 3 ? 0 : 250);
});
const norm = (s) => (s || "").toLowerCase();
function match(s) {
	const q = norm(query.value).trim();
	if (!q) return true;
	return norm(s.label).includes(q) || norm(s.description).includes(q) || s.fields.some((f) => norm(f.label).includes(q) || norm(f.description).includes(q)) || (s.in_desk || []).some((d) => norm(d.label).includes(q));
}
const found = computed(() => groups.value.flatMap((g) => g.sections).filter(match).length);
</script>
