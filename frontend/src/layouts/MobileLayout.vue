<!-- Mobile frame (under 768px): a pinned header, the page, and the tab bar on the
     top-level pages. Lists and documents hide the tab bar.
       Home · Scan (if they may look items up) · + (start something: pinned actions)
       · To do (work waiting, with its count; drafts are in it) · Me -->
<template>
	<MobileShell>
		<!-- the page: drawn by App.vue and moved in here (swapping frames keeps it) -->
		<div :ref="pageSlot" class="contents" />
		<template #nav>
			<MobileNav v-if="route.meta.tab">
				<MobileNavItem label="Home" :icon="ICONS.house" :route="{ name: 'home' }" />
				<MobileNavItem v-if="canScan" label="Scan" :icon="ICONS.scan" :route="{ name: 'lookup' }" />
				<MobileNavItem label="Start" @click="sheet = true">
					<span class="size-9 -my-1.5 grid place-items-center rounded-full bg-surface-gray-9 text-ink-gray-1 shadow-sm" aria-hidden="true">
						<span class="lucide-plus size-5" />
					</span>
				</MobileNavItem>
				<MobileNavItem label="To do" :route="{ name: 'todo' }" :active="route.name === 'todo' || route.name === 'drafts'">
					<template #default="{ active }">
						<span class="relative">
							<span class="lucide-list-todo size-6" :class="active ? 'text-ink-gray-8' : 'text-ink-gray-5'" />
							<span v-if="b?.todo" class="absolute -end-2.5 -top-1.5 min-w-[18px] rounded-full bg-surface-red-5 px-1 text-center text-[10px] font-semibold leading-[18px] text-white tabular-nums">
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
	<!-- pull to refresh: the arrow follows the pull, and turns once letting go would reload -->
	<div
		v-if="pull || busy"
		class="pointer-events-none fixed left-1/2 top-14 z-30 grid size-9 -translate-x-1/2 place-items-center rounded-full border border-outline-gray-2 bg-surface-base shadow-sm"
		:style="{ transform: `translate(-50%, ${busy ? 12 : pull / 2}px)` }"
		aria-hidden="true"
	>
		<span class="lucide-refresh-cw size-4" :class="busy ? 'animate-spin text-ink-gray-7' : pull >= READY ? 'text-ink-gray-9' : 'text-ink-gray-4'" :style="busy ? null : { transform: `rotate(${pull * 3}deg)` }" />
	</div>
</template>

<script setup>
import { computed, ref } from "vue";
import { useRoute } from "vue-router";
import { MobileNav, MobileNavItem, MobileShell } from "frappe-ui";
import QuickSheet from "@/components/QuickSheet.vue";
import { bootNow, refreshCounts } from "@/boot";
import { useComeBack } from "@/comeBack";
import { useLongPressLabels } from "@/longPress";
import { usePullRefresh } from "@/pullRefresh";
import { ICONS } from "@/icons";
import { followRoute } from "@/workspace";
import { fresh, pageSlot } from "@/pageView";

const route = useRoute();
followRoute(route);
const b = computed(() => bootNow());
const canScan = computed(() => (b.value?.actions || []).some((a) => a.key === "lookup"));
const sheet = ref(false);
useLongPressLabels();
useComeBack(route, () => fresh.value++);
// pull to refresh: the page drawn afresh (its own loading), the counts fetched again
const { pull, busy, READY } = usePullRefresh(
	() => document.querySelector('[data-slot="mobile-shell-scroll"]'),
	async () => {
		fresh.value++;
		await refreshCounts().catch(() => {});
	},
);
</script>
