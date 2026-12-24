<!-- Settings → Pinned: the person's daily actions (the sidebar on a computer, the + sheet on a
     phone): order, unpin, add, reset to the default. -->
<template>
	<SettingsHeader title="Pinned" :description="`Your daily actions: in the sidebar on a computer, behind + on a phone. Up to ${MAX}.`">
		<template #actions>
			<Button variant="ghost" size="sm" :disabled="busy" @click="run(resetPins, 'Pinned reset to the default')">Reset</Button>
		</template>
	</SettingsHeader>
	<SettingsBody>
		<div v-if="!pinned.length" class="rounded-6 border border-outline-gray-1 px-4 py-4 text-sm text-ink-gray-5">Nothing pinned: add your daily actions below.</div>
		<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1">
			<li v-for="(a, i) in pinned" :key="a.key" class="rx-home-section flex items-center gap-3 px-3 py-2" :data-section="(a.section || '').toLowerCase()">
				<span class="rx-home-icon grid size-8 shrink-0 place-items-center rounded-4"><span :class="[icon(a.icon), 'size-4']" /></span>
				<span class="min-w-0 flex-1 truncate text-sm text-ink-gray-9">{{ a.label }}</span>
				<Button variant="ghost" size="sm" icon="lucide-chevron-up" :label="`Move ${a.label} up`" :disabled="busy || i === 0" @click="move(i, -1)" />
				<Button variant="ghost" size="sm" icon="lucide-chevron-down" :label="`Move ${a.label} down`" :disabled="busy || i === pinned.length - 1" @click="move(i, 1)" />
				<Button variant="ghost" size="sm" icon="lucide-x" :label="`Unpin ${a.label}`" :disabled="busy" @click="unpin(a.key)" />
			</li>
		</ul>
		<template v-if="others.length && pinned.length < MAX">
			<h3 class="mb-2 mt-5 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Add</h3>
			<ul class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1">
				<li v-for="a in others" :key="a.key">
					<button class="rx-home-section flex w-full items-center gap-3 px-3 py-2 text-left hover:bg-surface-gray-1" :data-section="(a.section || '').toLowerCase()" :disabled="busy" @click="pin(a.key)">
						<span class="rx-home-icon grid size-8 shrink-0 place-items-center rounded-4"><span :class="[icon(a.icon), 'size-4']" /></span>
						<span class="min-w-0 flex-1">
							<span class="block truncate text-sm text-ink-gray-9">{{ a.label }}</span>
							<span class="block truncate text-xs text-ink-gray-5">{{ a.section }}</span>
						</span>
						<span class="lucide-pin size-4 text-ink-gray-5" />
					</button>
				</li>
			</ul>
		</template>
	</SettingsBody>
</template>

<script setup>
import { computed, ref } from "vue";
import { Button, SettingsBody, SettingsHeader, toast } from "frappe-ui";
import { bootNow, resetPins, savePins } from "@/boot";
import { icon } from "@/icons";

const MAX = 8; // as rx_ui.api.nav.MAX_PINS
const b = computed(() => bootNow());
const all = computed(() => b.value?.actions || []);
const pinned = computed(() => (b.value?.pins || []).map((k) => all.value.find((a) => a.key === k)).filter(Boolean));
const others = computed(() => all.value.filter((a) => !a.url && !(b.value?.pins || []).includes(a.key)));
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
</script>
