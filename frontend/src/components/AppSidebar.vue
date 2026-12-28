<!-- The desktop sidebar: where people go back to, not every action (that's Home).
       header   RxPharm Plus · the branch they're working at (switch it, the theme… in its menu)
       workspace switcher (Sell / Care / Stock / Buy / Manage: workspace.js), with what's
                waiting; the header and the switcher stay put, the rest scrolls
       Find an action (Ctrl K): search rx_ui's screens and Rx Home's tiles
       Home (the landing page), To do (work waiting, drafts included: one count), Calendar
       Pinned   their daily actions, in every workspace (Overview, Customers, Item lookup
                to start; pin from a Home tile)
       the workspace's first five screens (rx_ui.workspaces.TOP, not pinned), then More: the
                rest. Fixed: opening a screen or something waiting never moves one in or out
                of More (what's waiting shows as its count, and a dot on More)
       Apps     Open POS, Print label (new tab), Rx Home
       footer   who's signed in, collapse
       right edge  click to collapse / expand (as in the desk): the cursor says which way
     Collapsed to icons on tablets; the person can toggle it. -->
<template>
	<Sidebar v-model:collapsed="collapsed" width="15rem" class="relative">
		<!-- the right edge: a click collapses or expands (the cursor points the way it goes);
		     the Collapse button below does the same for keyboards and screen readers -->
		<div
			class="group absolute inset-y-0 right-0 z-10 w-1.5"
			:class="collapsed ? 'cursor-e-resize' : 'cursor-w-resize'"
			:title="collapsed ? 'Expand the sidebar' : 'Collapse the sidebar'"
			aria-hidden="true"
			data-testid="sidebar-edge"
			@click="collapsed = !collapsed"
		>
			<div class="ml-auto h-full w-px bg-transparent transition-colors group-hover:bg-outline-gray-3" />
		</div>
		<SidebarHeader title="RxPharm Plus" :subtitle="b?.branch || b?.company" :menu-items="menu" />
		<!-- stays put: only what's below scrolls -->
		<div v-if="workspaces.length > 1" class="shrink-0 px-2 pb-2 pt-1" :class="collapsed ? 'flex justify-center' : ''">
			<WorkspaceSwitcher :collapsed="collapsed" />
		</div>
		<div class="rx-no-scrollbar flex-1 overflow-y-auto px-2 pb-2">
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
			<SidebarItem label="Calendar" icon="lucide-calendar-days" :route="{ name: 'calendar' }" :active="route.name === 'calendar'" />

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
				<SidebarItem v-for="a in split.shown" :key="a.key" v-bind="item(a)">
					<template v-if="b?.badges?.[a.key]" #suffix>
						<span class="rounded-full bg-surface-gray-3 px-1.5 text-xs tabular-nums text-ink-gray-7">{{ b.badges[a.key] }}</span>
					</template>
				</SidebarItem>
				<template v-if="split.more.length">
					<template v-if="moreOpen">
						<SidebarItem v-for="a in split.more" :key="a.key" v-bind="item(a)">
							<template v-if="b?.badges?.[a.key]" #suffix>
								<span class="rounded-full bg-surface-gray-3 px-1.5 text-xs tabular-nums text-ink-gray-7">{{ b.badges[a.key] }}</span>
							</template>
						</SidebarItem>
					</template>
					<!-- below what it opened, so it doesn't jump -->
					<SidebarItem
						:label="moreOpen ? 'Less' : 'More'"
						:icon="moreOpen ? 'lucide-chevrons-up' : 'lucide-ellipsis'"
						:title="moreOpen ? 'Show fewer screens' : `${split.more.length} more screens`"
						data-testid="sidebar-more"
						@click="toggleMore"
					>
						<template v-if="!moreOpen" #suffix>
							<!-- something waiting in More: a dot, so it needn't come out of it -->
							<span v-if="split.waiting" class="me-1 size-1.5 rounded-full bg-surface-red-5" aria-label="something waiting" />
							<span class="text-xs tabular-nums text-ink-gray-5">{{ split.more.length }}</span>
						</template>
					</SidebarItem>
				</template>
			</template>

			<SidebarLabel divider>Apps</SidebarLabel>
			<SidebarItem v-for="a in apps" :key="a.key" v-bind="item(a)">
				<template v-if="a.new_tab" #suffix>
					<span class="lucide-external-link size-4 text-ink-gray-4" aria-hidden="true" />
				</template>
			</SidebarItem>
		</div>
		<div class="border-t border-outline-gray-1 px-2 py-2">
			<SidebarItem :label="b?.full_name || ''" :title="`${b?.user}: settings (Ctrl+Shift+,)`" :on-click="() => openSettings('profile')">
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
import { Avatar, Sidebar, SidebarCollapseToggle, SidebarHeader, SidebarItem, SidebarLabel, toast } from "frappe-ui";
import WorkspaceSwitcher from "@/components/WorkspaceSwitcher.vue";
import { bootNow, logout, setBranch } from "@/boot";
import { ICONS, icon } from "@/icons";
import { isWide } from "@/screen";
import { searchOpen } from "@/search";
import { openSettings } from "@/settingsDialog";
import { current, inWorkspace, workspace, workspaces } from "@/workspace";
import { THEMES, setTheme, theme } from "@/theme";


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
	// sidebar: false: in Find an action and Home, not here (unless the person pinned it)
	return list.filter((a) => !skip.has(a.key) && a.sidebar !== false);
});
// the workspace's first screens (TOP, in that order, filled up from the list to TOP_COUNT =
// rx_ui.workspaces.TOP_COUNT) shown, the rest under More in the list's order. Fixed: neither
// the screen open nor something waiting moves a screen in or out of More, so nothing jumps.
const TOP_COUNT = 5;
const split = computed(() => {
	const list = spaceItems.value;
	const order = (current.value?.top || []).filter((k) => list.some((a) => a.key === k));
	let first = order.slice(0, TOP_COUNT);
	if (first.length < TOP_COUNT) first = [...first, ...list.map((a) => a.key).filter((k) => !first.includes(k))].slice(0, TOP_COUNT);
	const shown = first.map((k) => list.find((a) => a.key === k));
	const more = list.filter((a) => !first.includes(a.key));
	return { shown, more, waiting: more.some((a) => !!b.value?.badges?.[a.key]) };
});
// More open or not is remembered in this browser
const MORE_KEY = "rx_ui.sidebar.more";
const moreOpen = ref(readMore());
function readMore() {
	try {
		return localStorage.getItem(MORE_KEY) === "1";
	} catch {
		return false;
	}
}
function toggleMore() {
	moreOpen.value = !moreOpen.value;
	try {
		localStorage.setItem(MORE_KEY, moreOpen.value ? "1" : "0");
	} catch {
		/* private mode: it just isn't remembered */
	}
}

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
	{ label: "Settings", icon: "lucide-settings", onClick: () => openSettings("profile") },
	...(b.value?.desk ? [{ label: "Desk", icon: "lucide-external-link", onClick: () => (window.location.href = b.value.desk) }] : []),
	{ label: "Log out", icon: "lucide-log-out", onClick: logout },
]);
</script>
