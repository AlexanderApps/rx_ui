<!-- The desktop sidebar: where people go back to, not every action (that's Home).
       header   RxPharm · the branch they're working at (switch it in the menu)
       Find an action (Ctrl K): search rx_ui's screens and Rx Home's tiles
       Home, To do (work waiting, one count), Drafts
       workspace switcher (Sell / Stock / Buy / Manage: workspace.js), with what's waiting
       Pinned   their daily actions, in every workspace (pin from a Home tile)
       the workspace's screens (not pinned), flat
       Apps     Open POS, Print label (new tab), Rx Home
       footer   who's signed in, collapse
     Collapsed to icons on tablets; the person can toggle it. -->
<template>
	<Sidebar v-model:collapsed="collapsed" width="15rem">
		<SidebarHeader title="RxPharm" :subtitle="b?.branch || b?.company" :menu-items="menu" />
		<div class="flex-1 overflow-y-auto px-2 pb-2">
			<div v-if="workspaces.length > 1" class="mb-2 mt-1" :class="collapsed ? 'flex justify-center' : ''">
				<WorkspaceSwitcher :collapsed="collapsed" />
			</div>
			<SidebarItem label="Find an action" icon="lucide-search" @click="searchOpen = true">
				<template #suffix>
					<kbd class="rounded-4 border border-outline-gray-2 px-1 text-[11px] text-ink-gray-5">{{ mac ? "⌘K" : "Ctrl K" }}</kbd>
				</template>
			</SidebarItem>
			<SidebarItem label="Home" :icon="ICONS.house" :route="{ name: 'home' }" :active="route.name === 'home'" />
			<SidebarItem label="To do" icon="lucide-list-todo" :route="{ name: 'todo' }" :active="route.name === 'todo'">
				<template v-if="b?.todo" #suffix>
					<span class="rounded-full bg-surface-gray-3 px-1.5 text-xs tabular-nums text-ink-gray-7">{{ b.todo }}</span>
				</template>
			</SidebarItem>
			<SidebarItem label="Drafts" :icon="ICONS.drafts" :route="{ name: 'drafts' }" :active="route.name === 'drafts'">
				<template v-if="b?.drafts" #suffix>
					<span class="rounded-full bg-surface-gray-3 px-1.5 text-xs tabular-nums text-ink-gray-7">{{ b.drafts }}</span>
				</template>
			</SidebarItem>

			<template v-if="pinned.length">
				<SidebarLabel divider>Pinned</SidebarLabel>
				<SidebarItem v-for="a in pinned" :key="a.key" v-bind="item(a)">
					<template v-if="b?.badges?.[a.key]" #suffix>
						<span class="rounded-full bg-surface-gray-3 px-1.5 text-xs tabular-nums text-ink-gray-7">{{ b.badges[a.key] }}</span>
					</template>
				</SidebarItem>
			</template>

			<template v-if="spaceItems.length">
				<SidebarLabel divider>{{ current?.label || "Screens" }}</SidebarLabel>
				<SidebarItem v-for="a in spaceItems" :key="a.key" v-bind="item(a)">
					<template v-if="b?.badges?.[a.key]" #suffix>
						<span class="rounded-full bg-surface-gray-3 px-1.5 text-xs tabular-nums text-ink-gray-7">{{ b.badges[a.key] }}</span>
					</template>
				</SidebarItem>
			</template>

			<SidebarLabel divider>Apps</SidebarLabel>
			<SidebarItem v-for="a in apps" :key="a.key" v-bind="item(a)">
				<template v-if="a.new_tab" #suffix>
					<span class="lucide-external-link size-4 text-ink-gray-4" aria-hidden="true" />
				</template>
			</SidebarItem>
		</div>
		<div class="border-t border-outline-gray-1 px-2 py-2">
			<SidebarItem :label="b?.full_name || ''" :title="`${b?.user}: my account`" :on-click="() => openAccount('profile')">
				<template #prefix>
					<Avatar :label="b?.full_name" :image="b?.user_image" size="sm" />
				</template>
			</SidebarItem>
			<SidebarCollapseToggle />
		</div>
		<AccountDialog v-model:open="accountOpen" :start="accountTab" />
	</Sidebar>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { useRoute } from "vue-router";
import { Avatar, Sidebar, SidebarCollapseToggle, SidebarHeader, SidebarItem, SidebarLabel, toast } from "frappe-ui";
import AccountDialog from "@/components/AccountDialog.vue";
import WorkspaceSwitcher from "@/components/WorkspaceSwitcher.vue";
import { bootNow, logout, resetPins, setBranch } from "@/boot";
import { ICONS, icon } from "@/icons";
import { isWide } from "@/screen";
import { searchOpen } from "@/search";
import { current, inWorkspace, workspace, workspaces } from "@/workspace";
import { THEMES, setTheme, theme } from "@/theme";

const accountOpen = ref(false);
const accountTab = ref("profile");
function openAccount(t) {
	accountTab.value = t;
	accountOpen.value = true;
}

const route = useRoute();
const mac = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent);
const b = computed(() => bootNow());
const all = computed(() => b.value?.actions || []);
const byKey = computed(() => Object.fromEntries(all.value.map((a) => [a.key, a])));
const pinned = computed(() => (b.value?.pins || []).map((k) => byKey.value[k]).filter(Boolean));
// the workspace's screens that aren't pinned (all of them with no workspaces); apps have their own group
const spaceItems = computed(() => {
	const skip = new Set(b.value?.pins || []);
	const list = workspaces.value.length ? inWorkspace(workspace.value) : all.value.filter((a) => !a.url);
	return list.filter((a) => !skip.has(a.key));
});
const apps = computed(() => [
	...all.value.filter((a) => a.url),
	...(b.value?.home ? [{ key: "rx-home", label: "Rx Home", icon: "layout-grid", url: b.value.home }] : []),
]);

