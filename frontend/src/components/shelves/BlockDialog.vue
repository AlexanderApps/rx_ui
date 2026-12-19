<!-- Make a block of shelves at once (rx_ui.api.shelves.make_block, on rx_setup's generate):
     aisles × shelves (× positions), coded A-03 or A-03-2, walk order following aisle, shelf,
     position; zone and area for all of them. Shows what it will make before making it. -->
<template>
	<Dialog v-model:open="open" title="Make shelves" size="md">
		<div class="space-y-3">
			<div class="grid grid-cols-3 gap-3">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Aisles <span class="text-ink-red-6">*</span></span>
					<input v-model="v.aisles" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm uppercase placeholder:normal-case" placeholder="A-D" @input="later" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Shelves each</span>
					<input v-model.number="v.shelves" type="number" min="1" max="99" step="1" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-end text-sm tabular-nums" @input="later" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Positions each</span>
					<input v-model.number="v.positions" type="number" min="0" max="20" step="1" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-end text-sm tabular-nums" placeholder="None" @input="later" />
				</label>
			</div>
			<p class="text-xs text-ink-gray-5">Aisles: a range (A-D, 1-6) or a list (A,B,D). Positions: places along a shelf; leave blank for none.</p>
			<div class="grid grid-cols-2 gap-3">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Zone</span>
					<input v-model="v.zone" list="rx-block-zones" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="e.g. Front shop" />
					<datalist id="rx-block-zones"><option v-for="z in zones" :key="z" :value="z" /></datalist>
				</label>
				<label v-if="areas.length" class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Area</span>
					<Choice v-model="v.area" :options="[{ value: '', label: 'None' }, ...areas]" label="Area" />
				</label>
			</div>
			<div class="rounded-6 bg-surface-gray-1 px-3 py-2.5 text-sm">
				<RxLoader v-if="checking" compact />
				<template v-else-if="p">
					<div class="text-ink-gray-8"><span class="font-medium tabular-nums">{{ p.new }}</span> new shel{{ p.new === 1 ? "f" : "ves" }}<template v-if="p.kept">; {{ p.kept }} already there, kept</template></div>
					<div v-if="p.sample.length" class="mt-1 font-mono text-xs text-ink-gray-6">{{ p.sample.join("  ") }}</div>
				</template>
				<span v-else class="text-ink-gray-5">Give the aisles to see the codes.</span>
			</div>
			<ErrorNote v-if="error" :text="error" />
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="open = false">Cancel</Button>
				<Button variant="solid" icon-left="lucide-check" :loading="busy" :disabled="!p || !p.new || checking" @click="make">Make {{ p?.new || "" }} shelves</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { reactive, ref, watch } from "vue";
import { Button, Dialog, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import RxLoader from "@/components/RxLoader.vue";
import { api, errorText } from "@/api";

const open = defineModel("open", { type: Boolean, default: false });
const props = defineProps({ warehouse: String, zones: { type: Array, default: () => [] }, areas: { type: Array, default: () => [] } });
const emit = defineEmits(["saved"]);
const v = reactive({ aisles: "", shelves: 4, positions: null, zone: "", area: "" });
const p = ref(null);
const error = ref("");
const busy = ref(false);
const checking = ref(false);
let timer = null;

watch(open, (o) => {
	if (!o) return;
	Object.assign(v, { aisles: "", shelves: 4, positions: null, zone: "", area: "" });
	p.value = null;
	error.value = "";
});

const args = (preview) => ({ warehouse: props.warehouse, aisles: v.aisles.trim(), shelves: v.shelves || 1, positions: v.positions || 0, zone: v.zone || null, area: v.area || null, preview });

function later() {
	clearTimeout(timer);
	timer = setTimeout(check, 300);
}

async function check() {
	error.value = "";
	if (!v.aisles.trim()) {
		p.value = null;
		return;
	}
	checking.value = true;
	try {
		p.value = await api("rx_ui.api.shelves.make_block", args(1));
	} catch (e) {
		p.value = null;
		error.value = errorText(e);
	} finally {
		checking.value = false;
	}
}

async function make() {
	busy.value = true;
	error.value = "";
	try {
		const r = await api("rx_ui.api.shelves.make_block", args(0));
		toast.success(`${r.made} shelves made`);
		open.value = false;
		emit("saved", r);
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}
</script>
