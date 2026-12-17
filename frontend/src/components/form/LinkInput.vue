<!-- A link field: type to search the server's choices for it, pick one. -->
<template>
	<div ref="root" class="relative">
		<div
			class="flex h-9 items-center rounded-4 border bg-surface-base px-2.5 text-sm"
			:class="open ? 'border-outline-gray-4' : 'border-outline-gray-2'"
		>
			<input
				ref="input"
				v-model="txt"
				class="border-0 p-0 text-sm shadow-none focus:ring-0 min-w-0 flex-1 bg-transparent text-ink-gray-9 placeholder:text-ink-gray-4 focus:outline-none"
				:placeholder="placeholder || 'Search'"
				:aria-label="label"
				autocomplete="off"
				@focus="start"
				@input="ask"
				@keydown.down.prevent="move(1)"
				@keydown.up.prevent="move(-1)"
				@keydown.enter.prevent="choose(results[active])"
				@keydown.esc="open = false"
			/>
			<button v-if="modelValue" class="ml-1 text-ink-gray-4 hover:text-ink-gray-7" aria-label="Clear" @click="clear">
				<span class="lucide-x size-4" />
			</button>
			<span v-else class="lucide-chevrons-up-down ml-1 size-4 text-ink-gray-4" />
		</div>
		<ul
			v-if="open"
			class="absolute inset-x-0 z-30 mt-1 max-h-64 overflow-auto rounded-6 border border-outline-gray-2 bg-surface-base py-1 shadow-lg"
		>
			<li v-if="busy && !results.length" class="px-3 py-2 text-sm text-ink-gray-5">Searching…</li>
			<li v-else-if="!results.length" class="px-3 py-2 text-sm text-ink-gray-5">Nothing found</li>
			<li v-for="(r, i) in results" :key="r.value">
				<button
					class="w-full px-3 py-2 text-left"
					:class="i === active ? 'bg-surface-gray-2' : 'hover:bg-surface-gray-1'"
					@mousedown.prevent="choose(r)"
				>
					<div class="text-sm text-ink-gray-9">{{ r.label }}</div>
					<div v-if="r.description || r.label !== r.value" class="text-xs text-ink-gray-5">{{ r.description || r.value }}</div>
				</button>
			</li>
		</ul>
	</div>
</template>

<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from "vue";

const props = defineProps({ modelValue: [String, null], display: String, label: String, placeholder: String, search: Function });
const emit = defineEmits(["update:modelValue"]);
const txt = ref(props.display || props.modelValue || "");
const open = ref(false);
const busy = ref(false);
const results = ref([]);
const active = ref(0);
const root = ref(null);
let ask_n = 0;
let timer = null;

watch(
	() => [props.modelValue, props.display],
	([v, d]) => {
		if (!open.value) txt.value = d || v || "";
	},
);

async function run(q) {
	const n = ++ask_n;
	busy.value = true;
	try {
		const got = await props.search(q);
		if (n === ask_n) {
			results.value = got || [];
			active.value = 0;
		}
	} catch {
		if (n === ask_n) results.value = [];
	} finally {
		if (n === ask_n) busy.value = false;
	}
}

function start() {
	open.value = true;
	run(txt.value === (props.display || props.modelValue) ? "" : txt.value);
}

function ask() {
	open.value = true;
	clearTimeout(timer);
	timer = setTimeout(() => run(txt.value), 200);
}

function move(d) {
	if (!results.value.length) return;
	active.value = (active.value + d + results.value.length) % results.value.length;
}

function choose(r) {
	if (!r) return;
	emit("update:modelValue", r.value, r.label);
	txt.value = r.label;
	open.value = false;
}

function clear() {
	emit("update:modelValue", null, null);
	txt.value = "";
}

function outside(e) {
	if (open.value && root.value && !root.value.contains(e.target)) {
		open.value = false;
		txt.value = props.display || props.modelValue || "";
	}
}
onMounted(() => document.addEventListener("mousedown", outside));
onBeforeUnmount(() => document.removeEventListener("mousedown", outside));
</script>
