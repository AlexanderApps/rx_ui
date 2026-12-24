<!-- Stock counts open for counting (rx_stock): pick one to count. Managers start and close
     counts in the desk. -->
<template>
	<PageTop title="Stock count" subtitle="Counts open for counting" back="/" />
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<ListSkeleton v-if="loading" class="mt-2" />
		<div v-else-if="!rows.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">
			No count is open. A manager starts one in the desk.
			<div class="mt-2"><a href="/app/rx-stock-count-session/new" class="font-medium text-ink-gray-7 underline">Start a count in the desk</a></div>
		</div>
		<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
			<li v-for="r in rows" :key="r.name">
				<RouterLink :to="`/count/${encodeURIComponent(r.name)}`" class="flex items-center gap-3 px-4 py-3 hover:bg-surface-gray-1">
					<div class="size-9 shrink-0 grid place-items-center rounded-4 bg-surface-gray-2"><span class="lucide-clipboard-check size-4 text-ink-gray-7" /></div>
					<div class="min-w-0 flex-1">
						<div class="truncate text-sm font-medium text-ink-gray-9">{{ r.title || r.name }}</div>
						<div class="truncate text-xs text-ink-gray-5">{{ r.warehouse }} · {{ r.count_type }}<span v-if="r.blind"> · blind</span> · {{ date(r.posting_date) }}</div>
					</div>
					<Badge v-if="r.pending_count" theme="amber" :label="`${r.pending_count} to count`" />
					<span class="lucide-chevron-right size-4 text-ink-gray-4" />
				</RouterLink>
			</li>
		</ul>
	</div>
</template>

<script setup>
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { onMounted, ref } from "vue";
import { Badge } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import { api, errorText } from "@/api";
import { date } from "@/format";

const rows = ref([]);
const loading = ref(true);
const error = ref("");
onMounted(async () => {
	try {
		rows.value = await api("rx_stock.ui_api.open_sessions");
	} catch (e) {
		error.value = errorText(e);
	} finally {
		loading.value = false;
	}
});
</script>
