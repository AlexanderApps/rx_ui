<!-- Desktop search (Ctrl K / ⌘K, or "Find an action" in the sidebar): type to find any
     action: rx_ui's screens and Rx Home's tiles (those open in the desk). Arrow keys move,
     Enter opens, Escape closes. Before anything is typed: the pinned actions. -->
<template>
	<Dialog v-model:open="open" bare size="xl" position="top">
		<div class="overflow-hidden rounded-7 bg-surface-elevation-1">
			<label class="flex h-12 items-center gap-3 border-b border-outline-gray-1 px-4">
				<span class="lucide-search size-4 shrink-0 text-ink-gray-5" />
				<input
					ref="box"
					v-model="txt"
					class="min-w-0 flex-1 border-0 bg-transparent p-0 text-base text-ink-gray-9 shadow-none focus:ring-0"
					placeholder="Find an action"
					aria-label="Find an action"
					role="combobox"
					aria-expanded="true"
					aria-controls="rx-search-list"
					:aria-activedescendant="rows[at] ? `rx-search-${at}` : undefined"
					autocomplete="off"
					@keydown.down.prevent="step(1)"
					@keydown.up.prevent="step(-1)"
					@keydown.enter.prevent="pick(rows[at])"
				/>
				<kbd class="rounded-4 border border-outline-gray-2 px-1.5 text-xs text-ink-gray-5">Esc</kbd>
			</label>
			<div class="max-h-[60vh] overflow-y-auto p-2">
				<div v-if="!txt.trim()" class="px-2 pb-1 pt-1 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Pinned</div>
				<ul v-if="rows.length" id="rx-search-list" ref="list" role="listbox" aria-label="Actions">
					<li
						v-for="(a, i) in rows"
						:id="`rx-search-${i}`"
						:key="a.key"
						role="option"
						:aria-selected="i === at"
						class="rx-home-section flex cursor-pointer items-center gap-3 rounded-4 px-2 py-2"
						:class="i === at ? 'bg-surface-gray-2' : ''"
						:data-section="(a.section || '').toLowerCase()"
						@mousemove="at = i"
						@click="pick(a)"
					>
						<span class="rx-home-icon size-8 shrink-0 grid place-items-center rounded-4"><span :class="[icon(a.icon), 'size-4']" /></span>
						<span class="min-w-0 flex-1">
							<span class="block truncate text-sm text-ink-gray-9">{{ a.label }}</span>
							<span class="block truncate text-xs text-ink-gray-5">{{ [a.section, a.desk ? "In the desk" : null].filter(Boolean).join(" · ") }}</span>
						</span>
						<span v-if="a.url" class="lucide-external-link size-4 shrink-0 text-ink-gray-4" aria-hidden="true" />
						<span v-else-if="i === at" class="lucide-corner-down-left size-4 shrink-0 text-ink-gray-4" aria-hidden="true" />
					</li>
				</ul>
				<p v-else-if="txt.trim()" class="px-2 py-6 text-center text-sm text-ink-gray-5">Nothing called “{{ txt }}”.</p>
				<p v-else class="px-2 py-3 text-sm text-ink-gray-5">Type to find an action, here or in the desk.</p>
			</div>
		</div>
	</Dialog>
</template>

<script setup>
import { computed, nextTick, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { Dialog } from "frappe-ui";
import { bootNow } from "@/boot";
import { icon } from "@/icons";
import { loadRxHome, openAction, search } from "@/search";

const open = defineModel("open", { type: Boolean, default: false });
const router = useRouter();
const txt = ref("");
const at = ref(0);
const box = ref(null);
const list = ref(null);

const pinned = computed(() => {
	const b = bootNow();
	return (b?.pins || []).map((k) => (b?.actions || []).find((a) => a.key === k)).filter(Boolean);
});
const rows = computed(() => (txt.value.trim() ? search(txt.value) : pinned.value));

watch(open, async (o) => {
	if (!o) return;
	txt.value = "";
	at.value = 0;
	loadRxHome();
	await nextTick();
	box.value?.focus();
});
watch(txt, () => (at.value = 0));

function step(by) {
	if (!rows.value.length) return;
	at.value = (at.value + by + rows.value.length) % rows.value.length;
	nextTick(() => list.value?.children[at.value]?.scrollIntoView({ block: "nearest" }));
}

function pick(a) {
	if (!a) return;
	open.value = false;
	openAction(a, router);
}
</script>
