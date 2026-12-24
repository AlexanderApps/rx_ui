<!-- /new-item (and /items/new): a new item in one short form (rx_ui.api.items.create): name, group,
     generic (suggested from the name as it's typed; a new one is made when picked), dosage
     form, unit and the other units it comes in, storage, controlled, barcode, a selling price,
     alternatives (same generic, same ATC class, or any item). The code comes from the group
     (rx_setup's item codes) unless the site types codes. Saved, the item's card opens (Item
     lookup). The rest of an item (suppliers, taxes) is in the desk. -->
<template>
	<PageTop desk="/app/item/new" desk-title="The full item form in the desk" title="New item" subtitle="The basics; the rest can wait for the desk" back="/" />
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<LinesSkeleton v-if="!ctx && !error" look="form" :rows="6" class="max-w-2xl" />
		<form v-else-if="ctx" class="grid items-start gap-x-6 gap-y-4 @3xl:grid-cols-2" @submit.prevent="save">
			<section class="space-y-3">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Name <span class="text-ink-red-6">*</span></span>
					<input v-model="v.item_name" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="e.g. Paracetamol 500mg tablet" autofocus />
				</label>
				<div class="grid grid-cols-2 gap-3">
					<label class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Group <span class="text-ink-red-6">*</span></span>
						<Choice v-model="v.item_group" :options="ctx.groups" label="Group" placeholder="Choose" @change="code" />
					</label>
					<label class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Code</span>
						<input v-if="typed" v-model="v.item_code" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm uppercase" placeholder="Type the code" />
						<div v-else class="flex h-9 items-center rounded-4 bg-surface-gray-2 px-2.5 text-sm text-ink-gray-7" :title="`Given when saved: the next ${codeInfo?.prefix || ''} number`">{{ codeInfo?.code || "—" }}</div>
					</label>
				</div>
				<div v-if="ctx.has.rx_generic_name">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Generic</span>
					<LinkInput :model-value="v.rx_generic_name" :display="v.rx_generic_name" :search="(t) => api('rx_ui.api.items.search', { kind: 'generic', txt: t })" label="Generic" placeholder="Search generics" @update:model-value="setGeneric" />
					<div v-if="!v.rx_generic_name && suggested.length" class="mt-1.5 flex flex-wrap items-center gap-1.5 text-xs">
						<span class="text-ink-gray-5">Suggested:</span>
						<button v-for="g in suggested" :key="g.generic" type="button" class="inline-flex items-center gap-1 rounded-full border border-outline-gray-2 px-2.5 py-0.5 text-ink-gray-8 hover:bg-surface-gray-2" :disabled="picking" @click="pickGeneric(g)">
							<span class="lucide-sparkles size-3 text-ink-gray-5" />{{ g.generic }}<span v-if="g.new || g.form || g.atc" class="text-ink-gray-5">({{ [g.new ? "new" : null, g.form, g.atc].filter(Boolean).join(" · ") }})</span>
							<span v-if="g.how === 'close spelling'" class="text-ink-amber-7">check the spelling</span>
						</button>
					</div>
					<p v-else-if="genericAtc" class="mt-1 text-xs text-ink-gray-5">ATC {{ genericAtc }}</p>
				</div>
				<div class="grid grid-cols-2 gap-3">
					<label v-if="ctx.has.rx_dosage_form" class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Dosage form</span>
						<Choice v-model="v.rx_dosage_form" :options="ctx.dosage_forms" label="Dosage form" placeholder="—" />
					</label>
					<div>
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Sold per <span class="text-ink-red-6">*</span></span>
						<LinkInput v-model="v.stock_uom" :display="v.stock_uom" :search="(t) => api('rx_ui.api.items.search', { kind: 'uom', txt: t })" label="Unit" />
					</div>
				</div>
				<div class="rounded-6 border border-outline-gray-1 p-3">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Also comes in</span>
					<div v-for="(u, i) in v.uoms" :key="u._k" class="mb-2 flex items-center gap-2 text-sm text-ink-gray-7">
						<span class="shrink-0">1</span>
						<div class="min-w-0 flex-1"><LinkInput v-model="u.uom" :display="u.uom" :search="(t) => api('rx_ui.api.items.search', { kind: 'uom', txt: t })" :label="`Unit ${i + 2}`" placeholder="e.g. Box" /></div>
						<span class="shrink-0">=</span>
						<input v-model.number="u.factor" type="number" min="0" step="any" class="h-9 w-20 rounded-4 border border-outline-gray-2 bg-surface-base px-2 text-end text-sm tabular-nums" :aria-label="`${v.stock_uom || 'units'} in a ${u.uom || 'unit'}`" />
						<span class="w-16 shrink-0 truncate">{{ v.stock_uom || "units" }}</span>
						<Button variant="ghost" size="sm" icon="lucide-x" :label="`Remove ${u.uom || 'unit'}`" @click="v.uoms.splice(i, 1)" />
					</div>
					<Button variant="subtle" size="sm" icon-left="lucide-plus" :disabled="!v.stock_uom" @click="v.uoms.push({ uom: null, factor: null, _k: ++uk })">Add a unit</Button>
					<p class="mt-1.5 text-xs text-ink-gray-5">E.g. 1 Box = 100 Tablet, 1 Strip = 10 Tablet: bought and sold in these too.</p>
				</div>
			</section>

			<section class="space-y-3">
				<div class="grid grid-cols-2 gap-3">
					<label class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Selling price{{ ctx.price_list ? ` (${ctx.price_list})` : "" }}</span>
						<input v-model.number="v.price" type="number" inputmode="decimal" min="0" step="0.01" :disabled="!ctx.can_price || !ctx.price_list" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm tabular-nums disabled:opacity-60" :placeholder="ctx.can_price ? `per ${v.stock_uom || 'unit'}` : 'set by a price manager'" />
					</label>
					<label class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Barcode</span>
						<input v-model="v.barcode" inputmode="numeric" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="Scan or type" />
					</label>
				</div>
				<label v-if="ctx.has.rx_storage" class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Storage</span>
					<Choice v-model="v.rx_storage" :options="ctx.storage" label="Storage" placeholder="—" />
				</label>
				<div v-if="ctx.has.rx_controlled" class="space-y-2">
					<Checkbox v-model="v.rx_controlled" size="md" label="Controlled drug" />
					<Choice v-if="v.rx_controlled" v-model="v.rx_controlled_schedule" :options="ctx.schedules" label="Schedule" placeholder="Schedule" />
				</div>
				<Checkbox v-model="v.service" size="md" label="A service, not stock (no stock kept, no batches)" />
				<div v-if="ctx.has.rx_alternatives" class="rounded-6 border border-outline-gray-1 p-3">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Alternatives (can be given instead)</span>
					<div v-if="v.alternatives.length" class="mb-2 flex flex-wrap gap-1.5">
						<span v-for="a in v.alternatives" :key="a.value" class="inline-flex items-center gap-1 rounded-full bg-surface-gray-2 px-2.5 py-0.5 text-xs text-ink-gray-8">
							{{ a.label }}
							<button type="button" class="text-ink-gray-5 hover:text-ink-gray-9" :aria-label="`Remove ${a.label}`" @click="v.alternatives = v.alternatives.filter((x) => x.value !== a.value)"><span class="lucide-x size-3" /></button>
						</span>
					</div>
					<div v-if="altSuggest.filter((a) => !v.alternatives.some((x) => x.value === a.value)).length" class="mb-2 flex flex-wrap items-center gap-1.5 text-xs">
						<span class="text-ink-gray-5">Suggested:</span>
						<button v-for="a in altSuggest.filter((a) => !v.alternatives.some((x) => x.value === a.value))" :key="a.value" type="button" class="inline-flex items-center gap-1 rounded-full border border-outline-gray-2 px-2.5 py-0.5 text-ink-gray-8 hover:bg-surface-gray-2" :title="a.why" @click="v.alternatives.push(a)">
							<span class="lucide-plus size-3 text-ink-gray-5" />{{ a.label }}<span class="text-ink-gray-5">· {{ a.why }}</span>
						</button>
					</div>
					<LinkInput :model-value="null" :search="(t) => api('rx_ui.api.items.search', { kind: 'component', txt: t })" label="Add an alternative" placeholder="Find an item to add" @update:model-value="addAlt" />
					<p class="mt-1.5 text-xs text-ink-gray-5">Items with the same generic are suggested at the till anyway; list others the pharmacist would give instead. Always confirmed by the pharmacist.</p>
				</div>
			</section>

			<div class="flex justify-end gap-2 border-t border-outline-gray-1 pt-4 @3xl:col-span-2">
				<p v-if="why" class="me-auto self-center text-sm text-ink-gray-5">{{ why }}</p>
				<Button variant="solid" size="md" icon-left="lucide-check" type="submit" :loading="busy" :disabled="!ready">Add the item</Button>
			</div>
		</form>
	</div>
</template>

<script setup>
import { computed, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Button, Checkbox, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import LinkInput from "@/components/form/LinkInput.vue";
import PageTop from "@/components/PageTop.vue";
import LinesSkeleton from "@/components/skeletons/LinesSkeleton.vue";
import { api, errorText } from "@/api";
import { useLeaveGuard } from "@/leave";
import { bootNow } from "@/boot";

const router = useRouter();
const route = useRoute();
const ctx = ref(null);
const codeInfo = ref(null);
const error = ref("");
const busy = ref(false);
const done = ref(false);
const v = reactive({ item_name: typeof route.query.name === "string" ? route.query.name : "", item_group: null, item_code: "", rx_generic_name: null, rx_dosage_form: null, stock_uom: null, price: "", barcode: "", rx_storage: null, rx_controlled: false, rx_controlled_schedule: null, service: false, uoms: [], alternatives: [] });
const suggested = ref([]);
const picking = ref(false);
const genericAtc = ref("");
const altSuggest = ref([]);
let uk = 0;
let st = null;

// the generic the name points to, as it's typed (rx_care's suggestions)
watch(
	() => v.item_name,
	(name) => {
		clearTimeout(st);
		if (!ctx.value?.suggests_generics || v.rx_generic_name) return;
		st = setTimeout(async () => {
			try {
				suggested.value = (name || "").trim().length > 2 ? await api("rx_ui.api.items.generic_suggestions", { item_name: name }) : [];
			} catch {
				suggested.value = [];
			}
		}, 400);
	},
);

async function afterGeneric(info) {
	genericAtc.value = info?.atc_code || "";
	if (info?.dosage_form && !v.rx_dosage_form && ctx.value.dosage_forms.includes(info.dosage_form)) v.rx_dosage_form = info.dosage_form;
	if (!ctx.value.has.rx_alternatives) return;
	try {
		altSuggest.value = v.rx_generic_name ? await api("rx_ui.api.items.alternative_suggestions", { generic: v.rx_generic_name, atc_code: genericAtc.value || null, dosage_form: v.rx_dosage_form || null }) : [];
	} catch {
		altSuggest.value = [];
	}
}

async function setGeneric(name) {
	v.rx_generic_name = name || null;
	if (!name) {
		genericAtc.value = "";
		altSuggest.value = [];
		return;
	}
	try {
		afterGeneric(await api("rx_ui.api.items.generic_info", { generic: name }));
	} catch {
		/* the generic stays chosen */
	}
}

async function pickGeneric(g) {
	picking.value = true;
	try {
		const r = await api("rx_ui.api.items.pick_generic", { generic: g.generic, item_name: v.item_name });
		v.rx_generic_name = r.name;
		suggested.value = [];
		afterGeneric(r);
	} catch (e) {
		error.value = errorText(e);
	} finally {
		picking.value = false;
	}
}

function addAlt(code, label) {
	if (code && !v.alternatives.some((x) => x.value === code)) v.alternatives.push({ value: code, label: label || code });
}

const typed = computed(() => codeInfo.value?.mode === "Typed");
const unitsOk = computed(() => v.uoms.every((u) => !u.uom || u.factor > 0));
const ready = computed(() => v.item_name.trim() && v.item_group && v.stock_uom && (!typed.value || v.item_code.trim()) && unitsOk.value && !busy.value);
// why "Add the item" can't be pressed yet, in words
const why = computed(() => {
	if (busy.value) return "";
	if (!v.item_name.trim()) return "Give the item a name.";
	if (!v.item_group) return "Choose its group.";
	if (typed.value && !v.item_code.trim()) return "Type its code: this site types item codes.";
	if (!v.stock_uom) return "Choose what it's sold per.";
	if (!unitsOk.value) return `Say how many ${v.stock_uom} are in each unit.`;
	return "";
});
const dirty = computed(() => !done.value && !!(v.item_name || v.barcode || v.price || v.uoms.length || v.alternatives.length));

async function code() {
	try {
		codeInfo.value = await api("rx_ui.api.items.next_code", { item_group: v.item_group });
	} catch {
		codeInfo.value = null;
	}
}

async function save() {
	if (!ready.value) return;
	busy.value = true;
	error.value = "";
	try {
		const values = { ...v, is_stock_item: v.service ? 0 : 1, uoms: v.uoms.filter((u) => u.uom).map((u) => ({ uom: u.uom, factor: u.factor })), alternatives: v.alternatives.map((a) => a.value) };
		const r = await api("rx_ui.api.items.create", { values });
		done.value = true;
		toast.success(`${r.item_code}: ${r.item_name} added`);
		// the item's card, where they may look items up; else the form again for the next one
		if ((bootNow()?.actions || []).some((a) => a.key === "lookup")) router.replace({ path: "/lookup", query: { item: r.item_code } });
		else {
			Object.assign(v, { item_name: "", item_code: "", rx_generic_name: null, price: "", barcode: "", rx_controlled: false, rx_controlled_schedule: null, service: false, uoms: [], alternatives: [] });
			suggested.value = altSuggest.value = [];
			genericAtc.value = "";
			done.value = false;
			code();
		}
	} catch (e) {
		error.value = errorText(e);
		window.scrollTo({ top: 0 });
	} finally {
		busy.value = false;
	}
}

useLeaveGuard(() => dirty.value);

(async () => {
	try {
		const c = await api("rx_ui.api.items.new_context");
		v.item_group = c.group;
		v.stock_uom = c.uom;
		codeInfo.value = c.code;
		ctx.value = c;
		if (v.item_name && c.suggests_generics) suggested.value = await api("rx_ui.api.items.generic_suggestions", { item_name: v.item_name }).catch(() => []);
	} catch (e) {
		error.value = errorText(e);
	}
})();
</script>
