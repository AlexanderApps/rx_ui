<!-- One section of Settings (rx_ui.api.settings): a collapsible card. Closed, only its title
     and help (from the index); opened, its options are loaded and drawn by type (Rx Setup's
     labels, help, choices and depends-on), with Save for this section's changes. While
     searching, only the matching options show (with a way to see the rest). -->
<template>
	<section class="overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base" :class="matched && query ? 'ring-1 ring-outline-gray-3' : ''">
		<button type="button" class="flex w-full items-start gap-3 px-4 py-3 text-start hover:bg-surface-gray-1" :aria-expanded="open" @click="open = !open">
			<span class="lucide-chevron-right mt-0.5 size-4 shrink-0 text-ink-gray-5 transition-transform" :class="open ? 'rotate-90' : ''" />
			<span class="min-w-0 flex-1">
				<span class="flex flex-wrap items-center gap-2">
					<span class="text-sm font-medium text-ink-gray-9" v-html="mark(meta.label)" />
					<Badge v-if="meta.after_apply" theme="gray" label="After Apply" />
					<Badge v-if="!meta.editable && !meta.info" theme="gray" label="View only" />
					<Badge v-if="dirty" theme="amber" label="Not saved" />
				</span>
				<span v-if="meta.description && !open" class="mt-0.5 line-clamp-2 block text-xs text-ink-gray-5" v-html="mark(meta.description)" />
			</span>
			<span v-if="query && hits.length" class="shrink-0 rounded-full bg-surface-gray-3 px-1.5 text-xs tabular-nums text-ink-gray-7">{{ hits.length }}</span>
		</button>

		<div v-if="open" class="border-t border-outline-gray-1 px-4 py-3">
			<p v-if="meta.description" class="mb-3 text-xs text-ink-gray-5" v-html="mark(meta.description)" />
			<LinesSkeleton v-if="!data && !error" look="form" :rows="3" />
			<ErrorNote v-if="error" :text="error" class="mb-2" />
			<template v-if="data">
				<div class="space-y-3">
					<div v-for="f in visible" :key="f.fieldname">
						<SettingField
							:model-value="values[f.fieldname]"
							:field="f"
							:section="meta.key"
							:disabled="!data.editable || busy"
							:query="query"
							@update:model-value="(v) => change(f, v)"
						/>
						<p v-if="custom(f)" class="mt-1 text-xs text-ink-gray-5"><Badge theme="amber" label="Custom" /> {{ custom(f) }} {{ custom(f) === 1 ? "tick differs" : "ticks differ" }} from the flow.</p>
					</div>
				</div>
				<!-- what only the desk form has: opened there at the option -->
				<div v-if="meta.in_desk?.length" class="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-ink-gray-5">
					<span>In the desk:</span>
					<a v-for="d in meta.in_desk" :key="d.fieldname" :href="d.url" class="inline-flex items-center gap-1 font-medium text-ink-gray-7 hover:text-ink-gray-9 hover:underline">
						<span v-html="mark(d.label)" /><span class="lucide-external-link size-3 shrink-0" />
					</a>
				</div>
				<button v-if="query && hidden" type="button" class="mt-2 text-xs font-medium text-ink-gray-6 hover:text-ink-gray-9" @click="showAll = true">Show the other {{ hidden }} {{ hidden === 1 ? "option" : "options" }}</button>
				<div v-if="data.editable && data.fields.length" class="mt-4 flex items-center justify-end gap-2 border-t border-outline-gray-1 pt-3">
					<p v-if="meta.after_apply && dirty" class="me-auto text-xs text-ink-gray-5">Reaches the system at the next Preview &amp; Apply (Settings → Advanced).</p>
					<Button v-if="dirty" variant="ghost" size="sm" @click="reset">Undo</Button>
					<Button variant="solid" size="sm" icon-left="lucide-check" :loading="busy" :disabled="!dirty" @click="save">Save</Button>
				</div>
			</template>
		</div>
	</section>
</template>

<script setup>
import { computed, reactive, ref, watch } from "vue";
import { Badge, Button, toast } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import LinesSkeleton from "@/components/skeletons/LinesSkeleton.vue";
import SettingField from "@/components/settings/SettingField.vue";
import { shown } from "@/components/settings/depends";
import { api, errorText } from "@/api";

const props = defineProps({ meta: Object, query: String, startOpen: Boolean });
const emit = defineEmits(["dirty", "saved"]);
const open = ref(props.startOpen);
const data = ref(null);
const values = reactive({});
const saved = ref("");
const error = ref("");
const busy = ref(false);
const showAll = ref(false);

const norm = (s) => (s || "").toLowerCase();
const q = computed(() => norm(props.query).trim());
const hits = computed(() => (q.value ? props.meta.fields.filter((f) => norm(f.label).includes(q.value) || norm(f.description).includes(q.value)).map((f) => f.fieldname) : []));
const matched = computed(() => !q.value || hits.value.length > 0 || norm(props.meta.label).includes(q.value) || norm(props.meta.description).includes(q.value));
defineExpose({ matched });
const dirty = computed(() => !!data.value && JSON.stringify(values) !== saved.value);
watch(dirty, (d) => emit("dirty", props.meta.key, d));

const byDepends = computed(() => (data.value ? data.value.fields.filter((f) => shown(f, values)) : []));
const visible = computed(() => (q.value && hits.value.length && !showAll.value ? byDepends.value.filter((f) => hits.value.includes(f.fieldname)) : byDepends.value));
const hidden = computed(() => byDepends.value.length - visible.value.length);

// searching opens the sections with a match
watch(q, (v) => {
	showAll.value = false;
	if (v.length >= 3 && hits.value.length) open.value = true;
});
watch(open, (o) => o && !data.value && load(), { immediate: true });

function mark(text) {
	const t = (text || "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
	if (!q.value) return t;
	const i = t.toLowerCase().indexOf(q.value);
	return i < 0 ? t : `${t.slice(0, i)}<mark class="rounded-sm bg-surface-amber-2 text-ink-gray-9">${t.slice(i, i + q.value.length)}</mark>${t.slice(i + q.value.length)}`;
}

// a choice that ticks other options (a purchase or selling flow): picking it fills them in;
// ticks changed afterwards make it "Custom" (shown, as the desk form does)
// (ticks in another section, e.g. Approve Purchase Orders, are set by the server on save)
function change(f, v) {
	values[f.fieldname] = v;
	for (const [k, t] of Object.entries(f.fills?.[v] || {})) if (k in values) values[k] = t;
}
function custom(f) {
	const ticks = f.fills?.[values[f.fieldname]];
	return ticks ? Object.entries(ticks).filter(([k, t]) => k in values && Number(values[k] || 0) !== t).length : 0;
}

function show(d) {
	data.value = d;
	for (const k of Object.keys(values)) delete values[k];
	Object.assign(values, JSON.parse(JSON.stringify(d.values)));
	saved.value = JSON.stringify(values);
}

async function load() {
	error.value = "";
	try {
		show(await api("rx_ui.api.settings.section", { key: props.meta.key }));
	} catch (e) {
		error.value = errorText(e);
	}
}

function reset() {
	Object.assign(values, JSON.parse(saved.value));
}

async function save() {
	busy.value = true;
	error.value = "";
	try {
		show(await api("rx_ui.api.settings.save", { key: props.meta.key, values: { ...values } }));
		toast.success(`${props.meta.label} saved`);
		emit("saved", props.meta.key);
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}
</script>
