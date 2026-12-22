<!-- Add or change a generic (rx_ui.api.generics.save, on rx_setup's Rx Generic): active
     ingredient, strength, dosage form (or any form), whether other forms can be given
     instead, the WHO ATC code (searched, or rx_setup's suggestion), a note. rx_setup tidies the
     name and strength; its warnings (a code WHO doesn't have, a form WHO gives no route for)
     are shown after saving. -->
<template>
	<Dialog v-model:open="open" :title="row ? row.name : 'New generic'" size="lg">
		<div class="space-y-3">
			<div class="grid grid-cols-[minmax(0,1fr)_9rem] gap-3">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Active ingredient(s) <span v-if="!row" class="text-ink-red-6">*</span></span>
					<input v-model="v.active_ingredient" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="e.g. Amoxicillin + Clavulanic acid" @change="autoSuggest" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Strength</span>
					<input v-model="v.strength" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="e.g. 500mg/125mg" />
				</label>
			</div>
			<p v-if="!row && preview" class="text-xs text-ink-gray-5">Saved as <span class="font-medium text-ink-gray-8">{{ preview }}</span></p>
			<div class="grid grid-cols-2 gap-3">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Dosage form</span>
					<Choice v-model="v.dosage_form" :options="[{ value: '', label: 'Any form' }, ...forms]" label="Dosage form" />
				</label>
				<div class="flex items-end pb-2"><Checkbox v-model="v.interchangeable_forms" size="sm" label="Other forms can be given instead" /></div>
			</div>
			<div class="rounded-6 border border-outline-gray-1 p-3">
				<div class="mb-1 flex items-center justify-between gap-2">
					<span class="text-xs font-medium text-ink-gray-6">WHO ATC code</span>
					<Button variant="ghost" size="sm" icon-left="lucide-sparkles" :loading="suggesting" :disabled="!v.active_ingredient" @click="doSuggest">Suggest</Button>
				</div>
				<LinkInput v-model="v.atc_code" class="w-full" :display="atcLabel" :search="findAtc" label="ATC code" placeholder="Code or substance, e.g. C08CA01 or amlodipine" @update:model-value="(c, l) => (atcLabel = l || c)" />
				<div v-if="s" class="mt-2 text-xs">
					<p v-if="s.note" class="text-ink-gray-6">{{ s.note }}</p>
					<div v-if="s.options.length" class="mt-1 flex flex-wrap gap-1.5">
						<button v-for="o in s.options" :key="o.value" type="button" class="rounded-full border px-2.5 py-0.5" :class="v.atc_code === o.value ? 'border-transparent bg-surface-gray-9 text-ink-gray-1' : 'border-outline-gray-2 text-ink-gray-7 hover:bg-surface-gray-1'" :title="o.description" @click="pick(o)">{{ o.label }}</button>
					</div>
				</div>
				<p class="mt-2 text-xs text-ink-gray-5">Items with this generic take its code when theirs is empty.</p>
			</div>
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Note</span>
				<input v-model="v.description" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="Optional" />
			</label>
			<Checkbox v-if="row" v-model="v.disabled" size="sm" label="Turned off" />
			<ErrorNote v-if="error" :text="error" />
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="open = false">Cancel</Button>
				<Button variant="solid" icon-left="lucide-check" :loading="busy" :disabled="!row && !(v.active_ingredient || '').trim()" @click="save">Save</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, reactive, ref, watch } from "vue";
import { Button, Checkbox, Dialog, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import LinkInput from "@/components/form/LinkInput.vue";
import { api, errorText } from "@/api";

const open = defineModel("open", { type: Boolean, default: false });
const props = defineProps({ row: Object, forms: { type: Array, default: () => [] } });
const emit = defineEmits(["saved"]);
const v = reactive({});
const s = ref(null);
const atcLabel = ref("");
const error = ref("");
const busy = ref(false);
const suggesting = ref(false);

const tidyStrength = (x) => (x || "").replace(/(\d)\s+(mcg|mg|ml|g|iu|%)\b/gi, "$1$2").trim();
const preview = computed(() => [(v.active_ingredient || "").trim(), tidyStrength(v.strength)].filter(Boolean).join(" ").replace(/\s+/g, " "));

watch(open, (o) => {
	if (!o) return;
	error.value = "";
	s.value = null;
	const r = props.row || {};
	Object.assign(v, { active_ingredient: r.active_ingredient || "", strength: r.strength || "", dosage_form: r.dosage_form || "", interchangeable_forms: !!r.interchangeable_forms, atc_code: r.atc_code || null, description: r.description || "", disabled: !!r.disabled });
	atcLabel.value = r.atc_code ? `${r.atc_code}${r.substance ? " · " + r.substance : ""}` : "";
});

async function findAtc(t) {
	const r = await api("rx_setup.ui_api.atc.search", { txt: t, limit: 20 });
	return r.map((x) => ({ value: x.code, label: x.label, description: x.detail }));
}

function pick(o) {
	v.atc_code = o.value;
	atcLabel.value = o.label;
}

async function doSuggest() {
	suggesting.value = true;
	try {
		s.value = await api("rx_ui.api.generics.suggest", { active_ingredient: v.active_ingredient, dosage_form: v.dosage_form || null, strength: v.strength || null });
		if (s.value.options.length === 1 && !v.atc_code) pick(s.value.options[0]);
	} catch (e) {
		error.value = errorText(e);
	} finally {
		suggesting.value = false;
	}
}

function autoSuggest() {
	if (!props.row && !v.atc_code && (v.active_ingredient || "").trim().length > 2) doSuggest();
}

async function save() {
	busy.value = true;
	error.value = "";
	const values = { active_ingredient: v.active_ingredient, strength: v.strength, dosage_form: v.dosage_form || "", interchangeable_forms: v.interchangeable_forms ? 1 : 0, atc_code: v.atc_code || "", description: v.description };
	if (props.row) values.disabled = v.disabled ? 1 : 0;
	try {
		const r = await api("rx_ui.api.generics.save", { values, name: props.row?.name || null });
		toast.success(props.row ? "Saved" : `${r.name} added`);
		for (const w of r.warnings || []) toast.warning(w);
		open.value = false;
		emit("saved", r);
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}
</script>
