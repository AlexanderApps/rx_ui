<!-- /generics: generics and WHO ATC codes (rx_setup, through rx_ui.api.generics). Generics:
     search, with / without a code, off; how many items use each (open one to see them); add
     or change one. Codes to fill: generics without a code with rx_setup's suggestion; tick and
     set. ATC lookup: by code or substance, or browse a group; a code shows the generics and
     items here that carry it. Each tab loads when opened. -->
<template>
	<PageTop title="Generics and ATC codes" subtitle="Active ingredients, strengths, WHO codes" back="/">
		<template #actions>
			<a href="/app/rx-generic" title="In the desk"><Button variant="ghost" size="sm" icon-left="lucide-external-link">In the desk</Button></a>
			<Button v-if="o?.can_edit && tab === 'generics'" variant="solid" size="sm" icon-left="lucide-plus" @click="edit(null)">Add generic</Button>
		</template>
		<template #mobile>
			<a href="/app/rx-generic"><Button variant="ghost" size="md" icon="lucide-external-link" label="In the desk" /></a>
			<Button v-if="o?.can_edit && tab === 'generics'" variant="ghost" size="md" icon="lucide-plus" label="Add generic" @click="edit(null)" />
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<StickyBar class="mb-4">
			<Tabs :key="String(!o || o.can_edit)" :model-value="tab" @update:model-value="go">
				<TabList class="overflow-x-auto [scrollbar-width:none]">
					<TabTrigger value="generics" label="Generics" icon-left="lucide-pill">
						<template #suffix><span v-if="o" class="ms-1 text-xs tabular-nums text-ink-gray-5">{{ o.counts.all }}</span></template>
					</TabTrigger>
					<TabTrigger v-if="!o || o.can_edit" value="fill" label="Codes to fill" icon-left="lucide-wand-sparkles">
						<template #suffix><span v-if="o?.counts.uncoded" class="ms-1 rounded-full bg-surface-amber-2 px-1.5 text-xs tabular-nums text-ink-amber-8">{{ o.counts.uncoded }}</span></template>
					</TabTrigger>
					<TabTrigger value="atc" label="ATC lookup" icon-left="lucide-book-open" />
				</TabList>
			</Tabs>
		</StickyBar>
		<ErrorNote v-if="error" :text="error" class="mb-3" />

		<!-- GENERICS -->
		<template v-if="tab === 'generics'">
			<StickyBar>
				<label class="mb-3 flex h-9 items-center gap-2 rounded-4 border border-outline-gray-2 bg-surface-base px-3">
					<span class="lucide-search size-4 shrink-0 text-ink-gray-5" />
					<input v-model="txt" type="search" class="min-w-0 flex-1 border-0 bg-transparent p-0 text-sm shadow-none focus:ring-0" placeholder="Generic, ingredient or ATC code" aria-label="Find a generic" @input="later" />
				</label>
				<div v-if="o" class="mb-3 rx-chips flex flex-wrap gap-1.5">
					<button v-for="sh in SHOW" :key="sh.k" type="button" :data-empty="!o.counts[sh.k || 'all']" class="inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs" :class="show === sh.k ? 'border-transparent bg-surface-gray-9 text-ink-gray-1' : 'border-outline-gray-2 text-ink-gray-7'" @click="show = sh.k; load()">
						{{ sh.l }}<span class="tabular-nums opacity-70">{{ o.counts[sh.k || "all"] }}</span>
					</button>
				</div>
			</StickyBar>
			<ListSkeleton v-if="!o && !error" class="mt-2" />
			<template v-else-if="o">
				<div v-if="!o.rows.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">{{ txt || show ? "No generic matches." : "No generics yet. A generic is an active ingredient and strength (e.g. Amlodipine 10mg); items with the same generic can replace each other." }}</div>
				<ul v-else class="relative divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
					<RxLoader cover :show="loading" compact />
					<li v-for="r in o.rows" :key="r.name">
						<div class="flex items-center gap-2 px-4 py-2.5">
							<button type="button" class="min-w-0 flex-1 text-start" :aria-expanded="!!shown[r.name]" @click="toggle(r)">
								<div class="flex flex-wrap items-center gap-2">
									<span class="text-sm text-ink-gray-9">{{ r.name }}</span>
									<Badge v-if="r.disabled" theme="gray" label="Off" />
									<Badge v-if="r.dosage_form" theme="gray" :label="r.dosage_form + (r.interchangeable_forms ? ' or other forms' : '')" />
								</div>
								<div class="truncate text-xs text-ink-gray-5">
									<span v-if="r.atc_code" class="font-mono">{{ r.atc_code }}</span><span v-else class="text-ink-amber-7">No ATC code</span><template v-if="r.substance"> · {{ r.substance }}</template> · {{ r.item_count }} item{{ r.item_count === 1 ? "" : "s" }}
								</div>
							</button>
							<Button v-if="o.can_edit" variant="ghost" size="sm" icon="lucide-pencil" :label="`Change ${r.name}`" @click="edit(r)" />
						</div>
						<div v-if="shown[r.name]" class="border-t border-outline-gray-1 bg-surface-gray-1 px-4 py-2">
							<RxLoader v-if="shown[r.name] === true" compact />
							<p v-else-if="!shown[r.name].length" class="py-1 text-xs text-ink-gray-5">No item uses it yet (Item → Generic Name).</p>
							<ul v-else class="space-y-1">
								<li v-for="it in shown[r.name]" :key="it.item_code" class="flex items-center gap-2 text-sm">
									<RouterLink :to="{ path: '/lookup', query: { item: it.item_code } }" class="min-w-0 flex-1 truncate text-ink-gray-8 hover:underline">{{ it.item_name }}</RouterLink>
									<span class="shrink-0 text-xs text-ink-gray-5">{{ [it.dosage_form, it.atc_code].filter(Boolean).join(" · ") }}</span>
								</li>
							</ul>
						</div>
					</li>
				</ul>
				<div v-if="o.more" class="mt-3 flex justify-end">
					<Button variant="subtle" size="sm" :loading="loading" @click="load(true)">Show more</Button>
				</div>
			</template>
		</template>

		<!-- CODES TO FILL -->
		<template v-else-if="tab === 'fill'">
			<ListSkeleton v-if="!fill" :rows="6" end="none" />
			<div v-else-if="!fill.rows.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">Every generic has an ATC code.</div>
			<template v-else>
				<p class="mb-3 text-xs text-ink-gray-5">{{ fill.total }} generic{{ fill.total === 1 ? "" : "s" }} without a code. Rx Setup suggests one from the WHO list; check it, pick where a substance has a code per use, and set. Items with the generic and no code get it too.</p>
				<ul class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
					<li v-for="r in fill.rows" :key="r.generic" class="flex flex-wrap items-center gap-x-3 gap-y-2 px-4 py-2.5">
						<div class="min-w-[12rem] flex-1">
							<div class="text-sm text-ink-gray-9">{{ r.generic }}</div>
							<div class="text-xs" :class="r.how === 'none' ? 'text-ink-gray-5' : r.how === 'group' || r.choose ? 'text-ink-amber-7' : 'text-ink-gray-5'">{{ r.note || HOW[r.how] }}</div>
						</div>
						<div v-if="r.options.length" class="w-full @2xl:w-80"><Choice v-model="picks[r.generic]" :options="[{ value: '', label: 'Leave for now' }, ...r.options]" label="ATC code" /></div>
						<span v-else class="text-xs text-ink-gray-4">Set it on the generic</span>
					</li>
				</ul>
				<div class="sticky bottom-0 mt-3 flex flex-wrap items-center justify-between gap-2 rounded-6 border border-outline-gray-1 bg-surface-base p-2 shadow-sm">
					<Button v-if="fill.more" variant="subtle" size="sm" @click="loadFill(true)">Show more</Button>
					<span class="flex-1 px-1 text-sm text-ink-gray-7">{{ chosen.length }} to set</span>
					<Button variant="solid" size="md" icon-left="lucide-check" :loading="busy" :disabled="!chosen.length" @click="setCodes">Set {{ chosen.length || "" }} code{{ chosen.length === 1 ? "" : "s" }}</Button>
				</div>
			</template>
		</template>

		<!-- ATC LOOKUP -->
		<template v-else-if="tab === 'atc'">
			<StickyBar>
				<label class="mb-3 flex h-9 items-center gap-2 rounded-4 border border-outline-gray-2 bg-surface-base px-3">
					<span class="lucide-search size-4 shrink-0 text-ink-gray-5" />
					<input v-model="atxt" type="search" class="min-w-0 flex-1 border-0 bg-transparent p-0 text-sm shadow-none focus:ring-0" placeholder="Code or substance, e.g. N02BE01, paracetamol, aspirin" aria-label="Find an ATC code" @input="laterAtc" />
				</label>
			</StickyBar>
			<div v-if="!atxt" class="mb-3 rx-chips flex flex-wrap gap-1.5">
				<button v-for="g in GROUPS" :key="g[0]" type="button" class="rounded-full border px-2.5 py-0.5 text-xs" :class="group[0] === g[0] ? 'border-transparent bg-surface-gray-9 text-ink-gray-1' : 'border-outline-gray-2 text-ink-gray-7'" :title="g[1]" @click="browse(g[0])"><span class="font-mono">{{ g[0] }}</span> {{ g[1] }}</button>
			</div>
			<div v-if="code" class="mb-3 rounded-6 border border-outline-gray-1 bg-surface-base p-4">
				<div class="flex items-start gap-2">
					<div class="min-w-0 flex-1">
						<div class="flex flex-wrap items-baseline gap-2"><span class="font-mono text-sm text-ink-gray-9">{{ code.code.code }}</span><span class="text-sm font-medium text-ink-gray-9">{{ code.code.substance || code.code.group }}</span></div>
						<div class="text-xs text-ink-gray-5">{{ code.code.detail || (code.code.covers ? `${code.code.covers} substances under it` : "") }}</div>
						<div v-if="code.code.others?.length" class="mt-1 text-xs text-ink-gray-6">Also coded for other uses: <button v-for="c in code.code.others" :key="c" type="button" class="me-1 font-mono underline" @click="open(c)">{{ c }}</button></div>
					</div>
					<Button variant="ghost" size="sm" icon="lucide-x" label="Close" @click="code = null" />
				</div>
				<div class="mt-3 grid gap-3 @2xl:grid-cols-2">
					<div>
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Generics here</span>
						<p v-if="!code.generics.length" class="text-xs text-ink-gray-5">None.</p>
						<ul v-else class="space-y-0.5 text-sm text-ink-gray-8"><li v-for="g in code.generics" :key="g">{{ g }}</li></ul>
					</div>
					<div>
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Items here</span>
						<p v-if="!code.items.length" class="text-xs text-ink-gray-5">None.</p>
						<ul v-else class="space-y-0.5 text-sm"><li v-for="it in code.items" :key="it.item_code"><RouterLink :to="{ path: '/lookup', query: { item: it.item_code } }" class="text-ink-gray-8 hover:underline">{{ it.item_name }}</RouterLink></li></ul>
					</div>
				</div>
			</div>
			<RxLoader v-if="atcLoading" compact />
			<ul v-else-if="look?.subgroups?.length" class="grid gap-2 @2xl:grid-cols-2">
				<li v-for="sg in look.subgroups" :key="sg.code">
					<button type="button" class="block w-full rounded-6 border border-outline-gray-1 bg-surface-base px-3 py-2 text-start hover:bg-surface-gray-1" @click="browse(sg.code)">
						<div class="flex items-baseline justify-between gap-2"><span class="font-mono text-sm text-ink-gray-9">{{ sg.code }}</span><span class="text-xs tabular-nums text-ink-gray-5">{{ sg.count }}</span></div>
						<div class="truncate text-xs text-ink-gray-5">{{ sg.sample }}</div>
					</button>
				</li>
			</ul>
			<template v-else-if="look?.rows?.length">
				<button v-if="group.length === 3 && !atxt" type="button" class="mb-2 inline-flex items-center gap-1 text-xs text-ink-gray-6 hover:text-ink-gray-9" @click="browse(group[0])"><span class="lucide-chevron-left size-3.5" />{{ group[0] }}</button>
				<ul class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
					<li v-for="r in look.rows" :key="r.code">
						<button type="button" class="flex w-full items-center gap-3 px-4 py-2 text-start hover:bg-surface-gray-1" @click="open(r.code)">
							<span class="w-20 shrink-0 font-mono text-sm text-ink-gray-9">{{ r.code }}</span>
							<span class="min-w-0 flex-1 truncate text-sm text-ink-gray-8">{{ r.substance }}</span>
							<span class="hidden shrink-0 text-xs text-ink-gray-5 sm:block">{{ r.detail }}</span>
						</button>
					</li>
				</ul>
			</template>
			<p v-else-if="atxt && look" class="py-6 text-center text-sm text-ink-gray-5">Nothing in the WHO list matches.</p>
			<p v-else-if="!group" class="text-xs text-ink-gray-5">The WHO ATC list that comes with Rx Setup: search, or pick a group to browse.</p>
		</template>
	</div>
	<GenericDialog v-model:open="dlg" :row="editing" :forms="o?.forms || []" @saved="afterSave" />
