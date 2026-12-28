<!-- The settings dialog (frappe-ui SettingsDialog), mounted once in App.vue and opened through
     settingsDialog.js: from the account menu, Me, /settings, or Ctrl+Shift+,.
     You: Profile, Password, Preferences (branch, workspace, theme), Pinned. Pharmacy (who may use
     Settings): All settings with a search, then one tab per group of rx_ui.api.settings. Set up:
     the screens set once (branches, payment methods, …): they open as pages, closing the dialog.
     Advanced → Platform (the RxPharm administrator): company, modules, features, Rx Home, email…;
     Preview & Apply (whoever Rx Setup lets apply): the setup put onto the system.
     Closing with unsaved changes asks first. -->
<template>
	<SettingsDialog v-model:open="open" v-model:tab="settings.tab" :unmount-on-hide="false" :keyboard-shortcut="false" size="5xl">
		<SettingsSidebar class="rx-settings">
			<div class="flex items-center justify-between px-2 pb-1 sm:hidden">
				<span class="text-base font-semibold text-ink-gray-9">Settings</span>
				<Button variant="ghost" icon="lucide-x" label="Close settings" @click="open = false" />
			</div>
			<SettingsNavGroup label="You">
				<SettingsNavItem value="profile">
					<template #prefix><Avatar size="xs" :label="b?.full_name" :image="b?.user_image" class="shrink-0" /></template>
					Profile
				</SettingsNavItem>
				<SettingsNavItem v-for="t in YOU" :key="t.value" :value="t.value">
					<template #prefix><span :class="[t.icon, 'size-4 shrink-0 text-ink-gray-6']" /></template>
					{{ t.label }}
				</SettingsNavItem>
			</SettingsNavGroup>
			<SettingsNavGroup v-if="canPharmacy" label="Pharmacy">
				<SettingsNavItem value="pharmacy">
					<template #prefix><span class="lucide-search size-4 shrink-0 text-ink-gray-6" /></template>
					All settings
				</SettingsNavItem>
				<SettingsNavItem v-for="g in (idx?.groups || []).filter((x) => !x.advanced)" :key="g.label" :value="`pharmacy:${g.label}`">
					<template #prefix><span :class="[groupIcon(g.label), 'size-4 shrink-0 text-ink-gray-6']" /></template>
					{{ g.label }}
				</SettingsNavItem>
			</SettingsNavGroup>
			<!-- the platform's sections: the RxPharm administrator only (the server sends them to no one
			     else); Preview & Apply: whoever Rx Setup lets apply (the owner too) -->
			<SettingsNavGroup v-if="canPharmacy && ((idx?.groups || []).some((x) => x.advanced) || idx?.can_apply)" label="Advanced">
				<SettingsNavItem v-for="g in idx.groups.filter((x) => x.advanced)" :key="g.label" :value="`pharmacy:${g.label}`">
					<template #prefix><span class="lucide-shield size-4 shrink-0 text-ink-gray-6" /></template>
					Platform
				</SettingsNavItem>
				<SettingsNavItem v-if="idx.can_apply" value="apply">
					<template #prefix><span class="lucide-rocket size-4 shrink-0 text-ink-gray-6" /></template>
					Preview &amp; Apply
				</SettingsNavItem>
			</SettingsNavGroup>
			<SettingsNavGroup v-if="setUp.length" label="Set up">
				<button v-for="a in setUp" :key="a.key" class="flex h-7 w-full items-center gap-2 rounded-4 px-2 text-start text-base text-ink-gray-7 hover:bg-surface-gray-2" :title="a.description" @click="go(a.key)">
					<span :class="[icon(a.icon), 'size-4 shrink-0 text-ink-gray-6']" />
					<span class="min-w-0 flex-1 truncate">{{ a.label }}</span>
					<span class="lucide-arrow-up-right size-3.5 shrink-0 text-ink-gray-4" aria-hidden="true" />
				</button>
			</SettingsNavGroup>
		</SettingsSidebar>
		<SettingsContent :key="opened" class="rx-settings relative">
			<!-- close (a phone has its own at the top of the menu) -->
			<Button variant="ghost" icon="lucide-x" label="Close settings" title="Close (Esc)" class="!absolute end-3 top-2.5 z-10 max-sm:!hidden" @click="open = false" />
			<SettingsPanel value="profile"><ProfilePanel @dirty="(d) => mark('profile', d)" /></SettingsPanel>
			<SettingsPanel value="password"><PasswordPanel @dirty="(d) => mark('password', d)" /></SettingsPanel>
			<SettingsPanel value="preferences"><PreferencesPanel /></SettingsPanel>
			<SettingsPanel value="pinned"><PinnedPanel /></SettingsPanel>
			<template v-if="canPharmacy">
				<SettingsPanel value="pharmacy">
					<PharmacyPanel v-if="idx" :idx="idx" :section="settings.tab === 'pharmacy' ? settings.section : null" @dirty="mark" />
					<div v-else class="p-6"><ErrorNote v-if="error" :text="error" /><LinesSkeleton v-else look="cards" :rows="6" /></div>
				</SettingsPanel>
				<SettingsPanel v-for="g in idx?.groups || []" :key="g.label" :value="`pharmacy:${g.label}`">
					<PharmacyPanel :idx="idx" :group="g" :section="settings.tab === `pharmacy:${g.label}` ? settings.section : null" @dirty="mark" />
				</SettingsPanel>
				<SettingsPanel v-if="idx?.can_apply" value="apply"><ApplyPanel v-if="settings.tab === 'apply'" /></SettingsPanel>
			</template>
		</SettingsContent>
	</SettingsDialog>
