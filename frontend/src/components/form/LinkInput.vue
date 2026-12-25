<!-- A link field, on frappe-ui's Combobox: the server's choices for what's typed (search),
     the one chosen kept among them so its label shows. Emits (value, label). variant: outline
     (a form) or subtle (filled: a report's filters). -->
<template>
	<Combobox
		class="rx-choice rx-choice-9"
		:model-value="modelValue || null"
		:options="options"
		v-model:query="query"
		:filterable="false"
		:loading="busy && !results.length"
		:placeholder="placeholder || 'Search'"
		empty-text="Nothing found"
		:variant="variant"
		size="md"
		:aria-label="label"
		@update:open="onOpen"
		@update:model-value="choose"
	/>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { Combobox } from "frappe-ui";

const props = defineProps({ modelValue: [String, null], display: String, label: String, placeholder: String, search: Function, variant: { type: String, default: "outline" } });
const emit = defineEmits(["update:modelValue"]);
const query = ref("");
const results = ref([]);
const busy = ref(false);
const chosen = ref(props.modelValue ? { value: props.modelValue, label: props.display || props.modelValue } : null);
let n = 0;
let timer = null;

watch(
	() => [props.modelValue, props.display],
	([v, d]) => {
		chosen.value = v ? { value: v, label: d || (chosen.value?.value === v ? chosen.value.label : v) } : null;
	},
);

// the chosen one stays in the list (its label in the box), with what the server found
const options = computed(() => {
	const rows = results.value.map((r) => ({ value: r.value, label: r.label || r.value, description: r.description || (r.label && r.label !== r.value ? r.value : "") }));
	if (chosen.value && !rows.some((r) => r.value === chosen.value.value)) rows.unshift({ ...chosen.value });
	return rows;
});

async function run(q) {
	const me = ++n;
	busy.value = true;
	try {
		const got = await props.search(q);
		if (me === n) results.value = got || [];
	} catch {
		if (me === n) results.value = [];
	} finally {
		if (me === n) busy.value = false;
	}
}

watch(query, (q) => {
	clearTimeout(timer);
	timer = setTimeout(() => run(q || ""), 200);
});

function onOpen(open) {
	if (open) {
		query.value = "";
		run("");
	}
}

function choose(v) {
	if (!v) {
		chosen.value = null;
		emit("update:modelValue", null, null);
		return;
	}
	const r = options.value.find((o) => o.value === v);
	chosen.value = { value: v, label: r?.label || v };
	emit("update:modelValue", v, chosen.value.label);
}
</script>
