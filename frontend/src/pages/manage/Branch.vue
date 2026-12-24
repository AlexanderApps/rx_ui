<!-- /branches/<name>: one branch (rx_ui.api.branches.branch). Details and tills (how many, or
     named) changed by the owner, saved through rx_setup then applied for that branch; each
     till's POS profile as rx_setup made it (warehouse, price list, ways to pay, who uses it,
     open now), read only, with the desk for the rest; close or reopen the branch. -->
<template>
	<PageTop :desk="`/app/rx-branch/${encodeURIComponent(name)}`" :title="name" :subtitle="d ? (d.central_store ? 'Central store' : 'Shop') + (d.status === 'Closed' ? ' · closed' : '') : ''" back="/branches" :crumbs="[{ label: 'Branches', to: '/branches' }]" />
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<DetailSkeleton v-if="!d && !error" :heading="false" :fields="6" :lines="3" />
		<div v-else-if="d" class="grid items-start gap-5 @3xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
			<section class="space-y-3 rounded-6 border border-outline-gray-1 bg-surface-base p-4">
				<h3 class="text-sm font-medium text-ink-gray-8">Details</h3>
				<fieldset :disabled="!d.can_edit" class="space-y-3">
					<div class="grid grid-cols-[7rem_minmax(0,1fr)] gap-3">
						<label class="block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">Code</span>
							<input v-model="v.code" maxlength="6" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm uppercase placeholder:normal-case" placeholder="e.g. ADN" />
						</label>
						<label class="block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">Phone</span>
							<input v-model="v.phone" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" />
						</label>
					</div>
					<div class="grid grid-cols-2 gap-3">
						<label class="block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">Email</span>
							<input v-model="v.email" type="email" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" />
						</label>
						<label class="block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">Pharmacy licence no.</span>
							<input v-model="v.licence_no" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="On receipts, if chosen" />
						</label>
					</div>
					<label class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Address</span>
						<input v-model="v.address_line1" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="Street, landmark" />
						<input v-model="v.address_line2" class="mt-2 h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="More (optional)" />
					</label>
					<div class="grid grid-cols-3 gap-3">
						<input v-model="v.city" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="City" aria-label="City" />
						<input v-model="v.region" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="Region" aria-label="Region" />
						<input v-model="v.postal_code" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="Postal code" aria-label="Postal code" />
					</div>
					<label v-if="!d.central_store && d.stores.length" class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Usually supplied by</span>
						<Choice v-model="v.supplied_by" :options="[{ value: '', label: 'None' }, ...d.stores]" label="Supplied by" />
					</label>
					<div v-if="!d.central_store" class="rounded-6 border border-outline-gray-1 p-3">
						<div class="mb-2 flex items-center justify-between gap-2">
							<span class="text-xs font-medium text-ink-gray-6">Tills</span>
							<div class="flex gap-1 rounded-4 bg-surface-gray-2 p-0.5 text-xs" role="radiogroup" aria-label="Till names">
								<button v-for="k in ['Numbered', 'Named']" :key="k" type="button" role="radio" :aria-checked="v.till_naming === k" class="rounded-3 px-2 py-0.5" :class="v.till_naming === k ? 'bg-surface-base text-ink-gray-9 shadow-sm' : 'text-ink-gray-6'" @click="v.till_naming = k">{{ k }}</button>
							</div>
						</div>
						<div v-if="v.till_naming === 'Numbered'" class="flex items-center gap-2">
							<input v-model.number="v.till_count" type="number" min="1" max="20" step="1" class="h-9 w-20 rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-end text-sm tabular-nums" aria-label="How many tills" />
							<span class="text-sm text-ink-gray-6">till{{ v.till_count === 1 ? "" : "s" }}: Till 1<template v-if="v.till_count > 1">, Till 2{{ v.till_count > 2 ? ", …" : "" }}</template></span>
						</div>
						<div v-else class="space-y-2">
							<div v-for="(t, i) in v.till_names" :key="i" class="flex gap-2">
								<input v-model="v.till_names[i]" class="h-9 min-w-0 flex-1 rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="e.g. Front, Drive-through" :aria-label="`Till ${i + 1}`" />
								<Button variant="ghost" size="sm" icon="lucide-x" :label="`Remove till ${i + 1}`" @click="v.till_names.splice(i, 1)" />
							</div>
							<Button variant="subtle" size="sm" icon-left="lucide-plus" @click="v.till_names.push('')">Add a till</Button>
						</div>
						<p class="mt-2 text-xs text-ink-gray-5">Each till gets its own POS profile. A till you take away has its profile turned off, not deleted.</p>
					</div>
				</fieldset>
				<template v-if="d.can_edit">
					<ErrorNote v-if="saveError" :text="saveError" />
					<div class="flex flex-wrap items-center justify-end gap-2 border-t border-outline-gray-1 pt-3">
						<Button variant="subtle" size="sm" :theme="d.status === 'Closed' ? 'gray' : 'red'" :loading="busy === 'status'" @click="toggleStatus">{{ d.status === "Closed" ? "Reopen branch" : "Close branch" }}</Button>
						<span class="flex-1" />
						<Button v-if="dirty" variant="ghost" size="md" @click="reset">Undo</Button>
						<Button variant="solid" size="md" icon-left="lucide-check" :loading="busy === 'save'" :disabled="!dirty" @click="save">Save</Button>
					</div>
				</template>
				<p v-else class="text-xs text-ink-gray-5">Only the owner changes branches.</p>
			</section>

			<div class="space-y-3">
				<p v-if="!d.applied" class="rounded-6 bg-surface-blue-1 px-3 py-2 text-sm text-ink-blue-7">Rx Setup is still setting this branch up.</p>
				<section v-for="t in allTills" :key="t.name || t.till" class="rounded-6 border border-outline-gray-1 bg-surface-base p-4" :class="t.disabled ? 'opacity-60' : ''">
					<div class="flex flex-wrap items-center gap-2">
						<span class="lucide-monitor size-4 text-ink-gray-5" />
						<span class="text-sm font-medium text-ink-gray-9">{{ t.till }}</span>
						<span v-if="t.name && t.name !== t.till" class="text-xs text-ink-gray-5">{{ t.name }}</span>
						<Badge v-if="t.disabled" theme="gray" label="No longer used" />
						<Badge v-else-if="t.open" theme="green" :label="`Open · ${t.open}`" />
						<a v-if="t.desk_url" :href="t.desk_url" class="ms-auto text-xs text-ink-gray-5 hover:text-ink-gray-8" :aria-label="`${t.till} in the desk`"><span class="lucide-external-link size-3.5" /></a>
					</div>
					<p v-if="t.missing" class="mt-1 text-xs text-ink-gray-5">Not made yet.</p>
					<dl v-else class="mt-2 grid grid-cols-[7rem_minmax(0,1fr)] gap-x-3 gap-y-1 text-sm">
						<dt class="text-ink-gray-5">Warehouse</dt><dd class="truncate text-ink-gray-8">{{ t.warehouse || "—" }}</dd>
						<dt class="text-ink-gray-5">Price list</dt><dd class="truncate text-ink-gray-8">{{ t.price_list || "—" }}</dd>
						<dt class="text-ink-gray-5">Ways to pay</dt><dd class="text-ink-gray-8">{{ (t.payments || []).join(", ") || "—" }}</dd>
						<dt class="text-ink-gray-5">Used by</dt><dd class="text-ink-gray-8">{{ (t.users || []).join(", ") || "Nobody yet" }}</dd>
					</dl>
				</section>
				<section v-if="d.warehouses.length" class="rounded-6 border border-outline-gray-1 bg-surface-base p-4">
					<h3 class="mb-2 text-sm font-medium text-ink-gray-8">Warehouses</h3>
					<dl class="grid grid-cols-[7rem_minmax(0,1fr)] gap-x-3 gap-y-1 text-sm">
						<template v-for="w in d.warehouses" :key="w.warehouse"><dt class="text-ink-gray-5">{{ w.type }}</dt><dd class="truncate text-ink-gray-8">{{ w.warehouse }}</dd></template>
					</dl>
				</section>
				<p class="text-xs text-ink-gray-5">Tills follow the setup: ways to pay, price lists and who uses each till come from Rx Setup (payment methods, Pricing, Staff).</p>
			</div>
		</div>
	</div>