</template>

<script setup>
import StickyBar from "@/components/StickyBar.vue";
import { computed, reactive, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Badge, Button, TabList, Tabs, TabTrigger, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import GenericDialog from "@/components/GenericDialog.vue";
import PageTop from "@/components/PageTop.vue";
import RxLoader from "@/components/RxLoader.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { api, errorText } from "@/api";

const SHOW = [
	{ k: "", l: "All" },
	{ k: "uncoded", l: "No ATC code" },
	{ k: "off", l: "Off" },
];
const HOW = { exact: "WHO substance found", synonym: "Found by its other name", salt: "Found without the salt", combination: "Combination found", group: "A weaker match: check it", none: "No match" };
const GROUPS = [["A", "Alimentary"], ["B", "Blood"], ["C", "Cardiovascular"], ["D", "Dermatological"], ["G", "Genito-urinary"], ["H", "Hormones"], ["J", "Anti-infectives"], ["L", "Antineoplastic"], ["M", "Musculo-skeletal"], ["N", "Nervous system"], ["P", "Antiparasitic"], ["R", "Respiratory"], ["S", "Sensory organs"], ["V", "Various"]];
const route = useRoute();
const router = useRouter();
const tab = ref(["fill", "atc"].includes(route.query.tab) ? route.query.tab : "generics");
const o = ref(null);
const fill = ref(null);
const look = ref(null);
const code = ref(null);
const error = ref("");
const loading = ref(false);
const atcLoading = ref(false);
const busy = ref(false);
const txt = ref("");
const atxt = ref("");
const show = ref("");
const group = ref("");
const shown = reactive({});
const picks = reactive({});
const dlg = ref(false);
const editing = ref(null);
let timer = null;

const chosen = computed(() => Object.entries(picks).filter(([, c]) => c));

function go(k) {
	tab.value = k;
	router.replace({ query: k === "generics" ? {} : { tab: k } });
	enter();
}
function later() {
	clearTimeout(timer);
	timer = setTimeout(() => load(), 300);
}
function laterAtc() {
	clearTimeout(timer);
	timer = setTimeout(searchAtc, 300);
}

async function load(more = false) {
	loading.value = true;
	error.value = "";
	try {
		const r = await api("rx_ui.api.generics.overview", { txt: txt.value || null, show: show.value || null, start: more ? o.value.rows.length : 0 });
		o.value = more ? { ...r, rows: [...o.value.rows, ...r.rows] } : r;
	} catch (e) {
		error.value = errorText(e);
	} finally {
		loading.value = false;
	}
}

async function loadFill(more = false) {
	try {
		const r = await api("rx_ui.api.generics.to_fill", { start: more ? fill.value.rows.length : 0 });
		fill.value = more ? { ...r, rows: [...fill.value.rows, ...r.rows] } : r;
		for (const row of r.rows) if (!(row.generic in picks)) picks[row.generic] = row.options.length === 1 && row.how !== "group" ? row.options[0].value : "";
	} catch (e) {
		error.value = errorText(e);
	}
}

async function setCodes() {
	busy.value = true;
	try {
		const r = await api("rx_ui.api.generics.set_codes", { choices: Object.fromEntries(chosen.value) });
		toast.success(`${r.generics} code${r.generics === 1 ? "" : "s"} set${r.items ? `, ${r.items} item${r.items === 1 ? "" : "s"} too` : ""}`);
		for (const k of Object.keys(picks)) delete picks[k];
		await Promise.all([loadFill(), load()]);
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}

async function browse(g) {
	group.value = g;
	code.value = null;
	atcLoading.value = true;
	try {
		look.value = await api("rx_ui.api.generics.lookup", { group: g });
	} catch (e) {
		error.value = errorText(e);
	} finally {
		atcLoading.value = false;
	}
}

async function searchAtc() {
	code.value = null;
	if (!atxt.value.trim()) {
		look.value = null;
		group.value = "";
		return;
	}
	atcLoading.value = true;
	try {
		look.value = await api("rx_ui.api.generics.lookup", { txt: atxt.value });
	} catch (e) {
		error.value = errorText(e);
	} finally {
		atcLoading.value = false;
	}
}

async function open(c) {
	try {
		code.value = await api("rx_ui.api.generics.code", { code: c });
		window.scrollTo({ top: 0, behavior: "smooth" });
	} catch (e) {
		error.value = errorText(e);
	}
}

async function toggle(r) {
	if (shown[r.name]) {
		delete shown[r.name];
		return;
	}
	shown[r.name] = true;
	try {
		shown[r.name] = await api("rx_ui.api.generics.items_of", { generic: r.name });
	} catch (e) {
		delete shown[r.name];
		error.value = errorText(e);
	}
}

function edit(r) {
	editing.value = r;
	dlg.value = true;
}

function afterSave() {
	fill.value = null;
	load();
}

function enter() {
	if (tab.value === "fill" && !fill.value) loadFill();
}

load();
enter();
</script>
