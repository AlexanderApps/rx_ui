<!-- Phones: who's signed in, the branch they're working at, their workspace, their pinned
     actions (what the + sheet opens with), theme, the other apps, and the way out. -->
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

		<section v-if="(b?.branches || []).length > 1" class="mt-6">
			<h2 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Working at</h2>
			<div class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base" role="radiogroup" aria-label="Working at">
				<button
					v-for="br in b.branches"
					:key="br"
					role="radio"
					:aria-checked="b.branch === br"
					class="flex w-full items-center gap-3 px-4 py-3 text-left text-sm"
					:disabled="busy"
					@click="branch(br)"
				>
					<span class="lucide-map-pin size-4 text-ink-gray-5" />
					<span class="flex-1 text-ink-gray-9">{{ br }}</span>
					<span v-if="b.branch === br" class="lucide-check size-4 text-ink-gray-9" />
				</button>
			</div>
			<p class="mt-1.5 text-xs text-ink-gray-5">New work starts at this branch: its stock, its cost center.</p>
		</section>

		<section v-if="workspaces.length > 1" class="mt-6">
			<h2 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Workspace</h2>
			<div class="grid grid-cols-2 gap-1 rounded-6 bg-surface-gray-2 p-1" role="radiogroup" aria-label="Workspace">
				<button
					v-for="w in workspaces"
					:key="w.key"
					role="radio"
					:aria-checked="workspace === w.key"
					class="flex items-center justify-center gap-1.5 rounded-4 py-2 text-sm"
					:class="workspace === w.key ? 'bg-surface-base text-ink-gray-9 shadow-sm' : 'text-ink-gray-6'"
					@click="setWorkspace(w.key)"
				>
					<span :class="[icon(w.icon), 'size-4']" />{{ w.label }}
				</button>
			</div>
			<p class="mt-1.5 text-xs text-ink-gray-5">What Home and the + button show first. It follows the screen you open, and your computer.</p>
		</section>

		<section class="mt-6">
			<div class="mb-2 flex items-center justify-between">
				<h2 class="text-xs font-medium uppercase tracking-wide text-ink-gray-5">Pinned</h2>
				<button class="text-xs font-medium text-ink-gray-6" :disabled="busy" @click="reset">Reset</button>
			</div>
			<div v-if="!pinned.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-4 text-sm text-ink-gray-5">Nothing pinned: add your daily actions below.</div>
			<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<li v-for="(a, i) in pinned" :key="a.key" class="rx-home-section flex items-center gap-3 px-3 py-2" :data-section="(a.section || '').toLowerCase()">
					<span class="rx-home-icon size-8 shrink-0 grid place-items-center rounded-4"><span :class="[icon(a.icon), 'size-4']" /></span>
					<span class="min-w-0 flex-1 truncate text-sm text-ink-gray-9">{{ a.label }}</span>
					<Button variant="ghost" size="sm" icon="lucide-chevron-up" :label="`Move ${a.label} up`" :disabled="busy || i === 0" @click="move(i, -1)" />
					<Button variant="ghost" size="sm" icon="lucide-chevron-down" :label="`Move ${a.label} down`" :disabled="busy || i === pinned.length - 1" @click="move(i, 1)" />
					<Button variant="ghost" size="sm" icon="lucide-x" :label="`Unpin ${a.label}`" :disabled="busy" @click="unpin(a.key)" />
				</li>
			</ul>
			<button v-if="others.length && pinned.length < MAX" class="mt-2 flex items-center gap-1.5 text-sm font-medium text-ink-gray-7" @click="adding = !adding">
				<span :class="adding ? 'lucide-chevron-up' : 'lucide-plus'" class="size-4" />{{ adding ? "Done adding" : "Add" }}
			</button>
			<ul v-if="adding" class="mt-2 divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<li v-for="a in others" :key="a.key">
					<button class="rx-home-section flex w-full items-center gap-3 px-3 py-2 text-left" :data-section="(a.section || '').toLowerCase()" :disabled="busy || pinned.length >= MAX" @click="pin(a.key)">
						<span class="rx-home-icon size-8 shrink-0 grid place-items-center rounded-4"><span :class="[icon(a.icon), 'size-4']" /></span>
						<span class="min-w-0 flex-1">
							<span class="block truncate text-sm text-ink-gray-9">{{ a.label }}</span>
							<span class="block truncate text-xs text-ink-gray-5">{{ a.section }}</span>
						</span>
						<span class="lucide-pin size-4 text-ink-gray-5" />
					</button>
				</li>
			</ul>
			<p class="mt-1.5 text-xs text-ink-gray-5">The + button opens these; on a computer they're in the sidebar.</p>
		</section>

		<section class="mt-6">
			<h2 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Theme</h2>
			<div class="grid grid-cols-3 gap-1 rounded-6 bg-surface-gray-2 p-1" role="radiogroup" aria-label="Theme">
				<button
					v-for="t in THEMES"
					:key="t.value"
					role="radio"
					:aria-checked="theme === t.value"
					class="flex items-center justify-center gap-1.5 rounded-4 py-2 text-sm"
					:class="theme === t.value ? 'bg-surface-base text-ink-gray-9 shadow-sm' : 'text-ink-gray-6'"
					@click="pickTheme(t.value)"
				>
					<span :class="[t.icon, 'size-4']" />{{ t.label }}
				</button>
			</div>
			<div class="mt-1.5 text-xs text-ink-gray-5">The same as the desk's theme: changing it here changes it there.</div>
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

		<section class="mt-6">
			<h2 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Account</h2>
			<div class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<button class="flex w-full items-center gap-3 px-4 py-3 text-left text-sm text-ink-gray-8" @click="account('profile')">
					<span class="lucide-user-pen size-4 text-ink-gray-6" /><span class="flex-1">Name and phone</span><span class="lucide-chevron-right size-4 text-ink-gray-4" />
				</button>
				<button class="flex w-full items-center gap-3 px-4 py-3 text-left text-sm text-ink-gray-8" @click="account('password')">
					<span class="lucide-key-round size-4 text-ink-gray-6" /><span class="flex-1">Change password</span><span class="lucide-chevron-right size-4 text-ink-gray-4" />
				</button>
			</div>
		</section>
		<AccountDialog v-model:open="accountOpen" :start="accountTab" />

		<div class="mt-6 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
			<button class="flex w-full items-center gap-3 px-4 py-3 text-left text-sm text-ink-red-7" @click="logout">
				<span class="lucide-log-out size-4" />Log out
			</button>
		</div>
	</div>