const isActive = (a) => !a.url && (route.path === "/" + a.key || route.path.startsWith("/" + a.key + "/"));
const item = (a) => ({
	label: a.label,
	icon: icon(a.icon),
	route: a.url ? undefined : "/" + a.key,
	href: a.url || undefined,
	target: a.new_tab ? "_blank" : undefined,
	rel: a.new_tab ? "noopener" : undefined,
	active: isActive(a),
});

// tablets start collapsed to icons; a wide screen starts open
const collapsed = ref(!isWide.value);
watch(isWide, (w) => (collapsed.value = !w));

async function run(fn, done) {
	try {
		await fn();
		if (done) toast.success(done);
	} catch (e) {
		toast.error(e.messages?.[0] || e.message);
	}
}

const menu = computed(() => [
	...((b.value?.branches || []).length > 1
		? [
				{
					label: "Working at",
					icon: "lucide-map-pin",
					submenu: b.value.branches.map((br) => ({
						label: br,
						selected: b.value.branch === br,
						onClick: () => b.value.branch !== br && run(() => setBranch(br), `Working at ${br}`),
					})),
				},
			]
		: []),
	{
		label: "Theme",
		icon: "lucide-sun-moon",
		submenu: THEMES.map((t) => ({ label: t.label, icon: t.icon, selected: theme.value === t.value, onClick: () => run(() => setTheme(t.value)) })),
	},
	{ label: "My account", icon: "lucide-user-pen", onClick: () => openAccount("profile") },
	{ label: "Change password", icon: "lucide-key-round", onClick: () => openAccount("password") },
	{ label: "Reset pinned", icon: "lucide-pin-off", onClick: () => run(resetPins, "Pinned reset to the default") },
	...(b.value?.desk ? [{ label: "Desk", icon: "lucide-external-link", onClick: () => (window.location.href = b.value.desk) }] : []),
	{ label: "Log out", icon: "lucide-log-out", onClick: logout },
]);
</script>
