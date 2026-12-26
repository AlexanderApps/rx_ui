<!-- Adjust stock: adjustments waiting for a stock manager to post them (To post), and those
     posted in the last 60 days (Posted). New adjustment: correct a few items; Opening stock:
     starting quantities and costs (rx_ui.api.adjustments). -->
<template>
	<PageTop title="Adjust stock" subtitle="Correct a few items, or load opening stock" desk="/app/stock-reconciliation" back="/">
		<template #mobile>
			<RouterLink to="/adjust/new?opening=1"><Button variant="ghost" size="md" icon="lucide-package-plus" label="Opening stock" /></RouterLink>
			<RouterLink to="/adjust/new"><Button variant="ghost" size="md" icon="lucide-plus" label="New adjustment" /></RouterLink>
		</template>
		<template #actions>
			<RouterLink to="/adjust/new?opening=1"><Button variant="subtle" size="sm" icon-left="lucide-package-plus">Opening stock</Button></RouterLink>
			<RouterLink to="/adjust/new"><Button variant="solid" size="sm" icon-left="lucide-plus">New adjustment</Button></RouterLink>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<PageTabs v-model="tab" :tabs="tabs" label="Adjustments" />
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<ListSkeleton v-if="!d && !error" :rows="5" end="amount" />
		<template v-else-if="d">
			<p class="mb-2 text-xs text-ink-gray-5">
				{{ tab === "drafts" ? (d.can_post ? "Saved by staff: open one to check it and post it." : "Saved, waiting for a stock manager to post them.") : "Posted in the last 60 days." }}
			</p>
			<EmptyState v-if="!rows.length" icon="lucide-sliders-horizontal">
				{{ tab === "drafts" ? "Nothing waiting to be posted." : "Nothing posted lately." }}
				<template #actions><RouterLink to="/adjust/new"><Button variant="subtle" size="sm" icon-left="lucide-plus">New adjustment</Button></RouterLink></template>
			</EmptyState>
			<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<li v-for="r in rows" :key="r.name">
					<RouterLink :to="`/adjust/${encodeURIComponent(r.name)}`" class="flex items-center gap-3 px-4 py-3 hover:bg-surface-gray-1">
						<span class="grid size-8 shrink-0 place-items-center rounded-full bg-surface-gray-2">
							<span :class="[r.opening ? 'lucide-package-plus' : 'lucide-sliders-horizontal', 'size-4 text-ink-gray-7']" />
						</span>
						<div class="min-w-0 flex-1">
							<div class="truncate text-sm font-medium text-ink-gray-9">{{ r.reason }} · {{ r.warehouse_label }}</div>
							<div class="truncate text-xs text-ink-gray-5">{{ r.name }} · {{ r.lines }} {{ r.lines === 1 ? "line" : "lines" }} · {{ r.made_by }} · {{ date(r.on) }}</div>
						</div>
						<Badge v-if="tab === 'drafts'" theme="amber" label="To post" />
						<span v-else class="shrink-0 text-sm tabular-nums" :class="r.difference < 0 ? 'text-ink-red-7' : 'text-ink-gray-8'">{{ signed(r.difference) }}</span>
					</RouterLink>
				</li>
			</ul>
		</template>
	</div>
</template>

<script setup>
import EmptyState from "@/components/EmptyState.vue";
import { computed, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Badge, Button } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTabs from "@/components/PageTabs.vue";
import PageTop from "@/components/PageTop.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { api, errorText } from "@/api";
import { date, money } from "@/format";

const route = useRoute();
const router = useRouter();
const d = ref(null);
const error = ref("");
const tab = ref(route.query.tab === "posted" ? "posted" : "drafts");
watch(tab, (t) => router.replace({ query: { tab: t === "posted" ? "posted" : undefined } }));
const tabs = computed(() => [
	{ k: "drafts", l: "To post", n: d.value?.drafts.length },
	{ k: "posted", l: "Posted" },
]);
const rows = computed(() => (d.value ? d.value[tab.value] : []));
const signed = (v) => (v > 0 ? `+${money(v)}` : money(v || 0));

onMounted(async () => {
	try {
		d.value = await api("rx_ui.api.adjustments.adjustments");
	} catch (e) {
		error.value = errorText(e);
	}
});
</script>
