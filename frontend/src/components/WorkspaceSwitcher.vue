<!-- The sidebar's workspace switcher (workspace.js): the workspace the sidebar shows, and
     a menu of the person's workspaces with what's waiting in each and its shortcut.
     Collapsed (tablets), just the workspace's icon. Hidden with a single workspace. -->
<template>
	<Dropdown v-if="workspaces.length > 1" :options="options" align="start" :match-trigger-width="!collapsed">
		<template #default="{ open }">
			<button
				type="button"
				class="flex w-full items-center gap-2 rounded-6 border border-outline-gray-2 bg-surface-base text-start text-sm shadow-sm hover:border-outline-gray-3 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
				:class="collapsed ? 'size-8 justify-center p-0' : 'h-9 px-2.5'"
				:aria-label="`Workspace: ${current?.label}. Switch workspace`"
				:aria-expanded="open"
				:title="collapsed ? `Workspace: ${current?.label}` : undefined"
			>
				<span class="relative shrink-0">
					<span :class="[icon(current?.icon), 'size-4 block text-ink-gray-7']" />
					<span v-if="collapsed && othersWaiting" class="absolute -end-1 -top-1 size-2 rounded-full bg-surface-red-5" aria-hidden="true" />
				</span>
				<template v-if="!collapsed">
					<span class="min-w-0 flex-1 truncate font-medium text-ink-gray-9">{{ current?.label }}</span>
					<span v-if="othersWaiting" class="size-1.5 shrink-0 rounded-full bg-surface-red-5" :title="`${othersWaiting} waiting in other workspaces`" aria-hidden="true" />
					<span class="lucide-chevrons-up-down size-4 shrink-0 text-ink-gray-5" aria-hidden="true" />
				</template>
			</button>
		</template>
	</Dropdown>
</template>

<script setup>
import { computed } from "vue";
import { Dropdown } from "frappe-ui";
import { icon } from "@/icons";
import { counts, current, setWorkspace, shortcutLabel, workspace, workspaces } from "@/workspace";

defineProps({ collapsed: Boolean });

const othersWaiting = computed(() => workspaces.value.filter((w) => w.key !== workspace.value).reduce((n, w) => n + (counts.value[w.key] || 0), 0));
const options = computed(() =>
	workspaces.value.map((w, i) => ({
		label: w.label,
		icon: icon(w.icon),
		selected: w.key === workspace.value,
		description: [counts.value[w.key] ? `${counts.value[w.key]} waiting` : null, i < 9 ? shortcutLabel(i + 1) : null].filter(Boolean).join(" · "),
		onClick: () => setWorkspace(w.key),
	})),
);
</script>
