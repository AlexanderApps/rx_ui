<template>
	<AppShell>
		<div class="mb-5">
			<div class="text-lg font-semibold text-ink-gray-9">{{ greeting }}</div>
			<div class="text-sm text-ink-gray-5">{{ b?.company }}</div>
		</div>
		<div v-if="!b" class="text-ink-gray-5 text-sm">Loading…</div>
		<div v-else-if="!b.actions.length" class="rounded-6 border border-outline-gray-2 bg-surface-base p-5 text-sm text-ink-gray-6">
			Nothing here for you yet. Use the desk for now.
		</div>
		<div class="grid gap-3 sm:grid-cols-2">
			<RouterLink
				v-for="a in b?.actions || []"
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
	</AppShell>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import AppShell from "@/components/AppShell.vue";
import { boot } from "@/boot";

// class icons must be written out in full for Tailwind to keep them
const icons = { truck: "lucide-truck", default: "lucide-square" };
const b = ref(null);
onMounted(async () => (b.value = await boot()));
const greeting = computed(() => {
	const h = new Date().getHours();
	const part = h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening";
	const first = (b.value?.full_name || "").split(" ")[0];
	return first ? `${part}, ${first}` : part;
});
</script>
