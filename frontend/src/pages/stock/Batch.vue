<!-- /batches/<batch>: one batch (rx_ui.api.batches.get): its item, expiry and manufacturing
     dates, supplier and the receipt it came in on; its stock in each of my warehouses (and how
     much elsewhere); its movements here. Those who may change batches correct the dates (kept
     as a comment) and switch it off; an expired one with stock opens Write off; one from a supplier, Return to supplier. -->
<template>
	<PageTop :title="b ? b.batch_no : 'Batch'" :subtitle="b?.item_name" :crumbs="[{ label: 'Batches', to: '/batches' }]">
		<template v-if="b" #actions>
			<a :href="b.desk_url"><Button variant="ghost" size="sm" icon-left="lucide-external-link">In the desk</Button></a>
			<RouterLink v-if="returnLink" :to="returnLink"><Button variant="subtle" size="sm" icon-left="lucide-package-minus">Return to supplier</Button></RouterLink>
			<Button v-if="b.can_edit" variant="subtle" size="sm" icon-left="lucide-calendar" @click="edit">Correct dates</Button>
		</template>
		<template v-if="b?.can_edit || returnLink" #mobile>
			<RouterLink v-if="returnLink" :to="returnLink"><Button variant="ghost" size="md" icon="lucide-package-minus" label="Return to supplier" /></RouterLink>
			<Button v-if="b.can_edit" variant="ghost" size="md" icon="lucide-calendar" label="Correct dates" @click="edit" />
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<DetailSkeleton v-if="!b && !error" :heading="false" :fields="4" :lines="4" />
		<template v-else-if="b">
			<div v-if="b.expired || b.soon || b.disabled" class="mb-3 flex flex-wrap items-center gap-2 rounded-6 border px-3 py-2.5 text-sm" :class="b.expired ? 'border-outline-red-2 bg-surface-red-1 text-ink-red-7' : b.disabled ? 'border-outline-gray-2 bg-surface-gray-1 text-ink-gray-7' : 'border-outline-amber-2 bg-surface-amber-1 text-ink-amber-8'">
				<span :class="b.disabled ? 'lucide-eye-off' : b.expired ? 'lucide-circle-x' : 'lucide-clock'" class="size-4 shrink-0" />
				<span class="min-w-0 flex-1">
					<template v-if="b.disabled">Switched off: it isn't picked on sales or transfers.</template>
					<template v-else-if="b.expired">Expired {{ -b.days === 1 ? "yesterday" : `${-b.days} days ago` }}<template v-if="b.qty">: {{ qty(b.qty) }} {{ b.uom }} still here.</template></template>
					<template v-else>Expires {{ b.days === 0 ? "today" : `in ${b.days} days` }}.</template>
				</span>
				<RouterLink v-if="b.can_write_off" to="/write-off"><Button variant="solid" theme="red" size="sm" icon-left="lucide-archive-x">Write off</Button></RouterLink>
			</div>

			<section class="mb-4 grid gap-x-6 gap-y-3 rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3 text-sm @2xl:grid-cols-3">
				<div><div class="text-xs text-ink-gray-5">Item</div><RouterLink :to="`/lookup?item=${encodeURIComponent(b.item_code)}`" class="text-ink-gray-9 hover:underline">{{ b.item_name }}</RouterLink><div class="text-xs text-ink-gray-5">{{ b.item_code }}</div></div>
				<div><div class="text-xs text-ink-gray-5">Expires</div><div class="text-ink-gray-9">{{ b.expiry_date ? date(b.expiry_date) : "—" }}</div></div>
				<div><div class="text-xs text-ink-gray-5">Manufactured</div><div class="text-ink-gray-9">{{ b.manufacturing_date ? date(b.manufacturing_date) : "—" }}</div></div>
				<div v-if="b.supplier"><div class="text-xs text-ink-gray-5">Supplier</div><RouterLink :to="`/suppliers/${encodeURIComponent(b.supplier)}`" class="text-ink-gray-9 hover:underline">{{ b.supplier }}</RouterLink></div>
				<div v-if="b.reference"><div class="text-xs text-ink-gray-5">Came in on</div><RouterLink v-if="b.reference.to" :to="b.reference.to" class="text-ink-gray-9 hover:underline">{{ b.reference_label }}</RouterLink><a v-else :href="b.reference.href" class="text-ink-gray-9 hover:underline">{{ b.reference_label }}</a></div>
				<div v-if="b.description" class="@2xl:col-span-3"><div class="text-xs text-ink-gray-5">Note</div><div class="text-ink-gray-8">{{ b.description }}</div></div>
			</section>

			<h2 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Stock</h2>
			<div v-if="!b.here.length" class="mb-4 rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-4 text-sm text-ink-gray-5">None in your warehouses.<template v-if="b.elsewhere"> {{ qty(b.elsewhere) }} {{ b.uom }} elsewhere.</template></div>
			<ul v-else class="mb-4 divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<li v-for="w in b.here" :key="w.warehouse" class="flex items-center gap-3 px-4 py-2.5 text-sm">
					<span class="min-w-0 flex-1 truncate text-ink-gray-9">{{ w.label }}</span>
					<span class="tabular-nums text-ink-gray-9">{{ qty(w.qty) }} <span class="text-xs text-ink-gray-5">{{ b.uom }}</span></span>
				</li>
				<li v-if="b.elsewhere" class="flex items-center gap-3 px-4 py-2.5 text-sm text-ink-gray-5">
					<span class="min-w-0 flex-1">Elsewhere</span>
					<span class="tabular-nums">{{ qty(b.elsewhere) }} {{ b.uom }}</span>
				</li>
			</ul>

			<h2 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Movements here</h2>
			<div v-if="!b.moves.length" class="mb-4 rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-4 text-sm text-ink-gray-5">No movements in your warehouses.</div>
			<ul v-else class="mb-4 divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<li v-for="(m, i) in b.moves" :key="i" class="flex items-center gap-3 px-4 py-2.5 text-sm">
					<span class="min-w-0 flex-1">
						<RouterLink v-if="m.doc?.to" :to="m.doc.to" class="text-ink-gray-9 hover:underline">{{ m.what }} {{ m.doc.label }}</RouterLink>
						<a v-else-if="m.doc?.href" :href="m.doc.href" class="text-ink-gray-9 hover:underline">{{ m.what }} {{ m.doc.label }}</a>
						<span class="block truncate text-xs text-ink-gray-5">{{ dateTime(m.on) }} · {{ m.warehouse }}</span>
					</span>
					<span class="shrink-0 tabular-nums" :class="m.qty < 0 ? 'text-ink-red-7' : 'text-ink-green-7'">{{ m.qty > 0 ? "+" : "" }}{{ qty(m.qty) }}</span>
				</li>
			</ul>
			<p v-if="b.moves.length >= 30" class="-mt-2 mb-4 text-xs text-ink-gray-5">The latest 30. <a :href="`/app/query-report/Stock Ledger?batch_no=${encodeURIComponent(b.batch_no)}`" class="underline">All in the Stock Ledger</a></p>

			<button v-if="b.can_edit" type="button" class="text-sm text-ink-gray-6 hover:text-ink-gray-9" @click="toggle">{{ b.disabled ? "Switch it back on" : "Switch it off (no longer picked)" }}</button>
		</template>
	</div>

	<Dialog v-model:open="dlg" :title="`Correct ${b?.batch_no || ''}'s dates`" size="sm">
		<div class="space-y-3">
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Expires</span>
				<DateField v-model="v.expiry_date" />
			</label>
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Manufactured</span>
				<DateField v-model="v.manufacturing_date" :max="today" />
			</label>
			<p class="text-xs text-ink-gray-5">For a date typed wrong on receiving. The change is noted on the batch.</p>
			<ErrorNote v-if="dlgError" :text="dlgError" />
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="dlg = false">Not now</Button>
				<Button variant="solid" :loading="busy" @click="save">Save</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, reactive, ref, watch } from "vue";
