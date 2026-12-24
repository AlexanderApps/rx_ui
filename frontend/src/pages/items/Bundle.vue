<!-- /bundles/new and /bundles/<bundle>: a product bundle (rx_ui.api.bundles). Its name (a new
     item of its own, not kept in stock, coded from its group), the items in it with their
     quantities, and its price, with what the items come to at their own prices beside it.
     Turn it off to stop selling it. -->
<template>
	<PageTop :title="isNew ? 'New bundle' : v.item_name || name" :subtitle="isNew ? 'Items sold together as one' : name" :crumbs="[{ label: 'Product bundles', to: '/bundles' }]">
		<template v-if="ctx?.desk_url" #actions>
			<a :href="ctx.desk_url"><Button variant="ghost" size="sm" icon="lucide-external-link" label="Open in the desk" /></a>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<DetailSkeleton v-if="!ctx && !error" :heading="false" :fields="4" :lines="3" />
		<div v-else-if="ctx" class="grid items-start gap-x-6 gap-y-5 @3xl:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
			<section class="space-y-3">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Name <span class="text-ink-red-6">*</span></span>
					<input v-model="v.item_name" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="e.g. Malaria pack (adult)" />
				</label>
				<div v-if="isNew" class="grid grid-cols-2 gap-3">
					<label class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Group <span class="text-ink-red-6">*</span></span>
						<Choice v-model="v.item_group" :options="ctx.groups" label="Group" placeholder="Choose" @change="code" />
					</label>
					<label class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Code</span>
						<input v-if="typed" v-model="v.item_code" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm uppercase" placeholder="Type the code" />
						<div v-else class="flex h-9 items-center rounded-4 bg-surface-gray-2 px-2.5 text-sm text-ink-gray-7">{{ codeInfo?.code || "—" }}</div>
					</label>
				</div>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Description</span>
					<input v-model="v.description" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="Optional: shown on the sale" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Price{{ ctx.price_list ? ` (${ctx.price_list})` : "" }}</span>
					<input v-model.number="v.price" type="number" inputmode="decimal" min="0" step="0.01" :disabled="!ctx.can_price || !ctx.price_list" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm tabular-nums disabled:opacity-60" :placeholder="ctx.can_price ? 'Bundle price' : 'set by a price manager'" />
					<span v-if="parts" class="mt-1 block text-xs text-ink-gray-5">
						The items come to {{ m(parts) }}<template v-if="v.price && v.price < parts"> · {{ Math.round((1 - v.price / parts) * 100) }}% off</template><template v-if="missingPrice"> ({{ missingPrice }} without a price)</template>
						<button v-if="ctx.can_price && !v.price" type="button" class="ms-1 font-medium text-ink-gray-7 underline" @click="v.price = Math.round(parts * 100) / 100">Use it</button>
					</span>
				</label>
				<Checkbox v-if="!isNew" v-model="v.disabled" size="md" label="Turned off (not sold)" />
			</section>

			<section>
				<h3 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">In the bundle <span class="text-ink-red-6">*</span></h3>
				<LinkInput v-model="pick" :search="findItem" label="Add an item" placeholder="Add an item: search by name or code" @update:model-value="add" />
				<ul v-if="rows.length" class="mt-3 divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
					<li v-for="(r, i) in rows" :key="r.item_code" class="flex items-center gap-3 px-3 py-2">
						<div class="min-w-0 flex-1">
							<div class="truncate text-sm text-ink-gray-9">{{ r.item_name }}</div>
							<div class="truncate text-xs text-ink-gray-5">{{ [r.item_code, r.price ? `${m(r.price)} each` : "no price", r.stock ? null : "not a stock item"].filter(Boolean).join(" · ") }}</div>
						</div>
						<QtyStepper v-model="r.qty" :label="`Quantity of ${r.item_name}`" />
						<span class="w-10 truncate text-xs text-ink-gray-5">{{ r.uom }}</span>
						<Button variant="ghost" size="sm" icon="lucide-x" :label="`Remove ${r.item_name}`" @click="rows.splice(i, 1)" />
					</li>
				</ul>
				<p v-else class="mt-3 text-sm text-ink-gray-5">Add the items sold in it. Selling the bundle takes each of them out of stock.</p>
			</section>

			<div class="flex justify-end gap-2 border-t border-outline-gray-1 pt-4 @3xl:col-span-2">
				<p v-if="hint" class="me-auto self-center text-sm text-ink-gray-5">{{ hint }}</p>
				<Button variant="solid" size="md" icon-left="lucide-check" :loading="busy" :disabled="!!hint" @click="save">{{ isNew ? "Make the bundle" : "Save changes" }}</Button>
			</div>
		</div>
	</div>
