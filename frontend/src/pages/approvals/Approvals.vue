<!-- /approvals and /approvals/<po|so>/<order>. From 1280px wide: the orders waiting and
     the one chosen side by side; narrower: the list, or the order, as a page.
     ?type=po / so (Rx Home's two tiles) starts the list on that kind. -->
<template>
	<template v-if="split">
		<PageTop :desk="route.query.type === 'so' ? '/app/sales-order?docstatus=0' : '/app/purchase-order?docstatus=0'" title="Approvals" subtitle="Orders waiting for your approval" />
		<div class="flex min-h-0 flex-1">
			<div class="w-[360px] shrink-0 overflow-y-auto border-e border-outline-gray-1 bg-surface-base">
				<ApprovalList :active="name" :refresh="seen" compact />
			</div>
			<div class="min-w-0 flex-1 overflow-y-auto">
				<ApprovalOrder v-if="name" :key="kind + name" :kind="kind" :name="name" @done="next" />
				<div v-else class="grid h-full place-items-center px-6 text-center text-sm text-ink-gray-5">
					<div>
						<span class="lucide-badge-check mx-auto mb-2 block size-6 text-ink-gray-4" />
						Choose an order to see it and approve or reject it.
					</div>
				</div>
			</div>
		</div>
	</template>

	<template v-else-if="name">
		<PageTop :title="name" :crumbs="[{ label: 'Approvals', to: { name: 'approvals', query: route.query } }]" />
		<ApprovalOrder :key="kind + name" :kind="kind" :name="name" @done="next" />
	</template>

	<template v-else>
		<PageTop :desk="route.query.type === 'so' ? '/app/sales-order?docstatus=0' : '/app/purchase-order?docstatus=0'" title="Approvals" subtitle="Orders waiting for your approval" back="/" />
		<ApprovalList :refresh="seen" />
	</template>
</template>

<script setup>
import { computed, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import PageTop from "@/components/PageTop.vue";
import { refreshCounts } from "@/boot";
import { isMobile, isWide } from "@/screen";
import ApprovalList from "./ApprovalList.vue";
import ApprovalOrder from "./ApprovalOrder.vue";

const route = useRoute();
const router = useRouter();
const kind = computed(() => route.params.kind || null);
const name = computed(() => (route.params.name ? decodeURIComponent(route.params.name) : null));
const split = computed(() => isWide.value && !isMobile.value);
const seen = ref(0);

// after a decision: the list and the counts again; on a phone, back to the list
function next() {
	seen.value++;
	refreshCounts();
	if (!split.value) router.push({ name: "approvals", query: route.query });
}
</script>
