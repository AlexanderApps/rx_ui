<template>
	<section class="space-y-3">
		<div class="grid gap-3 sm:grid-cols-2">
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Into</span>
				<select
					v-model="r.s.warehouse"
					class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm text-ink-gray-8 focus:border-outline-gray-4 focus:outline-none"
				>
					<option v-for="w in warehouses" :key="w.name" :value="w.name">{{ w.label }}</option>
				</select>
			</label>
			<TextInput v-model="r.s.reference" variant="outline" label="Supplier's delivery note / invoice no." placeholder="Optional" />
		</div>

		<div v-if="r.s.direct" class="relative">
			<TextInput
				v-model="find"
				type="search"
				size="lg"
				variant="outline"
				placeholder="Scan a barcode or search an item"
				@keydown.enter.prevent="lookup(true)"
				@update:model-value="lookup(false)"
			>
				<template #prefix><span class="lucide-scan-barcode size-4 text-ink-gray-5" /></template>
			</TextInput>
			<ul v-if="found.length" class="absolute inset-x-0 z-20 mt-1 max-h-72 overflow-auto rounded-6 border border-outline-gray-2 bg-surface-base shadow-lg">
				<li v-for="it in found" :key="it.item_code">
					<button class="w-full px-4 py-2.5 text-left hover:bg-surface-gray-1" @click="add(it)">
						<div class="font-medium text-ink-gray-9">{{ it.item_name }}</div>
						<div class="text-xs text-ink-gray-5">{{ it.item_code }}</div>
					</button>
				</li>
			</ul>
		</div>

		<div v-if="!r.s.lines.length" class="rounded-6 border border-dashed border-outline-gray-3 px-4 py-8 text-center text-sm text-ink-gray-5">
			{{ r.s.direct ? "Scan or search the items that arrived." : "Nothing left to receive on this order." }}
		</div>

		<div v-if="!r.s.direct && r.s.lines.length" class="flex items-center justify-between text-xs text-ink-gray-5">
			<span>Quantities start at what's left on the order.</span>
			<button class="font-medium text-ink-gray-7 hover:text-ink-gray-9" @click="zeroAll">Set all to 0</button>
		</div>

		<div class="grid items-start gap-3 @3xl:grid-cols-2">
			<LineCard v-for="line in r.s.lines" :key="line.key" :line="line" :r="r" />
		</div>
	</section>
</template>

<script setup>
import { computed, ref } from "vue";
import { TextInput } from "frappe-ui";
import LineCard from "./LineCard.vue";

const props = defineProps({ r: Object });
const find = ref("");
const found = ref([]);
let ask = 0;
let timer = null;

const warehouses = computed(() => {
	const all = props.r.s.ctx.warehouses;
	const co = props.r.s.order ? all.find((w) => w.name === props.r.s.order.set_warehouse)?.company : null;
	return co ? all.filter((w) => w.company === co) : all;
});

function lookup(now) {
	clearTimeout(timer);
	const run = async () => {
		const txt = find.value.trim();
		const n = ++ask;
		if (!txt) return (found.value = []);
		const got = await props.r.searchItems(txt);
		if (n !== ask) return;
		// a scanned barcode with one match goes straight in
		if (now && got.length === 1) return add(got[0]);
		found.value = got;
	};
	if (now) run();
	else timer = setTimeout(run, 250);
}

function add(it) {
	props.r.addItem(it);
	find.value = "";
	found.value = [];
}

function zeroAll() {
	for (const l of props.r.s.lines) l.qty = 0;
}
</script>
