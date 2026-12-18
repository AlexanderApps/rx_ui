<!-- Transfers: requests from other branches to send, what's arriving, what I sent. -->
<template>
	<PageTop title="Transfers" subtitle="Between branches, through transit" back="/">
		<template #actions>
			<RouterLink to="/f/material_request/new"><Button variant="subtle" size="sm" icon-left="lucide-clipboard-list">Ask a branch</Button></RouterLink>
			<RouterLink v-if="o?.can_push" to="/transfers/push"><Button variant="solid" size="sm" icon-left="lucide-send">Send stock</Button></RouterLink>
		</template>
		<template v-if="o?.can_push" #mobile>
			<RouterLink to="/transfers/push"><Button variant="ghost" size="md" icon="lucide-send" label="Send stock" /></RouterLink>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<div class="mb-3 flex rounded-4 bg-surface-gray-2 p-0.5 text-sm" role="tablist">
			<button
				v-for="t in tabs"
				:key="t.key"
				role="tab"
				:aria-selected="tab === t.key"
				class="flex flex-1 items-center justify-center gap-1.5 rounded-3 px-2 py-1.5"
				:class="tab === t.key ? 'bg-surface-base text-ink-gray-9 shadow-sm' : 'text-ink-gray-6'"
				@click="tab = t.key"
			>
				{{ t.label }}
				<span v-if="(o?.[t.key] || []).length" class="rounded-full bg-surface-gray-3 px-1.5 text-xs tabular-nums">{{ o[t.key].length }}</span>
			</button>
		</div>

		<RxLoader v-if="loading && !o" />
		<template v-else-if="o">
			<div v-if="!rows.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">
				{{ empty[tab] }}
				<div v-if="tab === 'to_send'" class="mt-2"><RouterLink to="/f/material_request/new" class="font-medium text-ink-gray-7 underline">Ask another branch for stock</RouterLink></div>
			</div>
			<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<li v-for="r in rows" :key="r.name">
					<RouterLink :to="link(r)" class="flex items-center gap-3 px-4 py-3 hover:bg-surface-gray-1">
						<div class="size-9 shrink-0 grid place-items-center rounded-4 bg-surface-gray-2">
							<span :class="[tab === 'to_send' ? 'lucide-package' : tab === 'arriving' ? 'lucide-package-open' : 'lucide-truck', 'size-4 text-ink-gray-7']" />
						</div>
						<div class="min-w-0 flex-1">
							<div class="truncate text-sm font-medium text-ink-gray-9">
								<template v-if="tab === 'to_send'">For {{ r.to_label }}</template>
								<template v-else-if="tab === 'arriving'">From {{ r.from_label }}</template>
								<template v-else>To {{ r.to_label }}</template>
							</div>
							<div class="truncate text-xs text-ink-gray-5">
								{{ r.name }} · {{ r.lines }} {{ r.lines === 1 ? "item" : "items" }}
								<template v-if="tab === 'to_send'"><span v-if="r.needed_by"> · needed {{ date(r.needed_by) }}</span> · asked by {{ r.asked_by }}</template>
								<template v-else> · sent {{ r.days === 0 ? "today" : `${r.days} d ago` }}<span v-if="r.delivery"> · {{ r.delivery }}</span></template>
							</div>
						</div>
						<Badge v-if="r.overdue" theme="red" :label="tab === 'to_send' ? 'Late' : 'Overdue'" />
						<Badge v-else-if="r.part_sent" theme="orange" label="Part sent" />
						<Badge v-else-if="tab === 'arriving' && !r.can_receive" theme="gray" label="View" />
						<span class="lucide-chevron-right size-4 text-ink-gray-4" />
					</RouterLink>
				</li>
			</ul>
			<div class="mt-3 text-right text-sm">
				<a href="/app/query-report/Goods in Transit" class="text-ink-gray-6 hover:text-ink-gray-9">Goods in Transit report in the desk →</a>
			</div>
		</template>
	</div>
</template>

<script setup>
import RxLoader from "@/components/RxLoader.vue";
import { computed, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Badge, Button } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import { api, errorText } from "@/api";
import { date } from "@/format";

const o = ref(null);
const loading = ref(false);
const error = ref("");
const route = useRoute();
const router = useRouter();
// the tab is in the address (?tab=arriving): back and links return to it
const tab = ref(["to_send", "arriving", "sent"].includes(route.query.tab) ? route.query.tab : "to_send");
watch(tab, (t) => router.replace({ query: { ...route.query, tab: t } }));
const tabs = [
	{ key: "to_send", label: "To send" },
	{ key: "arriving", label: "Arriving" },
	{ key: "sent", label: "Sent" },
];
const empty = {
	to_send: "No branch is waiting for stock from you.",
	arriving: "Nothing is on its way to your branch.",
	sent: "Nothing you sent is still on its way.",
};
const rows = computed(() => o.value?.[tab.value] || []);
const link = (r) => (tab.value === "to_send" ? `/transfers/send/${encodeURIComponent(r.name)}` : `/transfers/arrive/${encodeURIComponent(r.name)}`);

onMounted(async () => {
	loading.value = true;
	try {
		o.value = await api("rx_ui.api.transfers.overview");
		if (!route.query.tab && !o.value.to_send.length && o.value.arriving.length) tab.value = "arriving";
	} catch (e) {
		error.value = errorText(e);
	} finally {
		loading.value = false;
	}
});
</script>
