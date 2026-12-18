<!-- The desktop sidebar: Home, Drafts, then the person's screens by area (from the
     server: rx_ui.api.boot). Collapsed to icons on tablets; the person can toggle it. -->
<template>
	<Sidebar v-model:collapsed="collapsed" width="15rem">
		<SidebarHeader title="RxPharm" :subtitle="b?.company" :menu-items="menu" />
		<div class="flex-1 overflow-y-auto px-2 pb-2">
			<SidebarItem label="Home" :icon="ICONS.house" :route="{ name: 'home' }" :active="route.name === 'home'" />
			<SidebarItem label="Drafts" :icon="ICONS.drafts" :route="{ name: 'drafts' }" :active="route.name === 'drafts'">
				<template v-if="b?.drafts" #suffix>
					<span class="rounded-full bg-surface-gray-3 px-1.5 text-xs tabular-nums text-ink-gray-7">{{ b.drafts }}</span>
				</template>
			</SidebarItem>
			<template v-for="g in groups" :key="g.section">
				<SidebarLabel divider>{{ g.section }}</SidebarLabel>
				<SidebarItem
					v-for="a in g.actions"
					:key="a.key"
					:label="a.label"
					:icon="icon(a.icon)"
					:route="a.url ? undefined : '/' + a.key"
					:href="a.url || undefined"
					:target="a.new_tab ? '_blank' : undefined"
					:rel="a.new_tab ? 'noopener' : undefined"
					:active="!a.url && (route.path === '/' + a.key || route.path.startsWith('/' + a.key + '/'))"
				>
					<template v-if="b?.badges?.[a.key]" #suffix>
						<span class="rounded-full bg-surface-gray-3 px-1.5 text-xs tabular-nums text-ink-gray-7">{{ b.badges[a.key] }}</span>
					</template>
					<template v-else-if="a.new_tab" #suffix>
						<span class="lucide-external-link size-4 text-ink-gray-4" aria-hidden="true" />
					</template>
				</SidebarItem>
			</template>
		</div>
		<div class="border-t border-outline-gray-1 px-2 py-2">
			<SidebarItem :label="b?.full_name || ''" :title="b?.user">
				<template #prefix>
					<Avatar :label="b?.full_name" :image="b?.user_image" size="sm" />
				</template>
			</SidebarItem>
			<SidebarCollapseToggle />
		</div>
	</Sidebar>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { useRoute } from "vue-router";
import { Avatar, Sidebar, SidebarCollapseToggle, SidebarHeader, SidebarItem, SidebarLabel } from "frappe-ui";
import { bootNow, logout } from "@/boot";
import { ICONS, icon } from "@/icons";
import { isWide } from "@/screen";
import { groupActions } from "@/sections";
import { THEMES, setTheme, theme } from "@/theme";
import { toast } from "frappe-ui";

async function pick(v) {
	try {
		await setTheme(v);
	} catch (e) {
		toast.error(e.message);
	}
}

const route = useRoute();
const b = computed(() => bootNow());
const groups = computed(() => groupActions(b.value));
// tablets start collapsed to icons; a wide screen starts open
const collapsed = ref(!isWide.value);
watch(isWide, (w) => (collapsed.value = !w));

const menu = computed(() => [
	{
		label: "Theme",
		icon: "lucide-sun-moon",
		submenu: THEMES.map((t) => ({ label: t.label, icon: t.icon, selected: theme.value === t.value, onClick: () => pick(t.value) })),
	},
	{ label: "Rx Home", icon: "lucide-layout-grid", onClick: () => (window.location.href = b.value?.home || "/app") },
	...(b.value?.desk ? [{ label: "Desk", icon: "lucide-external-link", onClick: () => (window.location.href = "/app") }] : []),
	{ label: "Log out", icon: "lucide-log-out", onClick: logout },
]);
</script>