</template>

<script setup>
import { computed, reactive, ref } from "vue";
import { Badge, Button, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import DetailSkeleton from "@/components/skeletons/DetailSkeleton.vue";
import { api, errorText } from "@/api";
import { confirmAction, useLeaveGuard } from "@/leave";

const props = defineProps({ name: String });
const FIELDS = ["code", "phone", "email", "licence_no", "address_line1", "address_line2", "city", "region", "postal_code", "supplied_by", "till_naming", "till_count"];
const d = ref(null);
const v = reactive({ till_names: [] });
const error = ref("");
const saveError = ref("");
const busy = ref("");

const snap = (x) => JSON.stringify([...FIELDS.map((f) => x[f] ?? ""), (x.till_names || []).map((s) => (s || "").trim()).filter(Boolean)]);
const dirty = computed(() => !!d.value && snap(v) !== snap(d.value));
useLeaveGuard(() => dirty.value && !busy.value);
const allTills = computed(() => [...(d.value?.tills || []), ...(d.value?.manager_pos ? [{ ...d.value.manager_pos, till: "Manager POS" }] : [])]);

function reset() {
	for (const f of FIELDS) v[f] = d.value[f] ?? "";
	v.till_count = d.value.till_count || 1;
	v.till_names = [...(d.value.till_names || [])];
	if (v.till_naming === "Named" && !v.till_names.length) v.till_names = [""];
}

async function load() {
	error.value = "";
	try {
		d.value = await api("rx_ui.api.branches.branch", { name: props.name });
		reset();
	} catch (e) {
		error.value = errorText(e);
	}
}

async function save() {
	busy.value = "save";
	saveError.value = "";
	try {
		const values = { ...Object.fromEntries(FIELDS.map((f) => [f, v[f]])), code: (v.code || "").trim().toUpperCase(), till_names: v.till_names.filter((s) => (s || "").trim()) };
		await api("rx_ui.api.branches.save", { name: props.name, values });
		toast.success("Saved: Rx Setup is bringing the branch up to date");
		await load();
	} catch (e) {
		saveError.value = errorText(e);
	} finally {
		busy.value = "";
	}
}

async function toggleStatus() {
	const closing = d.value.status !== "Closed";
	if (closing && !(await confirmAction(`Close ${props.name}?`, "Its tills, its warehouses without stock and its own payment methods are turned off, and staff who work only here lose access. Nothing is deleted; you can reopen it.", "Close branch"))) return;
	busy.value = "status";
	saveError.value = "";
	try {
		await api("rx_ui.api.branches.set_status", { name: props.name, status: closing ? "Closed" : "Active" });
		toast.success(closing ? `${props.name} closed` : `${props.name} reopened`);
		await load();
	} catch (e) {
		saveError.value = errorText(e);
	} finally {
		busy.value = "";
	}
}

load();
</script>
