<!-- /branches: the branches the person works with (rx_setup's Rx Branch, through
     rx_ui.api.branches): shop or central store, open or closed, tills, staff; each opens its
     page. The RxPharm administrator can add one. -->
<template>
	<PageTop title="Branches" subtitle="Shops, stores and their tills" back="/">
		<template #actions>
			<a href="/app/rx-branch" title="In the desk"><Button variant="ghost" size="sm" icon-left="lucide-external-link">In the desk</Button></a>
			<Button v-if="o?.can_add" variant="solid" size="sm" icon-left="lucide-plus" @click="adding = true">Add branch</Button>
		</template>
		<template #mobile>
			<a href="/app/rx-branch"><Button variant="ghost" size="md" icon="lucide-external-link" label="In the desk" /></a>
			<Button v-if="o?.can_add" variant="ghost" size="md" icon="lucide-plus" label="Add branch" @click="adding = true" />
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<ListSkeleton v-if="!o && !error" class="mt-2" />
		<template v-else-if="o">
			<div v-if="!o.rows.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">No branches yet.</div>
			<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<li v-for="r in o.rows" :key="r.name">
					<RouterLink :to="`/branches/${encodeURIComponent(r.name)}`" class="flex items-center gap-3 px-4 py-3 hover:bg-surface-gray-1" :class="r.status === 'Closed' ? 'opacity-60' : ''">
						<span class="grid size-9 shrink-0 place-items-center rounded-full bg-surface-gray-2 text-ink-gray-6"><span :class="r.central_store ? 'lucide-warehouse' : 'lucide-store'" class="size-4" /></span>
						<div class="min-w-0 flex-1">
							<div class="flex flex-wrap items-center gap-2">
								<span class="text-sm font-medium text-ink-gray-9">{{ r.name }}</span>
								<span v-if="r.code" class="font-mono text-xs text-ink-gray-5">{{ r.code }}</span>
								<Badge v-if="r.status === 'Closed'" theme="gray" label="Closed" />
								<Badge v-if="r.central_store" theme="blue" :label="r.sells_by_order ? 'Central store · sells by order' : 'Central store'" />
							</div>
							<div class="truncate text-xs text-ink-gray-5">{{ [r.central_store ? null : `${r.tills} till${r.tills === 1 ? "" : "s"}`, `${r.staff} staff`, r.supplied_by ? `supplied by ${r.supplied_by}` : null, r.city, r.phone].filter(Boolean).join(" · ") }}</div>
						</div>
						<span class="lucide-chevron-right size-4 shrink-0 text-ink-gray-4" />
					</RouterLink>
				</li>
			</ul>
					</template>
	</div>
	<Dialog v-model:open="adding" title="New branch" size="md">
		<div class="space-y-3">
			<div class="grid grid-cols-[minmax(0,1fr)_7rem] gap-3">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Name <span class="text-ink-red-6">*</span></span>
					<input v-model="n.branch_name" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="e.g. Tema" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Code</span>
					<input v-model="n.code" maxlength="6" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm uppercase placeholder:normal-case" placeholder="e.g. TMA" />
				</label>
			</div>
			<Checkbox v-model="n.central_store" size="sm" label="A central store (holds and sends stock; no tills)" />
			<Checkbox v-if="n.central_store" v-model="n.sells_by_order" size="sm" label="Also sells by order (wholesale)" />
			<div v-else class="grid grid-cols-2 gap-3">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Tills</span>
					<input v-model.number="n.till_count" type="number" min="1" max="20" step="1" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-end text-sm tabular-nums" />
				</label>
				<label v-if="o?.stores.length" class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Supplied by</span>
					<Choice v-model="n.supplied_by" :options="[{ value: '', label: 'None' }, ...o.stores]" label="Supplied by" />
				</label>
			</div>
			<p class="text-xs text-ink-gray-5">Rx Setup then makes its warehouses, cost center, tills and payment methods. Address and the rest go on its page.</p>
			<ErrorNote v-if="addError" :text="addError" />
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="adding = false">Cancel</Button>
				<Button variant="solid" icon-left="lucide-check" :loading="busy" :disabled="!n.branch_name.trim()" @click="add">Add branch</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { reactive, ref } from "vue";
import { useRouter } from "vue-router";
import { Badge, Button, Checkbox, Dialog, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { api, errorText } from "@/api";

const router = useRouter();
const o = ref(null);
const error = ref("");
const adding = ref(false);
const busy = ref(false);
const addError = ref("");
const n = reactive({ branch_name: "", code: "", central_store: false, sells_by_order: false, till_count: 1, supplied_by: "" });

async function add() {
	busy.value = true;
	addError.value = "";
	try {
		const r = await api("rx_ui.api.branches.save", { values: { ...n, central_store: n.central_store ? 1 : 0, sells_by_order: n.central_store && n.sells_by_order ? 1 : 0, code: n.code.trim().toUpperCase() } });
		toast.success(`${r.name} added: Rx Setup is setting it up`);
		adding.value = false;
		router.push(`/branches/${encodeURIComponent(r.name)}`);
	} catch (e) {
		addError.value = errorText(e);
	} finally {
		busy.value = false;
	}
}

(async () => {
	try {
		o.value = await api("rx_ui.api.branches.overview");
	} catch (e) {
		error.value = errorText(e);
	}
})();
</script>
