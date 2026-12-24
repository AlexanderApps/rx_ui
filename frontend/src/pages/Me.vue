<!-- Phones: who's signed in, their settings (the settings dialog: name and phone, password,
     branch / workspace / theme, pinned, the pharmacy's), the other apps, and the way out. -->
<template>
	<PageTop title="Me" />
	<div class="mx-auto w-full max-w-[1000px] px-4 py-5">
		<div class="flex items-center gap-3">
			<Avatar :label="b?.full_name" :image="b?.user_image" size="2xl" />
			<div class="min-w-0">
				<div class="truncate text-lg font-semibold text-ink-gray-9">{{ b?.full_name }}</div>
				<div class="truncate text-sm text-ink-gray-5">{{ b?.user }}</div>
				<div class="truncate text-sm text-ink-gray-5">{{ [b?.branch, b?.company].filter(Boolean).join(" · ") }}</div>
			</div>
		</div>

		<section class="mt-6">
			<h2 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Settings</h2>
			<div class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<button v-for="t in SETTINGS" :key="t.tab" class="flex w-full items-center gap-3 px-4 py-3 text-left text-sm text-ink-gray-8" @click="openSettings(t.tab)">
					<span :class="[t.icon, 'size-4 text-ink-gray-6']" /><span class="flex-1">{{ t.label }}</span><span class="text-xs text-ink-gray-5">{{ t.hint }}</span><span class="lucide-chevron-right size-4 text-ink-gray-4" />
				</button>
			</div>
		</section>

		<section class="mt-6">
			<h2 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Apps</h2>
			<div class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<a
					v-for="a in apps"
					:key="a.key"
					:href="a.url"
					:target="a.new_tab ? '_blank' : undefined"
					:rel="a.new_tab ? 'noopener' : undefined"
					class="flex items-center gap-3 px-4 py-3 text-sm text-ink-gray-8"
				>
					<span :class="[icon(a.icon), 'size-4 text-ink-gray-6']" />
					<span class="flex-1">{{ a.label }}</span>
					<span v-if="a.new_tab" class="lucide-external-link size-4 text-ink-gray-4" aria-hidden="true" />
				</a>
			</div>
		</section>

		<div class="mt-6 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
			<button class="flex w-full items-center gap-3 px-4 py-3 text-left text-sm text-ink-red-7" @click="logout">
				<span class="lucide-log-out size-4" />Log out
			</button>
		</div>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { Avatar } from "frappe-ui";
import PageTop from "@/components/PageTop.vue";
import { bootNow, logout } from "@/boot";
import { icon } from "@/icons";
import { openSettings } from "@/settingsDialog";
import { theme, THEMES } from "@/theme";

const b = computed(() => bootNow());
const all = computed(() => b.value?.actions || []);
const apps = computed(() => [
	...all.value.filter((a) => a.url),
	...(b.value?.home ? [{ key: "rx-home", label: "Rx Home", icon: "layout-grid", url: b.value.home }] : []),
	...(b.value?.desk ? [{ key: "desk", label: "Desk", icon: "layout-grid", url: b.value.desk }] : []),
]);
const SETTINGS = computed(() => [
	{ tab: "profile", label: "Name and phone", icon: "lucide-user-pen" },
	{ tab: "password", label: "Change password", icon: "lucide-key-round" },
	{ tab: "preferences", label: "Branch, workspace, theme", icon: "lucide-sliders-horizontal", hint: [b.value?.branch, THEMES.find((t) => t.value === theme.value)?.label].filter(Boolean).join(" · ") },
	{ tab: "pinned", label: "Pinned", icon: "lucide-pin", hint: `${(b.value?.pins || []).length}` },
	...(all.value.some((a) => a.key === "settings") ? [{ tab: "pharmacy", label: "Pharmacy settings", icon: "lucide-settings" }] : []),
]);
</script>