</template>

<script setup>
import { computed, ref } from "vue";
import { Avatar, Button, toast } from "frappe-ui";
import AccountDialog from "@/components/AccountDialog.vue";
import PageTop from "@/components/PageTop.vue";
import { bootNow, logout, resetPins, savePins, setBranch } from "@/boot";
import { icon } from "@/icons";
import { THEMES, setTheme, theme } from "@/theme";
import { setWorkspace, workspace, workspaces } from "@/workspace";

const MAX = 8; // as rx_ui.api.nav.MAX_PINS
const b = computed(() => bootNow());
const all = computed(() => b.value?.actions || []);
const pinned = computed(() => (b.value?.pins || []).map((k) => all.value.find((a) => a.key === k)).filter(Boolean));
const others = computed(() => all.value.filter((a) => !a.url && !(b.value?.pins || []).includes(a.key)));
const apps = computed(() => [
	...all.value.filter((a) => a.url),
	...(b.value?.home ? [{ key: "rx-home", label: "Rx Home", icon: "layout-grid", url: b.value.home }] : []),
	...(b.value?.desk ? [{ key: "desk", label: "Desk", icon: "layout-grid", url: b.value.desk }] : []),
]);
const adding = ref(false);
const accountOpen = ref(false);
const accountTab = ref("profile");
function account(t) {
	accountTab.value = t;
	accountOpen.value = true;
}
const busy = ref(false);

async function run(fn, done) {
	busy.value = true;
	try {
		await fn();
		if (done) toast.success(done);
	} catch (e) {
		toast.error(e.messages?.[0] || e.message);
	} finally {
		busy.value = false;
	}
}

const keys = () => [...(b.value?.pins || [])];
const pin = (k) => run(() => savePins([...keys(), k]));
const unpin = (k) => run(() => savePins(keys().filter((x) => x !== k)));
function move(i, by) {
	const k = keys();
	[k[i], k[i + by]] = [k[i + by], k[i]];
	run(() => savePins(k));
}
const reset = () => run(resetPins, "Pinned reset to the default");
const branch = (br) => b.value.branch !== br && run(() => setBranch(br), `Working at ${br}`);
const pickTheme = (v) => run(() => setTheme(v));
</script>
