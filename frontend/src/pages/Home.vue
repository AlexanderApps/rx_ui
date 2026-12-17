<template>
	<AppShell>
		<div class="mb-5">
			<div class="text-lg font-semibold text-ink-gray-9">{{ greeting }}</div>
			<div class="text-sm text-ink-gray-5">{{ b?.company }}</div>
		</div>
		<div v-if="!b" class="text-sm text-ink-gray-5">Loading…</div>
		<div v-else-if="!b.actions.length" class="rounded-6 border border-outline-gray-2 bg-surface-base p-5 text-sm text-ink-gray-6">
			Nothing here for you yet. Use the desk for now.
		</div>
		<section v-for="g in groups" :key="g.section" class="mb-6">
			<h2 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">{{ g.section }}</h2>
			<div class="grid gap-3 sm:grid-cols-2">
				<RouterLink
					v-for="a in g.actions"
					:key="a.key"
					:to="'/' + a.key"
					class="group flex items-center gap-4 rounded-6 border border-outline-gray-2 bg-surface-base p-4 transition hover:border-outline-gray-4 hover:shadow-sm"
				>
					<div class="size-11 shrink-0 grid place-items-center rounded-4 bg-surface-gray-2 group-hover:bg-surface-gray-3">
						<span :class="[icons[a.icon] || icons.default, 'size-5 text-ink-gray-7']" />
					</div>
					<div class="min-w-0">
						<div class="font-medium text-ink-gray-9">{{ a.label }}</div>
						<div class="text-sm text-ink-gray-5">{{ a.description }}</div>
					</div>
				</RouterLink>
			</div>
		</section>
	</AppShell>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import AppShell from "@/components/AppShell.vue";
import { boot } from "@/boot";

// class icons must be written out in full for Tailwind to keep them
const icons = {
	truck: "lucide-truck",
	"clipboard-list": "lucide-clipboard-list",
	receipt: "lucide-receipt",
	wallet: "lucide-wallet",
	default: "lucide-square",
};
const ORDER = ["Sell", "Buy", "Stock", "Items", "Accounts"];
const b = ref(null);
onMounted(async () => (b.value = await boot()));
const groups = computed(() => {
	const by = {};
	for (const a of b.value?.actions || []) (by[a.section || "Other"] ||= []).push(a);
	return Object.keys(by)
		.sort((x, y) => (ORDER.indexOf(x) + 1 || 99) - (ORDER.indexOf(y) + 1 || 99))
		.map((section) => ({ section, actions: by[section] }));
});
const greeting = computed(() => {
	const h = new Date().getHours();
	const part = h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening";
	const first = (b.value?.full_name || "").split(" ")[0];
	return first ? `${part}, ${first}` : part;
});
</script>
