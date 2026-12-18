<!-- /todo: work waiting for the person, in one list (rx_ui.api.nav.todo): drafts to
     finish, transfers arriving and requests to send, open stock counts, expired stock, and
     Rx Home's counts (refills due, orders to approve, deliveries...). Each row opens where
     it's cleared; Rx Home's open in the desk. -->
<template>
	<PageTop title="To do" subtitle="Work waiting for you" back="/" />
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<RxLoader v-if="!items && !error" />
		<div v-else-if="items && !items.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-10 text-center">
			<div class="mx-auto mb-3 size-12 grid place-items-center rounded-full bg-surface-green-2"><span class="lucide-check size-6 text-ink-green-7" /></div>
			<div class="text-base font-medium text-ink-gray-9">Nothing waiting</div>
			<div class="mt-1 text-sm text-ink-gray-5">Transfers, counts, expired stock and orders to approve show up here.</div>
		</div>
		<ul v-else-if="items" class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
			<li v-for="i in items" :key="i.key">
				<component :is="i.to ? 'RouterLink' : 'a'" v-bind="i.to ? { to: i.to } : { href: i.url }" class="flex items-center gap-3 px-4 py-3 hover:bg-surface-gray-1">
					<div class="rx-todo-icon size-9 shrink-0 grid place-items-center rounded-4" :data-tone="i.tone">
						<span :class="[icon(i.icon), 'size-4']" />
					</div>
					<div class="min-w-0 flex-1">
						<div class="truncate text-sm font-medium text-ink-gray-9">{{ i.label }}</div>
						<div v-if="i.title || i.url" class="truncate text-xs text-ink-gray-5">{{ [i.title, i.url ? "Opens in the desk" : null].filter(Boolean).join(" · ") }}</div>
					</div>
					<span class="rx-home-badge" :data-tone="i.tone">{{ i.count > 99 ? "99+" : i.count }}</span>
					<span :class="i.url ? 'lucide-external-link' : 'lucide-chevron-right'" class="size-4 shrink-0 text-ink-gray-4" aria-hidden="true" />
				</component>
			</li>
		</ul>
	</div>
</template>

<script setup>
import RxLoader from "@/components/RxLoader.vue";
import { onMounted, ref } from "vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import { api, errorText } from "@/api";
import { bootNow } from "@/boot";
import { icon } from "@/icons";

const items = ref(null);
const error = ref("");

onMounted(async () => {
	try {
		const got = await api("rx_ui.api.nav.todo");
		items.value = got.items;
		const b = bootNow();
		if (b) b.todo = got.count; // the sidebar's number follows what's shown here
	} catch (e) {
		error.value = errorText(e);
	}
});
</script>

<style>
/* the row's icon in its tone (Rx Home's badge colours) */
.rx-todo-icon {
	color: var(--gray-600);
	background: var(--gray-100);
}
.rx-todo-icon[data-tone="red"] {
	color: var(--red-600);
	background: var(--red-50);
}
.rx-todo-icon[data-tone="orange"] {
	color: var(--orange-600);
	background: var(--orange-50);
}
.rx-todo-icon[data-tone="blue"] {
	color: var(--blue-600);
	background: var(--blue-50);
}
.rx-todo-icon[data-tone="green"] {
	color: var(--green-600);
	background: var(--green-50);
}
[data-theme="dark"] .rx-todo-icon {
	background: var(--gray-800);
}
</style>
