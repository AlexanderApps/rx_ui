<template>
	<section>
		<!-- the supplier's invoice to hand (a PDF, a photo, their spreadsheet): read it in, review,
		     and its receipt comes back here to check and receive -->
		<RouterLink
			v-if="canImport"
			to="/invoice-imports/new"
			class="mb-4 flex items-center gap-3 rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3 hover:border-outline-gray-3"
		>
			<span class="lucide-file-input size-5 text-ink-gray-6" aria-hidden="true" />
			<span class="min-w-0 flex-1">
				<span class="block text-sm font-medium text-ink-gray-9">From the supplier's invoice</span>
				<span class="block text-xs text-ink-gray-5">Read their PDF, photo or spreadsheet into the lines, batches and expiry</span>
			</span>
			<span class="lucide-chevron-right size-4 text-ink-gray-4" aria-hidden="true" />
		</RouterLink>
		<h2 class="mb-2 text-sm font-medium text-ink-gray-6">Who is it from?</h2>
		<TextInput
			ref="box"
			v-model="txt"
			type="search"
			size="lg"
			variant="outline"
			placeholder="Search supplier"
			:debounce="250"
			autofocus
		>
			<template #prefix><span class="lucide-search size-4 text-ink-gray-5" /></template>
		</TextInput>
		<ul class="mt-3 divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
			<li v-if="busy && !list.length" class="px-4 py-3 text-sm text-ink-gray-5">Searching…</li>
			<li v-else-if="!list.length" class="px-4 py-3 text-sm text-ink-gray-5">No supplier found</li>
			<li v-for="sup in list" :key="sup.name">
				<button class="flex w-full items-center gap-3 px-4 py-3 text-left hover:bg-surface-gray-1" @click="r.pickSupplier(sup)">
					<div class="min-w-0 flex-1">
						<div class="truncate font-medium text-ink-gray-9">{{ sup.supplier_name || sup.name }}</div>
						<div v-if="sup.supplier_name && sup.supplier_name !== sup.name" class="truncate text-xs text-ink-gray-5">{{ sup.name }}</div>
					</div>
					<Badge v-if="sup.open_orders" theme="blue" :label="`${sup.open_orders} to receive`" />
					<span class="lucide-chevron-right size-4 text-ink-gray-4" />
				</button>
			</li>
		</ul>
	</section>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { Badge, TextInput } from "frappe-ui";
import { bootNow } from "@/boot";

const props = defineProps({ r: Object });
const canImport = computed(() => (bootNow()?.actions || []).some((a) => a.key === "invoice-imports"));
const txt = ref("");
const list = ref([]);
const busy = ref(false);
let ask = 0;

async function search() {
	const n = ++ask;
	busy.value = true;
	try {
		const got = await props.r.searchSuppliers(txt.value);
		if (n === ask) list.value = got;
	} finally {
		if (n === ask) busy.value = false;
	}
}
watch(txt, search, { immediate: true });
</script>
