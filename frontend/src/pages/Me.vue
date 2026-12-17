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
		<div class="mt-6 divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-2 bg-surface-base">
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
import { Avatar } from "frappe-ui";
import PageTop from "@/components/PageTop.vue";
import { bootNow, logout } from "@/boot";

const b = computed(() => bootNow());
</script>
