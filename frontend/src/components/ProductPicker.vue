<!-- What a customer asked for: typed freely, or one of our items / an earlier ask picked from
     the suggestions as it's typed (rx_stock's suggestions, close spellings too). v-model is
     { product, item }. -->
<template>
	<div class="relative">
		<div v-if="modelValue?.item" class="flex h-9 items-center gap-2 rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm">
			<span class="lucide-package size-4 text-ink-gray-5" />
			<span class="min-w-0 flex-1 truncate text-ink-gray-9">{{ modelValue.product }}</span>
			<button type="button" class="text-ink-gray-5 hover:text-ink-gray-9" :aria-label="`Clear ${modelValue.product}`" @click="clear"><span class="lucide-x size-4" /></button>
		</div>
		<input v-else :value="modelValue?.product || ''" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" :placeholder="placeholder || 'What they asked for'" :aria-label="label || 'Product'" autocomplete="off" @input="typed($event.target.value)" @focus="focused = true" @blur="later" @keydown.down.prevent="move(1)" @keydown.up.prevent="move(-1)" @keydown.enter.prevent="pickActive" />
		<ul v-if="focused && opts.length" class="absolute z-20 mt-1 max-h-64 w-full overflow-auto rounded-6 border border-outline-gray-2 bg-surface-base py-1 shadow-lg">
			<li v-for="(o, i) in opts" :key="o.key">
				<button type="button" class="flex w-full items-center gap-2 px-3 py-1.5 text-start text-sm" :class="i === active ? 'bg-surface-gray-2' : 'hover:bg-surface-gray-1'" @mousedown.prevent="pick(o)">
					<span :class="o.item ? 'lucide-package' : 'lucide-message-circle-question-mark'" class="size-4 shrink-0 text-ink-gray-5" />
					<span class="min-w-0 flex-1 truncate text-ink-gray-9">{{ o.label }}</span>
					<span class="shrink-0 text-xs text-ink-gray-5">{{ o.hint }}</span>
				</button>
			</li>
		</ul>
	</div>
</template>

<script setup>
import { ref } from "vue";
import { api } from "@/api";

const props = defineProps({ modelValue: Object, placeholder: String, label: String });
const emit = defineEmits(["update:modelValue"]);
const opts = ref([]);
const focused = ref(false);
const active = ref(-1);
let timer = null;
let seq = 0;

function typed(text) {
	emit("update:modelValue", { ...(props.modelValue || {}), product: text, item: null });
	clearTimeout(timer);
	timer = setTimeout(() => look(text), 200);
}

async function look(text) {
	const n = ++seq;
	if ((text || "").trim().length < 2) {
		opts.value = [];
		return;
	}
	try {
		const r = await api("rx_ui.api.customer_requests.find_products", { txt: text });
		if (n !== seq) return;
		const items = (r.items || []).map((i) => ({ key: "i" + i.item_code, item: i.item_code, label: i.item_name, hint: i.generic || i.item_code }));
		const asks = [...(r.pings || []), ...(r.similar || [])].filter((p, idx, a) => a.findIndex((x) => x.name === p.name) === idx && !p.item).map((p) => ({ key: "p" + p.name, item: null, label: p.product, hint: `asked ${p.pings}×` }));
		opts.value = [...items, ...asks].slice(0, 10);
		active.value = -1;
	} catch {
		opts.value = [];
	}
}

function pick(o) {
	emit("update:modelValue", { ...(props.modelValue || {}), product: o.label, item: o.item });
	opts.value = [];
	focused.value = false;
}
function pickActive() {
	if (active.value >= 0 && opts.value[active.value]) pick(opts.value[active.value]);
	else focused.value = false;
}
function move(d) {
	if (!opts.value.length) return;
	active.value = (active.value + d + opts.value.length) % opts.value.length;
}
function later() {
	setTimeout(() => (focused.value = false), 150);
}
function clear() {
	emit("update:modelValue", { ...(props.modelValue || {}), product: "", item: null });
}
</script>
