<!-- Phones: who's signed in, and the way to the desk or out. -->
<template>
	<PageTop title="Me" />
	<div class="px-4 py-5">
		<div class="flex items-center gap-3">
			<Avatar :label="b?.full_name" :image="b?.user_image" size="2xl" />
			<div class="min-w-0">
				<div class="truncate text-lg font-semibold text-ink-gray-9">{{ b?.full_name }}</div>
				<div class="truncate text-sm text-ink-gray-5">{{ b?.user }}</div>
				<div class="truncate text-sm text-ink-gray-5">{{ [b?.branch, b?.company].filter(Boolean).join(" · ") }}</div>
			</div>
		</div>
		<div class="mt-6">
			<div class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Theme</div>
			<div class="grid grid-cols-3 gap-1 rounded-6 bg-surface-gray-2 p-1" role="radiogroup" aria-label="Theme">
				<button
					v-for="t in THEMES"
					:key="t.value"
					role="radio"
					:aria-checked="theme === t.value"
					class="flex items-center justify-center gap-1.5 rounded-4 py-2 text-sm"
					:class="theme === t.value ? 'bg-surface-base text-ink-gray-9 shadow-sm' : 'text-ink-gray-6'"
					@click="pick(t.value)"
				>
					<span :class="[t.icon, 'size-4']" />{{ t.label }}
				</button>
			</div>
			<div class="mt-1.5 text-xs text-ink-gray-5">The same as the desk's theme: changing it here changes it there.</div>
		</div>
		<div class="mt-6 divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
			<a :href="b?.home || '/app'" class="flex items-center gap-3 px-4 py-3 text-sm text-ink-gray-8">
				<span class="lucide-layout-grid size-4 text-ink-gray-6" />Rx Home
			</a>
			<a v-if="b?.desk" href="/app" class="flex items-center gap-3 px-4 py-3 text-sm text-ink-gray-8">
				<span class="lucide-external-link size-4 text-ink-gray-6" />Desk
			</a>
			<button class="flex w-full items-center gap-3 px-4 py-3 text-left text-sm text-ink-red-7" @click="logout">
				<span class="lucide-log-out size-4" />Log out
			</button>
		</div>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { Avatar, toast } from "frappe-ui";
import PageTop from "@/components/PageTop.vue";
import { bootNow, logout } from "@/boot";
import { THEMES, setTheme, theme } from "@/theme";

async function pick(v) {
	try {
		await setTheme(v);
	} catch (e) {
		toast.error(e.message);
	}
}

const b = computed(() => bootNow());
</script>
