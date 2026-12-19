<!-- /new-item (and /items/new): a new item in one short form (rx_ui.api.items.create): name, group,
     generic, dosage form, unit, storage, controlled, barcode and a selling price. The code
     comes from the group (rx_setup's item codes) unless the site types codes. Saved, the
     item's card opens (Item lookup). The rest of an item (unit conversions, suppliers,
     taxes) is in the desk. -->
<template>
	<PageTop title="New item" subtitle="The basics; the rest can wait for the desk" back="/" />
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<RxLoader v-if="!ctx && !error" />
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
					<LinkInput v-model="v.rx_generic_name" :search="(t) => api('rx_ui.api.items.search', { kind: 'generic', txt: t })" label="Generic" placeholder="Search generics" />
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
			</section>

			<div class="flex justify-end gap-2 border-t border-outline-gray-1 pt-4 @3xl:col-span-2">
				<p v-if="why" class="me-auto self-center text-sm text-ink-gray-5">{{ why }}</p>
				<Button variant="solid" size="md" icon-left="lucide-check" type="submit" :loading="busy" :disabled="!ready">Add the item</Button>
			</div>
		</form>
	</div>
</template>

<script setup>
import { computed, reactive, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Button, Checkbox, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import LinkInput from "@/components/form/LinkInput.vue";
import PageTop from "@/components/PageTop.vue";
import RxLoader from "@/components/RxLoader.vue";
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
const v = reactive({ item_name: typeof route.query.name === "string" ? route.query.name : "", item_group: null, item_code: "", rx_generic_name: null, rx_dosage_form: null, stock_uom: null, price: "", barcode: "", rx_storage: null, rx_controlled: false, rx_controlled_schedule: null, service: false });

const typed = computed(() => codeInfo.value?.mode === "Typed");
const ready = computed(() => v.item_name.trim() && v.item_group && v.stock_uom && (!typed.value || v.item_code.trim()) && !busy.value);
// why "Add the item" can't be pressed yet, in words
const why = computed(() => {
	if (busy.value) return "";
	if (!v.item_name.trim()) return "Give the item a name.";
	if (!v.item_group) return "Choose its group.";
	if (typed.value && !v.item_code.trim()) return "Type its code: this site types item codes.";
	if (!v.stock_uom) return "Choose what it's sold per.";
	return "";
});
const dirty = computed(() => !done.value && !!(v.item_name || v.barcode || v.price));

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
		const r = await api("rx_ui.api.items.create", { values: { ...v, is_stock_item: v.service ? 0 : 1 } });
		done.value = true;
		toast.success(`${r.item_code}: ${r.item_name} added`);
		// the item's card, where they may look items up; else the form again for the next one
		if ((bootNow()?.actions || []).some((a) => a.key === "lookup")) router.replace({ path: "/lookup", query: { item: r.item_code } });
		else {
			Object.assign(v, { item_name: "", item_code: "", rx_generic_name: null, price: "", barcode: "", rx_controlled: false, rx_controlled_schedule: null, service: false });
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
	} catch (e) {
		error.value = errorText(e);
	}
})();
</script>