</template>

<script setup>
import { computed, reactive, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { Button, Checkbox, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import LinkInput from "@/components/form/LinkInput.vue";
import PageTop from "@/components/PageTop.vue";
import QtyStepper from "@/components/QtyStepper.vue";
import DetailSkeleton from "@/components/skeletons/DetailSkeleton.vue";
import { api, errorText } from "@/api";
import { money } from "@/format";
import { useLeaveGuard } from "@/leave";

const props = defineProps({ name: String });
const router = useRouter();
const isNew = computed(() => props.name === "new");
const ctx = ref(null);
const codeInfo = ref(null);
const error = ref("");
const busy = ref(false);
const pick = ref(null);
const rows = ref([]);
const v = reactive({ item_name: "", item_group: null, item_code: "", description: "", price: "", disabled: false });
const saved = ref("");

const m = (x) => money(x, ctx.value?.currency);
const typed = computed(() => codeInfo.value?.mode === "Typed");
const parts = computed(() => rows.value.reduce((s, r) => s + (r.price || 0) * (Number(r.qty) || 0), 0));
const missingPrice = computed(() => rows.value.filter((r) => !r.price).length);
const snap = () => JSON.stringify([v, rows.value.map((r) => [r.item_code, r.qty])]);
const dirty = computed(() => !!ctx.value && snap() !== saved.value);
const hint = computed(() => {
	if (!ctx.value || busy.value) return "";
	if (!v.item_name.trim()) return "Give the bundle a name.";
	if (isNew.value && !v.item_group) return "Choose its group.";
	if (isNew.value && typed.value && !v.item_code.trim()) return "Type its code.";
	if (!rows.value.length) return "Add the items in it.";
	if (rows.value.length === 1 && Number(rows.value[0].qty) === 1) return "Add another item, or more of this one.";
	if (!isNew.value && !dirty.value) return "No changes.";
	return "";
});

const findItem = (txt) => api("rx_ui.api.items.search", { kind: "component", txt });

async function add(code) {
	if (!code) return;
	const have = rows.value.find((r) => r.item_code === code);
	if (have) have.qty = Number(have.qty) + 1;
	else {
		try {
			rows.value.push({ ...(await api("rx_ui.api.bundles.component", { item_code: code })), qty: 1 });
		} catch (e) {
			error.value = errorText(e);
		}
	}
	pick.value = null;
}

async function code() {
	try {
		codeInfo.value = await api("rx_ui.api.items.next_code", { item_group: v.item_group });
	} catch {
		codeInfo.value = null;
	}
}

async function save() {
	busy.value = true;
	error.value = "";
	try {
		const r = await api("rx_ui.api.bundles.save", {
			values: { ...v, disabled: v.disabled ? 1 : 0 },
			rows: rows.value.map((x) => ({ item_code: x.item_code, qty: Number(x.qty), uom: x.uom })),
			name: isNew.value ? null : props.name,
		});
		saved.value = snap();
		toast.success(isNew.value ? `Bundle ${r.item_code} made` : "Saved");
		if (isNew.value) router.replace(`/bundles/${encodeURIComponent(r.name)}`);
		else load(props.name);
	} catch (e) {
		error.value = errorText(e);
		window.scrollTo({ top: 0 });
	} finally {
		busy.value = false;
	}
}

useLeaveGuard(() => dirty.value && !busy.value);

async function load(n) {
	error.value = "";
	try {
		const c = await api("rx_ui.api.bundles.context", { name: n === "new" ? null : n });
		ctx.value = c;
		codeInfo.value = c.code;
		Object.assign(v, { item_name: c.item_name || "", item_group: c.item_group || c.group, item_code: "", description: c.description || "", price: c.price || "", disabled: !!c.disabled });
		rows.value = (c.rows || []).map((r) => ({ ...r }));
		saved.value = snap();
		if (n === "new" && v.item_group) code();
	} catch (e) {
		error.value = errorText(e);
	}
}
watch(() => props.name, load, { immediate: true });
</script>
