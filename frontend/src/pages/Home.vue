<template>
	<PageTop :title="greeting" :subtitle="b?.company" />
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<div v-if="isMobile" class="mb-4 text-sm text-ink-gray-5">{{ b?.company }}</div>
		<div v-if="b && !b.actions.length" class="rounded-6 border border-outline-gray-1 bg-surface-base p-5 text-sm text-ink-gray-6">
			Nothing here for you yet. Use the desk for now.
		</div>
		<section v-for="g in groups" :key="g.section" class="rx-home-section mb-6" :data-section="g.section.toLowerCase()">
			<h2 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">{{ g.section }}</h2>
			<div class="grid gap-3 @xl:grid-cols-2 @4xl:grid-cols-3 @6xl:grid-cols-4">
				<div v-for="a in g.actions" :key="a.key" class="group relative">
				<component
					:is="a.url ? 'a' : 'RouterLink'"
					v-bind="a.url ? { href: a.url, target: a.new_tab ? '_blank' : undefined, rel: a.new_tab ? 'noopener' : undefined } : { to: '/' + a.key }"
					class="rx-home-tile flex h-full items-center gap-4 rounded-6 border border-outline-gray-1 bg-surface-base p-4"
					:class="a.url ? '' : 'pe-10'"
				>
					<div class="rx-home-icon size-11 shrink-0 grid place-items-center rounded-4">
						<span :class="[icon(a.icon), 'size-5']" />
					</div>
					<div class="min-w-0 flex-1">
						<div class="flex items-center gap-2 font-medium text-ink-gray-9">
							{{ a.label }}
							<span v-if="b?.badges?.[a.key]" class="rx-home-badge" :data-tone="a.tone || 'gray'">{{ b.badges[a.key] > 99 ? "99+" : b.badges[a.key] }}</span>
						</div>
						<div v-if="a.description" class="text-sm text-ink-gray-5">{{ a.description }}</div>
					</div>
					<span v-if="a.new_tab" class="lucide-external-link size-4 shrink-0 text-ink-gray-4" title="Opens in a new tab" />
				</component>
				<!-- pin to the sidebar (beside the link, not in it: a button can't sit inside a link) -->
				<button
					v-if="!a.url && !isMobile"
					type="button"
					class="group/pin absolute end-2 top-2 size-7 grid place-items-center rounded-4 text-ink-gray-5 hover:bg-surface-gray-2 hover:text-ink-gray-9 focus-visible:opacity-100"
					:class="isPinned(a.key) ? 'rx-pin-on' : 'opacity-0 group-hover:opacity-100'"
					:aria-label="isPinned(a.key) ? `Unpin ${a.label}` : `Pin ${a.label} to the sidebar`"
					:aria-pressed="isPinned(a.key)"
					:title="isPinned(a.key) ? 'Pinned to the sidebar: click to unpin' : 'Pin to the sidebar'"
					@click="pin(a)"
				>
					<!-- pinned: a pin in the section's colour (crossed out under the pointer: unpin) -->
					<template v-if="isPinned(a.key)">
						<span class="lucide-pin size-4 group-hover/pin:hidden group-focus-visible/pin:hidden" />
						<span class="lucide-pin-off hidden size-4 group-hover/pin:block group-focus-visible/pin:block" />
					</template>
					<span v-else class="lucide-pin size-4" />
				</button>
				</div>
			</div>
		</section>
	</div>
</template>

<script setup>
import { computed } from "vue";
import PageTop from "@/components/PageTop.vue";
import { toast } from "frappe-ui";
import { bootNow, isPinned, togglePin } from "@/boot";
import { icon } from "@/icons";
import { isMobile } from "@/screen";
import { groupActions } from "@/sections";

const b = computed(() => bootNow());
const groups = computed(() => groupActions(b.value));
async function pin(a) {
	const was = isPinned(a.key);
	try {
		await togglePin(a.key);
		toast.success(was ? `${a.label} unpinned` : `${a.label} pinned to the sidebar`);
	} catch (e) {
		toast.error(e.messages?.[0] || e.message);
	}
}

const greeting = computed(() => {
	const h = new Date().getHours();
	const part = h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening";
	const first = (b.value?.full_name || "").split(" ")[0];
	return first ? `${part}, ${first}` : part;
});
</script>

<style>
/* Rx Home's colours (rx_setup page/rx_home/rx_home.css): one accent per section for the
   icon, its background and the outline on hover; badges by tone. */
.rx-home-section {
	--rx-accent: var(--gray-600);
	--rx-accent-bg: var(--gray-100);
}
.rx-home-section[data-section="sell"] {
	--rx-accent: var(--green-600);
	--rx-accent-bg: var(--green-50);
}
.rx-home-section[data-section="buy"] {
	--rx-accent: var(--orange-600);
	--rx-accent-bg: var(--orange-50);
}
.rx-home-section[data-section="accounts"] {
	--rx-accent: var(--cyan-600);
	--rx-accent-bg: var(--cyan-50);
}
.rx-home-section[data-section="reports"] {
	--rx-accent: var(--pink-600);
	--rx-accent-bg: var(--pink-50);
}
.rx-home-section[data-section="stock"] {
	--rx-accent: var(--blue-600);
	--rx-accent-bg: var(--blue-50);
}
.rx-home-section[data-section="items"] {
	--rx-accent: var(--purple-600);
	--rx-accent-bg: var(--purple-50);
}
[data-theme="dark"] .rx-home-section {
	--rx-accent-bg: var(--gray-800);
}
[data-theme="dark"] .rx-home-section[data-section="manage"] {
	--rx-accent: var(--gray-400);
}
.rx-home-tile {
	transition: border-color 0.15s, box-shadow 0.15s, transform 0.15s;
}
.rx-home-tile:hover,
.rx-home-tile:focus-visible {
	border-color: var(--rx-accent);
	box-shadow: var(--shadow-sm, 0 1px 2px rgb(0 0 0 / 0.06));
	transform: translateY(-1px);
	outline: none;
}
.rx-pin-on {
	color: var(--rx-accent);
}
.rx-home-icon {
	background: var(--rx-accent-bg);
	color: var(--rx-accent);
}
</style>
