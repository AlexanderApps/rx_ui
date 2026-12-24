<!-- /lists/<kind> (Settings → Set up → Groups and brands): item, customer and supplier groups
     (trees), brands and manufacturers (rx_ui.api.masters). Add, rename, move under another
     group, switch off (hidden from pickers; what uses it keeps it), delete what nothing uses.
     Each row says how many records use it; what Rx Setup looks after is marked and left to it. -->
<template>
	<PageTop title="Groups and brands" :subtitle="d ? d.label : 'Groups, brands and manufacturers'" back="/">
		<template #actions>
			<a v-if="d" :href="d.desk_url"><Button variant="ghost" size="sm" icon-left="lucide-external-link">In the desk</Button></a>
			<Button v-if="d?.can_add" variant="solid" size="sm" icon-left="lucide-plus" @click="edit(null)">{{ addLabel }}</Button>
		</template>
		<template #mobile>
			<Button v-if="d?.can_add" variant="ghost" size="md" icon="lucide-plus" :label="addLabel" @click="edit(null)" />
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<PageTabs v-if="tabs.length > 1" :model-value="kind" :tabs="tabs" label="Lists" @update:model-value="(k) => router.replace(`/lists/${k}`)" />
		<StickyBar>
			<div class="mb-3 flex flex-wrap items-center gap-2">
				<label class="flex h-9 min-w-[12rem] flex-1 items-center gap-2 rounded-4 border border-outline-gray-2 bg-surface-base px-3">
					<span class="lucide-search size-4 shrink-0 text-ink-gray-5" />
					<input v-model="txt" type="search" class="min-w-0 flex-1 border-0 bg-transparent p-0 text-sm shadow-none focus:ring-0" :placeholder="`Find in ${(d?.label || '').toLowerCase()}`" aria-label="Find" />
				</label>
				<label v-if="d?.can_off" class="flex items-center gap-2 text-sm text-ink-gray-7">
					<input v-model="showOff" type="checkbox" class="rounded-2" /> Show switched off<span v-if="offCount" class="tabular-nums text-ink-gray-5">({{ offCount }})</span>
				</label>
			</div>
		</StickyBar>
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<ListSkeleton v-if="!d && !error" :rows="8" end="none" />
		<template v-else-if="d">
			<div v-if="!shown.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">{{ txt ? "Nothing matches." : "Nothing here yet." }}</div>
			<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<li v-for="r in shown" :key="r.name" class="flex items-center gap-2 px-4 py-2" :class="r.disabled ? 'opacity-60' : ''">
					<span :style="{ width: `${(txt ? 0 : r.depth) * 1.25}rem` }" class="shrink-0" />
					<span :class="[d.tree ? (r.is_group ? 'lucide-folder' : 'lucide-tag') : 'lucide-dot', 'size-4 shrink-0 text-ink-gray-5']" />
					<span class="min-w-0 flex-1">
						<span class="flex flex-wrap items-center gap-1.5">
							<span class="truncate text-sm text-ink-gray-9" :class="r.is_group ? 'font-medium' : ''">{{ r.name }}</span>
							<Badge v-if="r.disabled" theme="gray" label="Switched off" />
							<Badge v-if="r.in_setup" theme="blue" label="Rx Setup" />
							<Badge v-if="r.credit" theme="blue" label="Credit group" />
							<Badge v-if="r.till_tab" theme="green" label="Till tab" />
						</span>
						<span v-if="txt && r.parent" class="block truncate text-xs text-ink-gray-5">in {{ r.parent }}</span>
						<span v-else-if="detail(r)" class="block truncate text-xs text-ink-gray-5">{{ detail(r) }}</span>
					</span>
					<span class="shrink-0 text-xs tabular-nums text-ink-gray-5">{{ r.uses ? `${r.uses} ${r.uses === 1 ? d.uses_word.replace(/s$/, "") : d.uses_word}` : "" }}</span>
					<Dropdown v-if="!r.root && menu(r).length" :options="menu(r)" align="end">
						<Button variant="ghost" size="sm" icon="lucide-ellipsis" :label="`${r.name}: more`" />
					</Dropdown>
					<span v-else class="size-7 shrink-0" />
				</li>
			</ul>
			<p class="mt-3 text-xs text-ink-gray-5">
				Switched off: no longer offered when picking one; what already uses it keeps it.
				<template v-if="kind === 'item-groups'">
					Rx Setup's groups are changed in <button type="button" class="underline" @click="openSettings('pharmacy', 'sb_stock_tables')">Settings → Item Groups</button>.
					The tills' tabs are the groups in <button type="button" class="underline" @click="openSettings('pharmacy', 'sb_pos')">Settings → Till → Till Group Tabs</button>, each with everything under it; with none listed, a tab for each ordinary group (the first 50).
				</template>
				<template v-if="kind === 'customer-groups'"> A credit group's limit and terms are set on <RouterLink to="/credit" class="underline">Credit</RouterLink>.</template>
			</p>
		</template>
	</div>

	<Dialog v-model:open="dlg" :title="row ? `Change ${row.name}` : addLabel" size="md">
		<div v-if="d" class="space-y-3">
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Name <span class="text-ink-red-6">*</span></span>
				<input ref="nameBox" v-model="v.name" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" :disabled="row?.in_setup" @keydown.enter.prevent="save" />
				<span v-if="row?.in_setup" class="mt-1 block text-xs text-ink-gray-5">Rx Setup's group: renamed in Settings → Item Groups.</span>
			</label>
			<div v-if="d.tree">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Under</span>
				<Choice v-model="v.parent" :options="parents" label="Under" :searchable="true" />
			</div>
			<label v-if="d.tree" class="flex items-start gap-2 text-sm text-ink-gray-8">
				<input v-model="v.is_group" type="checkbox" class="mt-0.5 rounded-2" :disabled="!!row && row.is_group && row.children > 0" />
				<span>
					A group of groups: others go under it
					<span class="block text-xs text-ink-gray-5">{{ row && row.is_group && row.children ? "It has groups under it, so it stays a group of groups." : "Items can still be put in it directly. On the tills it's a tab only when listed in Till Group Tabs (then with everything under it)." }}</span>
				</span>
			</label>
			<template v-for="f in d.fields" :key="f.fieldname">
				<div>
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">{{ f.label }}</span>
					<LinkInput v-if="f.type === 'link'" v-model="v.values[f.fieldname]" :display="v.values[f.fieldname]" :search="(t) => api('rx_ui.api.masters.search_link', { kind, fieldname: f.fieldname, txt: t })" :label="f.label" placeholder="None" />
					<textarea v-else-if="f.type === 'text'" v-model="v.values[f.fieldname]" rows="2" class="w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 py-1.5 text-sm" />
					<input v-else v-model="v.values[f.fieldname]" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" :class="f.fieldname === 'rx_code_prefix' ? 'uppercase' : ''" />
				</div>
			</template>
			<p v-if="row?.credit" class="text-xs text-ink-gray-5">Its payment terms come from the Credit screen.</p>
			<ErrorNote v-if="dlgError" :text="dlgError" />
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="dlg = false">Not now</Button>
				<Button variant="solid" :loading="busy" :disabled="!v.name.trim()" @click="save">{{ row ? "Save" : "Add" }}</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, nextTick, reactive, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { Badge, Button, Dialog, Dropdown, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import LinkInput from "@/components/form/LinkInput.vue";
import PageTabs from "@/components/PageTabs.vue";
import PageTop from "@/components/PageTop.vue";
import StickyBar from "@/components/StickyBar.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { api, errorText } from "@/api";
import { confirmAction } from "@/leave";
import { openSettings } from "@/settingsDialog";

const props = defineProps({ kind: String });
const router = useRouter();
const SINGULAR = { "item-groups": "item group", "customer-groups": "customer group", "supplier-groups": "supplier group", brands: "brand", manufacturers: "manufacturer" };

const kinds = ref([]);
const d = ref(null);
const error = ref("");
const txt = ref("");
const showOff = ref(false);

const tabs = computed(() => kinds.value.map((k) => ({ k: k.key, l: k.label })));
const addLabel = computed(() => `New ${SINGULAR[props.kind] || "entry"}`);
const offCount = computed(() => (d.value?.rows || []).filter((r) => r.disabled).length);
const shown = computed(() => {
	const q = txt.value.trim().toLowerCase();
	return (d.value?.rows || []).filter((r) => (showOff.value || !r.disabled || r.root) && (!q || r.name.toLowerCase().includes(q)));
});
const detail = (r) => (d.value?.fields || []).map((f) => r.values[f.fieldname] && `${f.label}: ${r.values[f.fieldname]}`).filter(Boolean).join(" · ");

async function load() {
	error.value = "";
	try {
		if (!kinds.value.length) kinds.value = await api("rx_ui.api.masters.kinds");
		d.value = await api("rx_ui.api.masters.rows", { kind: props.kind });
	} catch (e) {
		error.value = errorText(e);
	}
}
watch(
	() => props.kind,
	() => {
		d.value = null;
		txt.value = "";
		load();
	},
	{ immediate: true },
);

// what may be done to a row
function menu(r) {
	const m = [];
	if (d.value.can_edit) m.push({ label: "Change", icon: "lucide-pencil", onClick: () => edit(r) });
	if (d.value.can_add && r.is_group) m.push({ label: "Add under it", icon: "lucide-plus", onClick: () => edit(null, r.name) });
	if (d.value.can_edit && d.value.can_off && !r.in_setup) m.push({ label: r.disabled ? "Switch on" : "Switch off", icon: r.disabled ? "lucide-eye" : "lucide-eye-off", onClick: () => toggle(r) });
	if (d.value.can_delete && !r.uses && !r.children && !r.in_setup) m.push({ label: "Delete", icon: "lucide-trash-2", theme: "red", onClick: () => remove(r) });
	return m;
}

// add / change
const dlg = ref(false);
const row = ref(null);
const busy = ref(false);
const dlgError = ref("");
const nameBox = ref(null);
const v = reactive({ name: "", parent: null, is_group: false, values: {} });
const below = (name) => {
	// a group and everything under it (it can't move under those)
	const rows = d.value.rows;
	const i = rows.findIndex((x) => x.name === name);
	if (i < 0) return new Set();
	const out = new Set([name]);
	for (let j = i + 1; j < rows.length && rows[j].depth > rows[i].depth; j++) out.add(rows[j].name);
	return out;
};
const parents = computed(() => {
	const skip = row.value ? below(row.value.name) : new Set();
	return (d.value?.groups || []).filter((g) => !skip.has(g)).map((g) => ({ value: g, label: g }));
});
async function edit(r, under = null) {
	row.value = r;
	dlgError.value = "";
	const top = d.value.rows.find((x) => x.root)?.name || null;
	Object.assign(v, { name: r?.name || "", parent: r ? r.parent : under || top, is_group: !!r?.is_group, values: { ...(r?.values || {}) } });
	dlg.value = true;
	await nextTick();
	nameBox.value?.focus();
}
async function save() {
	busy.value = true;
	dlgError.value = "";
	try {
		const res = await api("rx_ui.api.masters.save", { kind: props.kind, name: row.value?.name || null, values: { name: v.name, parent: v.parent, is_group: v.is_group ? 1 : 0, ...v.values } });
		dlg.value = false;
		toast.success(row.value ? `${res.name} saved` : `${res.name} added`);
		await load();
	} catch (e) {
		dlgError.value = errorText(e);
	} finally {
		busy.value = false;
	}
}
async function toggle(r) {
	try {
		await api("rx_ui.api.masters.toggle", { kind: props.kind, name: r.name, disabled: r.disabled ? 0 : 1 });
		toast.success(`${r.name} switched ${r.disabled ? "on" : "off"}`);
		await load();
	} catch (e) {
		toast.error(errorText(e));
	}
}
async function remove(r) {
	if (!(await confirmAction(`Delete ${r.name}?`, "Nothing uses it; it's removed for good.", "Delete"))) return;
	try {
		await api("rx_ui.api.masters.remove", { kind: props.kind, name: r.name });
		toast.success(`${r.name} deleted`);
		await load();
	} catch (e) {
		toast.error(errorText(e));
	}
}
</script>
