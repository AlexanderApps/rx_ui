<!-- The desktop sidebar: where people go back to, not every action (that's Home).
       header   RxPharm · the branch they're working at (switch it in the menu)
       Find an action (Ctrl K): search rx_ui's screens and Rx Home's tiles
       Home, To do (work waiting, one count), Drafts
       Pinned   their daily actions (pin from a Home tile; defaults by what they do)
       Sell / Buy / Stock / Accounts   everything else, folded (open/closed remembered)
       Apps     Open POS, Print label (new tab), Rx Home
       footer   who's signed in, collapse
     Collapsed to icons on tablets; the person can toggle it. -->
<template>
	<Sidebar v-model:collapsed="collapsed" width="15rem">
		<SidebarHeader title="RxPharm" :subtitle="b?.branch || b?.company" :menu-items="menu" />
		<div class="flex-1 overflow-y-auto px-2 pb-2">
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

			<SidebarSection
				v-for="g in groups"
				:key="g.section"
				:label="g.section"
				collapsible
				:collapsed="!open[g.section]"
				@update:collapsed="(c) => fold(g.section, c)"
			>
				<SidebarItem v-for="a in g.actions" :key="a.key" v-bind="item(a)">
					<template v-if="b?.badges?.[a.key]" #suffix>
						<span class="rounded-full bg-surface-gray-3 px-1.5 text-xs tabular-nums text-ink-gray-7">{{ b.badges[a.key] }}</span>
					</template>
				</SidebarItem>
			</SidebarSection>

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
import { computed, reactive, ref, watch } from "vue";
import { useRoute } from "vue-router";
import { Avatar, Sidebar, SidebarCollapseToggle, SidebarHeader, SidebarItem, SidebarLabel, SidebarSection, toast } from "frappe-ui";
import AccountDialog from "@/components/AccountDialog.vue";
import { bootNow, logout, resetPins, setBranch } from "@/boot";
import { ICONS, icon } from "@/icons";
import { isWide } from "@/screen";
import { searchOpen } from "@/search";
import { groupActions } from "@/sections";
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
// the areas hold what isn't pinned; the apps (links) have their own group
const groups = computed(() => {
	const skip = new Set(b.value?.pins || []);
	const rest = all.value.filter((a) => !a.url && !skip.has(a.key));
	return groupActions({ ...b.value, actions: rest });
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

// which areas are open: remembered in this browser; the area of the page you're on opens
const FOLD = "rx_ui.sidebar.open";
const open = reactive(read());
function read() {
	try {
		return JSON.parse(localStorage.getItem(FOLD) || "{}");
	} catch {
		return {};
	}
}
function fold(section, collapsed) {
	open[section] = !collapsed;
	try {
		localStorage.setItem(FOLD, JSON.stringify(open));
	} catch {
		/* private browsing: it just won't be remembered */
	}
}
watch(
	() => route.path,
	() => {
		const g = groups.value.find((g) => g.actions.some(isActive));
		if (g && !open[g.section]) open[g.section] = true;
	},
	{ immediate: true },
);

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
