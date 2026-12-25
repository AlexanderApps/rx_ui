<!-- Home: the screens of the workspace the person is in (workspace.js), pinned first, with
     the other workspaces and Everything a tab away (chips on a phone, with what's waiting);
     the other apps (POS, labels, the desk's Rx Home) first. Pin a screen to the sidebar from its
     tile (desktop). -->
<template>
	<PageTop :title="greeting" :subtitle="b?.company">
		<!-- the phone's Start (the tab bar's +) is where to find an action: only Chat here -->
		<template v-if="b?.chat" #mobile>
			<Button variant="ghost" size="md" icon="lucide-message-circle" label="Chat" @click="openChat" />
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<div v-if="isMobile" class="mb-3 text-sm text-ink-gray-5">{{ b?.company }}</div>
		<div v-if="b && !b.actions.length" class="rounded-6 border border-outline-gray-1 bg-surface-base p-5 text-sm text-ink-gray-6">
			Nothing here for you yet. Use the desk for now.
		</div>

		<!-- workspaces: tabs on a computer, chips that scroll on a phone; they stay at the top
		     while the tiles scroll (a line under them once they're stuck) -->
		<div v-if="workspaces.length > 1" ref="sentinel" aria-hidden="true" />
		<div
			v-if="workspaces.length > 1"
			ref="chipRow"
			class="sticky top-0 z-10 mb-2 flex gap-1.5 overflow-x-auto border-b bg-surface-base py-2 transition-colors"
			:class="[isMobile ? '-mx-4 px-4 [scrollbar-width:none]' : '-mx-5 flex-wrap px-5', stuck ? 'border-outline-gray-1' : 'border-transparent', isMobile && more ? '[mask-image:linear-gradient(to_right,#000_82%,transparent)]' : '']"
			@scroll.passive="measure"
			role="tablist"
			aria-label="Workspaces"
		>
			<button
				v-for="w in tabs"
				:key="w.key"
				role="tab"
				:aria-selected="view === w.key"
				class="inline-flex shrink-0 items-center gap-1.5 rounded-full border px-3 text-sm"
				:class="[view === w.key ? 'border-transparent bg-surface-gray-9 text-ink-gray-1' : 'border-outline-gray-2 bg-surface-base text-ink-gray-7 hover:border-outline-gray-3', isMobile ? 'h-9' : 'h-8']"
				@click="choose(w.key)"
			>
				<span :class="[icon(w.icon), 'size-4']" />{{ w.label }}
				<span v-if="w.count" class="rounded-full px-1.5 text-xs tabular-nums" :class="view === w.key ? 'bg-surface-gray-7 text-ink-gray-1' : 'bg-surface-gray-3 text-ink-gray-7'">{{ w.count > 99 ? "99+" : w.count }}</span>
			</button>
		</div>

		<section v-for="g in groups" :key="g.key" class="mb-6">
			<h2 v-if="g.label" class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">{{ g.label }}</h2>
			<div class="grid gap-3 @xl:grid-cols-2 @4xl:grid-cols-3 @6xl:grid-cols-4">
				<div v-for="a in g.actions" :key="a.key" class="rx-home-section group relative" :data-section="(a.section || '').toLowerCase()">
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
import { computed, onBeforeUnmount, ref, watch } from "vue";
import PageTop from "@/components/PageTop.vue";
import { Button, toast } from "frappe-ui";
import { bootNow, isPinned, togglePin } from "@/boot";
import { icon } from "@/icons";
import { isMobile } from "@/screen";
import { counts, inWorkspace, setWorkspace, workspace, workspaces } from "@/workspace";

const b = computed(() => bootNow());
const everything = ref(false);

// the chips are stuck once the line above them has scrolled out of view
const sentinel = ref(null);
const stuck = ref(false);
let seen = null;
watch(sentinel, (el) => {
	seen?.disconnect();
	if (!el || typeof IntersectionObserver === "undefined") return;
	seen = new IntersectionObserver(([e]) => (stuck.value = !e.isIntersecting));
	seen.observe(el);
});
onBeforeUnmount(() => seen?.disconnect());
// a phone: the chips fade out on the right while there are more to scroll to
const chipRow = ref(null);
const more = ref(false);
const measure = () => {
	const el = chipRow.value;
	more.value = !!el && el.scrollLeft + el.clientWidth < el.scrollWidth - 4;
};
watch(chipRow, () => setTimeout(measure, 0));
window.addEventListener("resize", measure);
onBeforeUnmount(() => window.removeEventListener("resize", measure));
const view = computed(() => (everything.value || !workspaces.value.length ? "all" : workspace.value));
const tabs = computed(() => [
	...workspaces.value.map((w) => ({ ...w, count: counts.value[w.key] })),
	{ key: "all", label: "Everything", icon: "layout-grid" },
]);
function choose(key) {
	everything.value = key === "all";
	if (key !== "all") setWorkspace(key);
}

const apps = computed(() => (b.value?.actions || []).filter((a) => a.url));
const pinnedFirst = (list) => {
	const pins = b.value?.pins || [];
	return [...list].sort((x, y) => (pins.indexOf(x.key) + 1 || 99) - (pins.indexOf(y.key) + 1 || 99));
};
// the apps first, then the screens (under their workspace's name once the apps sit above them)
const groups = computed(() => {
	const out = [];
	if (apps.value.length) out.push({ key: "apps", label: "Apps", actions: apps.value });
	if (view.value === "all") {
		const screens = (b.value?.actions || []).filter((a) => !a.url);
		if (!workspaces.value.length) out.push({ key: "screens", label: out.length ? "Screens" : "", actions: screens });
		for (const w of workspaces.value) {
			const mine = screens.filter((a) => (a.spaces || [])[0] === w.key);
			if (mine.length) out.push({ key: w.key, label: w.label, actions: mine });
		}
	} else {
		const here = workspaces.value.find((w) => w.key === view.value);
		out.push({ key: view.value, label: out.length ? here?.label || "Screens" : "", actions: pinnedFirst(inWorkspace(view.value)) });
	}
	return out;
});

async function pin(a) {
	const was = isPinned(a.key);
	try {
		await togglePin(a.key);
		toast.success(was ? `${a.label} unpinned` : `${a.label} pinned to the sidebar`);
	} catch (e) {
		toast.error(e.messages?.[0] || e.message);
	}
}
const openChat = () => window.open(b.value.chat, "_blank", "noopener");

const greeting = computed(() => {
	const h = new Date().getHours();
	const part = h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening";
	const first = (b.value?.full_name || "").split(" ")[0];
	return first ? `${part}, ${first}` : part;
});
</script>
