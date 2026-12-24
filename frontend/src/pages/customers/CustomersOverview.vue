<!-- Beside the customer search when nobody is open (a computer): who owes the most and who was
     served last, each opening their card (rx_ui.api.customers.overview). -->
<template>
	<div class="mx-auto w-full max-w-3xl px-6 py-6">
		<p class="mb-5 flex items-center gap-2 text-sm text-ink-gray-5"><span class="lucide-search size-4" /> Find a customer by name or phone number, or open one below.</p>
		<ErrorNote v-if="error" :text="error" />
		<div v-else class="grid gap-4 lg:grid-cols-2">
			<section v-for="b in BOXES" :key="b.key" class="rounded-6 border border-outline-gray-1 bg-surface-base">
				<h3 class="flex items-center gap-2 border-b border-outline-gray-1 px-4 py-2.5 text-sm font-medium text-ink-gray-8"><span :class="[b.icon, 'size-4 text-ink-gray-5']" />{{ b.title }}</h3>
				<LinesSkeleton v-if="!o" look="rows" :rows="4" class="p-4" />
				<p v-else-if="!o[b.key].length" class="px-4 py-6 text-center text-sm text-ink-gray-5">{{ b.empty }}</p>
				<ul v-else class="divide-y divide-outline-gray-1">
					<li v-for="c in o[b.key]" :key="c.name">
						<RouterLink :to="`/customers/${encodeURIComponent(c.name)}`" class="flex items-center gap-3 px-4 py-2.5 hover:bg-surface-gray-1">
							<span class="min-w-0 flex-1 truncate text-sm text-ink-gray-9">{{ c.customer_name }}</span>
							<template v-if="b.key === 'owing'">
								<Badge v-if="c.overdue" theme="red" label="Overdue" />
								<span class="shrink-0 text-sm tabular-nums text-ink-amber-8">{{ money(c.owing, o.currency) }}</span>
							</template>
							<template v-else>
								<span class="shrink-0 text-xs text-ink-gray-5">{{ date(c.on) }}</span>
								<span class="shrink-0 text-sm tabular-nums text-ink-gray-7">{{ money(c.total, o.currency) }}</span>
							</template>
						</RouterLink>
					</li>
				</ul>
			</section>
		</div>
	</div>
</template>

<script setup>
import { onMounted, ref } from "vue";
import { Badge } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import LinesSkeleton from "@/components/skeletons/LinesSkeleton.vue";
import { api, errorText } from "@/api";
import { date, money } from "@/format";

const BOXES = [
	{ key: "owing", title: "Owing the most", icon: "lucide-hand-coins", empty: "Nobody owes anything." },
	{ key: "recent", title: "Served lately", icon: "lucide-receipt", empty: "No named customer has bought yet." },
];
const o = ref(null);
const error = ref("");
onMounted(async () => {
	try {
		o.value = await api("rx_ui.api.customers.overview");
	} catch (e) {
		error.value = errorText(e);
	}
});
</script>
