<!-- /reports: every report this person may run (rx_ui.api.reports.catalog), by section, each
     opening /report/<key>; and RxPharm Plus's own report screens (the Overview, the Transfer
     register…). A search narrows both. -->
<template>
	<PageTop title="Reports" subtitle="Figures, charts and tables from the desk's reports" desk="/app/report" back="/" />
	<div class="@container mx-auto w-full max-w-[1100px] px-4 py-4 sm:px-5">
		<StickyBar>
			<label class="mb-4 flex h-9 items-center gap-2 rounded-4 border border-outline-gray-2 bg-surface-base px-3">
				<span class="lucide-search size-4 shrink-0 text-ink-gray-5" />
				<input v-model="txt" type="search" class="min-w-0 flex-1 border-0 bg-transparent p-0 text-sm shadow-none placeholder:text-ink-gray-4 focus:ring-0" placeholder="Find a report" aria-label="Find a report" />
			</label>
		</StickyBar>
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<ListSkeleton v-if="!c && !error" :rows="6" />
		<template v-else-if="c">
			<section v-if="screens.length" class="mb-6">
				<h2 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Screens</h2>
				<div class="grid gap-2 @xl:grid-cols-2 @4xl:grid-cols-3">
					<RouterLink v-for="s in screens" :key="s.key" :to="`/${s.key}`" class="flex items-start gap-3 rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3 hover:bg-surface-gray-1">
						<span :class="ICONS[s.icon] || 'lucide-layout-dashboard'" class="mt-0.5 size-4 shrink-0 text-ink-gray-5" />
						<span class="min-w-0">
							<span class="block text-sm font-medium text-ink-gray-9">{{ s.label }}</span>
							<span class="block text-xs text-ink-gray-5">{{ s.description }}</span>
						</span>
					</RouterLink>
				</div>
			</section>
			<section v-for="s in sections" :key="s.label" class="mb-6">
				<h2 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">{{ s.label }}</h2>
				<div class="grid gap-2 @xl:grid-cols-2 @4xl:grid-cols-3">
					<RouterLink v-for="r in s.reports" :key="r.key" :to="`/report/${r.key}`" class="flex items-start gap-3 rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3 hover:bg-surface-gray-1">
						<span class="lucide-chart-column mt-0.5 size-4 shrink-0 text-ink-gray-5" />
						<span class="min-w-0">
							<span class="block text-sm font-medium text-ink-gray-9">{{ r.label }}</span>
							<span class="block text-xs text-ink-gray-5">{{ r.description }}</span>
						</span>
					</RouterLink>
				</div>
			</section>
			<div v-if="!screens.length && !sections.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">{{ txt ? "No report matches." : "No reports for you yet." }}</div>
		</template>
	</div>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import StickyBar from "@/components/StickyBar.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { api, errorText } from "@/api";
import { ICONS } from "@/icons";

const c = ref(null);
const txt = ref("");
const error = ref("");
onMounted(async () => {
	try {
		c.value = await api("rx_ui.api.reports.catalog");
	} catch (e) {
		error.value = errorText(e);
	}
});
const hit = (r) => !txt.value.trim() || `${r.label} ${r.description}`.toLowerCase().includes(txt.value.trim().toLowerCase());
const screens = computed(() => (c.value?.screens || []).filter(hit));
const sections = computed(() => (c.value?.sections || []).map((s) => ({ ...s, reports: s.reports.filter(hit) })).filter((s) => s.reports.length));
</script>
