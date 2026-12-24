<!-- /bundles: product bundles (rx_ui.api.bundles), items sold together as one: each with how
     many items it holds and its price. New bundle opens the form. -->
<template>
	<PageTop title="Product bundles" subtitle="Items sold together as one" back="/">
		<template #actions>
			<RouterLink to="/bundles/new"><Button variant="solid" size="sm" icon-left="lucide-plus">New bundle</Button></RouterLink>
		</template>
		<template #mobile>
			<RouterLink to="/bundles/new"><Button variant="ghost" size="md" icon="lucide-plus" label="New bundle" /></RouterLink>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" />
		<ListSkeleton v-else-if="!data" class="mt-2" end="amount" />
		<div v-else-if="!data.rows.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-10 text-center">
			<span class="lucide-boxes mx-auto mb-3 block size-8 text-ink-gray-4" />
			<div class="text-base font-medium text-ink-gray-9">No bundles yet</div>
			<p class="mt-1 text-sm text-ink-gray-5">A starter kit, a malaria pack: sold as one item, its parts leave stock with the sale.</p>
			<RouterLink to="/bundles/new" class="mt-4 inline-block"><Button variant="solid" size="md" icon-left="lucide-plus">New bundle</Button></RouterLink>
		</div>
		<template v-else>
			<ul class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<li v-for="r in data.rows" :key="r.name">
					<RouterLink :to="`/bundles/${encodeURIComponent(r.name)}`" class="flex items-center gap-3 px-4 py-2.5 hover:bg-surface-gray-1">
						<span class="lucide-boxes size-4 shrink-0 text-ink-gray-5" />
						<div class="min-w-0 flex-1">
							<div class="truncate text-sm text-ink-gray-9">{{ r.item_name }}</div>
							<div class="truncate text-xs text-ink-gray-5">{{ [r.new_item_code, `${r.components} ${r.components === 1 ? "item" : "items"}`, r.description].filter(Boolean).join(" · ") }}</div>
						</div>
						<Badge v-if="r.disabled" theme="gray" label="Off" />
						<span class="text-sm tabular-nums" :class="r.price ? 'text-ink-gray-9' : 'text-ink-gray-5'">{{ r.price ? money(r.price, data.currency) : "No price" }}</span>
						<span class="lucide-chevron-right size-4 shrink-0 text-ink-gray-4" />
					</RouterLink>
				</li>
			</ul>
			<a :href="data.desk_list_url" class="mt-4 inline-flex items-center gap-1.5 text-sm text-ink-gray-6 hover:text-ink-gray-9"><span class="lucide-external-link size-4" />Bundles in the desk</a>
		</template>
	</div>
</template>

<script setup>
import { ref } from "vue";
import { Badge, Button } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { api, errorText } from "@/api";
import { money } from "@/format";

const data = ref(null);
const error = ref("");
(async () => {
	try {
		data.value = await api("rx_ui.api.bundles.listing");
	} catch (e) {
		error.value = errorText(e);
	}
})();
</script>