</template>

<script setup>
import { computed, reactive, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { Avatar, Button, SettingsContent, SettingsDialog, SettingsNavGroup, SettingsNavItem, SettingsPanel, SettingsSidebar } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import ApplyPanel from "./ApplyPanel.vue";
import LinesSkeleton from "@/components/skeletons/LinesSkeleton.vue";
import PasswordPanel from "./PasswordPanel.vue";
import PharmacyPanel from "./PharmacyPanel.vue";
import PinnedPanel from "./PinnedPanel.vue";
import PreferencesPanel from "./PreferencesPanel.vue";
import ProfilePanel from "./ProfilePanel.vue";
import { api, errorText } from "@/api";
import { bootNow } from "@/boot";
import { icon } from "@/icons";
import { askLeave } from "@/leave";
import { settings } from "@/settingsDialog";

const YOU = [
	{ value: "password", label: "Password", icon: "lucide-key-round" },
	{ value: "preferences", label: "Preferences", icon: "lucide-sliders-horizontal" },
	{ value: "pinned", label: "Pinned", icon: "lucide-pin" },
];
const SET_UP = ["branches", "payment-methods", "insurers", "generics", "lists", "shelves", "item-names", "bundles"];
const GROUP_ICONS = {
	business: "lucide-building-2",
	till: "lucide-monitor",
	pricing: "lucide-tag",
	buying: "lucide-truck",
	selling: "lucide-shopping-cart",
	stock: "lucide-package",
	printing: "lucide-printer",
	chat: "lucide-message-circle",
	accounts: "lucide-landmark",
	taxes: "lucide-percent",
	rxpharmily: "lucide-network",
};
const groupIcon = (label) => GROUP_ICONS[Object.keys(GROUP_ICONS).find((k) => label.toLowerCase().startsWith(k))] || "lucide-settings-2";

const router = useRouter();
const b = computed(() => bootNow());
const actions = computed(() => Object.fromEntries((b.value?.actions || []).map((a) => [a.key, a])));
const canPharmacy = computed(() => !!actions.value.settings);
const setUp = computed(() => SET_UP.map((k) => actions.value[k]).filter(Boolean));

const idx = ref(null);
const error = ref("");
const dirty = reactive(new Set());
const opened = ref(0); // a fresh set of panels on each opening (a section asked for opens)
const mark = (key, d) => (d ? dirty.add(key) : dirty.delete(key));

// closing with unsaved changes asks first
const open = computed({
	get: () => settings.open,
	async set(v) {
		if (v || !dirty.size || (await askLeave(false)) === "leave") {
			if (!v) dirty.clear();
			settings.open = v;
		}
	},
});

watch(
	() => settings.open,
	async (o) => {
		if (!o) return;
		opened.value++;
		if (canPharmacy.value && !idx.value) {
			error.value = "";
			try {
				idx.value = await api("rx_ui.api.settings.index");
			} catch (e) {
				error.value = errorText(e);
			}
		}
		// a section asked for by its key: the group tab that has it
		if (settings.section && idx.value && settings.tab === "pharmacy") {
			const g = idx.value.groups.find((x) => x.sections.some((s) => s.key === settings.section));
			if (g) settings.tab = `pharmacy:${g.label}`;
		}
	},
	{ immediate: true }, // first opening: this component is loaded already open
);

async function go(key) {
	if (dirty.size && (await askLeave(false)) !== "leave") return;
	dirty.clear();
	settings.open = false;
	router.push(`/${key}`);
}
</script>