import { Button, Dialog, toast } from "frappe-ui";
import DateField from "@/components/DateField.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import DetailSkeleton from "@/components/skeletons/DetailSkeleton.vue";
import { api, errorText } from "@/api";
import { date, qty } from "@/format";
import { confirmAction } from "@/leave";

const props = defineProps({ name: String });
const b = ref(null);
const error = ref("");
const today = new Date().toISOString().slice(0, 10);
const dateTime = (v) => {
	const d = new Date(String(v).replace(" ", "T"));
	return isNaN(d) ? v : d.toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
};

async function load() {
	error.value = "";
	try {
		b.value = await api("rx_ui.api.batches.get", { batch_no: decodeURIComponent(props.name) });
	} catch (e) {
		error.value = errorText(e);
	}
}
watch(() => props.name, () => ((b.value = null), load()), { immediate: true });

// back to its supplier: from here or from the branch's Expired-Damaged (written off)
const returnLink = computed(() => (b.value?.return_to ? { path: "/supplier-return", query: { supplier: b.value.return_to, batch: b.value.batch_no } } : null));

const dlg = ref(false);
const busy = ref(false);
const dlgError = ref("");
const v = reactive({ expiry_date: null, manufacturing_date: null });
function edit() {
	Object.assign(v, { expiry_date: b.value.expiry_date, manufacturing_date: b.value.manufacturing_date });
	dlgError.value = "";
	dlg.value = true;
}
async function save() {
	busy.value = true;
	dlgError.value = "";
	try {
		b.value = await api("rx_ui.api.batches.save", { batch_no: b.value.batch_no, ...v });
		dlg.value = false;
		toast.success("Dates corrected");
	} catch (e) {
		dlgError.value = errorText(e);
	} finally {
		busy.value = false;
	}
}
async function toggle() {
	const off = !b.value.disabled;
	if (off && !(await confirmAction(`Switch off ${b.value.batch_no}?`, "It won't be picked on sales or transfers until it's switched back on. Its stock stays.", "Switch off", "gray"))) return;
	try {
		b.value = await api("rx_ui.api.batches.toggle", { batch_no: b.value.batch_no, disabled: off ? 1 : 0 });
		toast.success(off ? "Switched off" : "Switched back on");
	} catch (e) {
		toast.error(errorText(e));
	}
}
</script>
