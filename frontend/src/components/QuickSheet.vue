<!-- The phone's + : a sheet to start something. The person's pinned actions as tiles (in
     their section's colour), then the rest of their workspace's (workspace.js), a box to
     find any action by name (rx_ui's and Rx Home's, search.js), and the way to the full
     list (Home). Picking one closes the sheet and opens it. -->
<template>
	<BottomSheet v-model:open="open" title="Start">
		<div class="px-4 pb-[max(1rem,env(safe-area-inset-bottom))]">
			<label class="flex h-10 items-center gap-2 rounded-4 border border-outline-gray-2 bg-surface-base px-3 focus-within:border-outline-gray-4">
				<span class="lucide-search size-4 shrink-0 text-ink-gray-5" />
				<input
					v-model="txt"
					type="search"
					class="min-w-0 flex-1 border-0 bg-transparent p-0 text-base shadow-none focus:ring-0"
					placeholder="Find an action"
					aria-label="Find an action"
					autocomplete="off"
				/>
			</label>

			<template v-if="!txt.trim()">
				<div v-if="pinned.length" class="mt-4 grid grid-cols-2 gap-2">
					<button v-for="a in pinned" :key="a.key" class="rx-home-section text-left" :data-section="(a.section || '').toLowerCase()" @click="go(a)">
						<span class="rx-home-tile flex h-full items-center gap-3 rounded-6 border border-outline-gray-1 bg-surface-base p-3">
							<span class="rx-home-icon size-9 shrink-0 grid place-items-center rounded-4"><span :class="[icon(a.icon), 'size-4']" /></span>
							<span class="min-w-0 flex-1 text-sm font-medium leading-tight text-ink-gray-9">{{ a.label }}</span>
						</span>
					</button>
				</div>
				<p v-else class="mt-4 text-sm text-ink-gray-5">Nothing pinned yet: choose your daily actions under Me.</p>
				<template v-if="rest.length">
					<div class="mb-2 mt-4 text-xs font-medium uppercase tracking-wide text-ink-gray-5">{{ current?.label }}</div>
					<div class="grid grid-cols-2 gap-2">
						<button v-for="a in rest" :key="a.key" class="rx-home-section text-left" :data-section="(a.section || '').toLowerCase()" @click="go(a)">
							<span class="rx-home-tile flex h-full items-center gap-3 rounded-6 border border-outline-gray-1 bg-surface-base p-3">
								<span class="rx-home-icon size-9 shrink-0 grid place-items-center rounded-4"><span :class="[icon(a.icon), 'size-4']" /></span>
								<span class="min-w-0 flex-1 text-sm font-medium leading-tight text-ink-gray-9">{{ a.label }}</span>
							</span>
						</button>
					</div>
				</template>
				<button class="mt-3 flex w-full items-center gap-2 rounded-4 px-1 py-2 text-sm font-medium text-ink-gray-7" @click="go({ key: '' })">
					<span class="lucide-layout-grid size-4" />Everything you can do
					<span class="lucide-chevron-right ms-auto size-4 text-ink-gray-4" />
				</button>
			</template>

			<template v-else>
				<ul v-if="found.length" class="mt-3 divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
					<li v-for="a in found" :key="a.key">
						<button class="rx-home-section flex w-full items-center gap-3 px-3 py-2.5 text-left" :data-section="(a.section || '').toLowerCase()" @click="go(a)">
							<span class="rx-home-icon size-8 shrink-0 grid place-items-center rounded-4"><span :class="[icon(a.icon), 'size-4']" /></span>
							<span class="min-w-0 flex-1">
								<span class="block truncate text-sm text-ink-gray-9">{{ a.label }}</span>
								<span class="block truncate text-xs text-ink-gray-5">{{ [a.section, a.desk ? "In the desk" : null].filter(Boolean).join(" · ") }}</span>
							</span>
							<span v-if="a.url" class="lucide-external-link size-4 text-ink-gray-4" aria-hidden="true" />
						</button>
					</li>
				</ul>
				<p v-else class="mt-4 text-sm text-ink-gray-5">Nothing called “{{ txt }}”.</p>
			</template>
		</div>
	</BottomSheet>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { BottomSheet } from "frappe-ui";
import { bootNow } from "@/boot";
import { icon } from "@/icons";
import { loadRxHome, openAction, search } from "@/search";
import { current, inWorkspace, workspace } from "@/workspace";

const open = defineModel("open", { type: Boolean, default: false });
const router = useRouter();
const txt = ref("");
watch(open, (o) => (o ? loadRxHome() : (txt.value = "")));

const b = computed(() => bootNow());
const all = computed(() => b.value?.actions || []);
const pinned = computed(() => (b.value?.pins || []).map((k) => all.value.find((a) => a.key === k)).filter(Boolean));
const rest = computed(() => (workspace.value ? inWorkspace(workspace.value).filter((a) => !(b.value?.pins || []).includes(a.key)) : []));
// rx_ui's screens and the rest of Rx Home's tiles (search.js)
const found = computed(() => search(txt.value));

function go(a) {
	open.value = false;
	if (a.key === "") router.push("/");
	else openAction(a, router);
}
</script>
