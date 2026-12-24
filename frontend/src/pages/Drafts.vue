<!-- The person's own drafts from every screen, newest first. A simple form's draft opens
     here; a delivery saved by Receive opens in the desk. -->
<template>
	<PageTop title="Drafts" subtitle="Saved, not yet submitted" />
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<ListSkeleton v-if="loading && !rows.length" :rows="6" />
		<div v-else-if="!rows.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">
			No drafts. Everything you started is done.
		</div>
		<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
			<li v-for="r in rows" :key="r.form + r.name">
				<component
					:is="r.route ? 'RouterLink' : 'a'"
					v-bind="r.route ? { to: r.route } : { href: r.desk_url }"
					class="flex items-center gap-3 px-4 py-3 hover:bg-surface-gray-1"
				>
					<div class="min-w-0 flex-1">
						<div class="truncate text-sm font-medium text-ink-gray-9">{{ r.title }}</div>
						<div class="truncate text-xs text-ink-gray-5">{{ r.form }} · {{ r.name }} · {{ ago(r.modified) }}</div>
					</div>
					<span v-if="!r.route" class="lucide-external-link size-4 text-ink-gray-4" title="Opens in the desk" />
					<span v-else class="lucide-chevron-right size-4 text-ink-gray-4" />
				</component>
			</li>
		</ul>
	</div>
</template>

<script setup>
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { onMounted, ref } from "vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import { api, errorText } from "@/api";
import { bootNow } from "@/boot";

const rows = ref([]);
const loading = ref(false);
const error = ref("");

onMounted(async () => {
	loading.value = true;
	try {
		rows.value = await api("rx_ui.api.drafts.drafts");
		if (bootNow()) bootNow().drafts = rows.value.length;
	} catch (e) {
		error.value = errorText(e);
	} finally {
		loading.value = false;
	}
});

function ago(ts) {
	const t = new Date(ts.replace(" ", "T"));
	const m = Math.round((Date.now() - t) / 60000);
	if (Number.isNaN(m)) return ts;
	if (m < 1) return "just now";
	if (m < 60) return `${m} min ago`;
	if (m < 1440) return `${Math.round(m / 60)} h ago`;
	return t.toLocaleDateString(undefined, { day: "numeric", month: "short" });
}
</script>
