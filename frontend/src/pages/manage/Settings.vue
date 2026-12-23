<!-- /settings: what the pharmacy sets for itself in Rx Setup (rx_ui.api.settings), by group
     (Till, Pricing, Stock and items, Selling, Taxes), each section collapsed and loaded only
     when opened. Search finds any option by its name or help, opening the sections that have
     it. Everything else of Rx Setup stays in the desk. Set up: the screens set once (branches,
     payment methods, insurers, generics, shelves, item names, bundles), out of the sidebar. -->
<template>
	<PageTop title="Settings" subtitle="What the pharmacy sets for itself" back="/">
		<template v-if="idx" #actions>
			<a :href="idx.desk_url"><Button variant="ghost" size="sm" icon="lucide-external-link" label="All of Rx Setup in the desk" /></a>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<label class="mb-4 flex h-10 items-center gap-2 rounded-4 border border-outline-gray-2 bg-surface-base px-3 focus-within:border-outline-gray-4">
			<span class="lucide-search size-4 shrink-0 text-ink-gray-5" />
			<input v-model="typed" type="search" class="min-w-0 flex-1 border-0 bg-transparent p-0 text-base shadow-none focus:ring-0 sm:text-sm" placeholder="Find a setting: receipt, VAT, shelf, offline…" aria-label="Find a setting" autocomplete="off" />
			<span v-if="query" class="shrink-0 text-xs text-ink-gray-5">{{ found }} {{ found === 1 ? "section" : "sections" }}</span>
		</label>

		<ScreenLinks :keys="['branches', 'payment-methods', 'insurers', 'generics', 'shelves', 'item-names', 'bundles']" label="Set up" class="mb-4" />
		<ErrorNote v-if="error" :text="error" />
		<RxLoader v-else-if="!idx" />
		<template v-else>
			<div v-if="query && !found" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">No setting matches “{{ query }}”. <a :href="idx.desk_url" class="font-medium underline">Look in Rx Setup</a></div>
			<template v-for="g in idx.groups" :key="g.label">
				<div v-show="!query || g.sections.some(match)" class="mb-5">
					<h2 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">{{ g.label }}</h2>
					<div class="space-y-2">
						<SettingsSection v-for="s in g.sections" v-show="match(s)" :key="s.key" :meta="s" :query="query" :start-open="s.key === route.query.open" @dirty="onDirty" />
					</div>
				</div>
			</template>
		</template>
	</div>
</template>

<script setup>
import { computed, reactive, ref, watch } from "vue";
import { useRoute } from "vue-router";
import { Button } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import RxLoader from "@/components/RxLoader.vue";
import ScreenLinks from "@/components/ScreenLinks.vue";
import SettingsSection from "@/components/settings/SettingsSection.vue";
import { api, errorText } from "@/api";
import { useLeaveGuard } from "@/leave";

const route = useRoute();
const idx = ref(null);
const error = ref("");
const typed = ref(typeof route.query.q === "string" ? route.query.q : "");
// matching follows the typing after a short pause: sections open (and load) on a word, not on each letter
const query = ref(typed.value);
let timer = null;
watch(typed, (v) => {
	clearTimeout(timer);
	timer = setTimeout(() => (query.value = v), v.trim().length < 3 ? 0 : 250);
});
const dirty = reactive(new Set());

const norm = (s) => (s || "").toLowerCase();
function match(s) {
	const q = norm(query.value).trim();
	if (!q) return true;
	return norm(s.label).includes(q) || norm(s.description).includes(q) || s.fields.some((f) => norm(f.label).includes(q) || norm(f.description).includes(q));
}
const found = computed(() => (idx.value ? idx.value.groups.flatMap((g) => g.sections).filter(match).length : 0));
const onDirty = (key, d) => (d ? dirty.add(key) : dirty.delete(key));
useLeaveGuard(() => dirty.size > 0);

(async () => {
	try {
		idx.value = await api("rx_ui.api.settings.index");
	} catch (e) {
		error.value = errorText(e);
	}
})();
</script>
