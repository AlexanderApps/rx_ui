<!-- Mobile frame (under 768px): a pinned header, the page, and the tab bar on the
     top-level pages. Lists and documents hide the tab bar.
       Home · Scan (if they may look items up) · + (start something: pinned actions)
       · To do (work waiting, with its count; drafts are in it) · Me -->
<template>
	<MobileShell>
		<RouterView :key="viewKey" />
		<template #nav>
			<MobileNav v-if="route.meta.tab">
				<MobileNavItem label="Home" :icon="ICONS.house" :route="{ name: 'home' }" />
				<MobileNavItem v-if="canScan" label="Scan" :icon="ICONS.scan" :route="{ name: 'lookup' }" />
				<MobileNavItem label="Start" @click="sheet = true">
					<span class="size-9 -my-1.5 grid place-items-center rounded-full bg-surface-gray-9 text-ink-white shadow-sm" aria-hidden="true">
						<span class="lucide-plus size-5" />
					</span>
				</MobileNavItem>
				<MobileNavItem label="To do" :route="{ name: 'todo' }" :active="route.name === 'todo' || route.name === 'drafts'">
					<template #default="{ active }">
						<span class="relative">
							<span class="lucide-list-todo size-6" :class="active ? 'text-ink-gray-8' : 'text-ink-gray-5'" />
							<span v-if="b?.todo" class="absolute -end-2.5 -top-1.5 min-w-[18px] rounded-full bg-surface-red-5 px-1 text-center text-[10px] font-semibold leading-[18px] text-ink-white tabular-nums">
								{{ b.todo > 99 ? "99+" : b.todo }}
							</span>
						</span>
					</template>
				</MobileNavItem>
				<MobileNavItem label="Me" :icon="ICONS.user" :route="{ name: 'me' }" />
			</MobileNav>
		</template>
	</MobileShell>
	<QuickSheet v-model:open="sheet" />
</template>

<script setup>
import { computed, ref } from "vue";
import { useRoute } from "vue-router";
import { MobileNav, MobileNavItem, MobileShell } from "frappe-ui";
import QuickSheet from "@/components/QuickSheet.vue";
import { bootNow } from "@/boot";
import { ICONS } from "@/icons";
import { followRoute } from "@/workspace";

const route = useRoute();
followRoute(route);
const viewKey = computed(() => route.params.key || route.name);
const b = computed(() => bootNow());
const canScan = computed(() => (b.value?.actions || []).some((a) => a.key === "lookup"));
const sheet = ref(false);
</script>
