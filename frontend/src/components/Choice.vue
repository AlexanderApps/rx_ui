<!-- A dropdown, on frappe-ui's Combobox: options as {value, label, description?} (or plain
     strings). Long lists (more than 7) are searchable as you type; short ones open a list.
     height: match the inputs beside it (8, 9 or 10); invalid: a red border (nothing chosen
     where something must be). Emits update:modelValue and, once chosen, change. -->
<template>
	<Combobox
		class="rx-choice"
		:class="[uid, `rx-choice-${height}`, { 'rx-choice-invalid': invalid }]"
		:model-value="modelValue ?? null"
		:options="opts"
		:trigger="search ? 'input' : 'button'"
		:hide-search="!search"
		:placeholder="placeholder"
		:empty-text="emptyText"
		:disabled="disabled"
		:variant="variant"
		size="md"
		:aria-label="label"
		@update:model-value="pick"
	/>
</template>

<script setup>
import { computed, nextTick, onMounted, watch } from "vue";
import { Combobox } from "frappe-ui";

const props = defineProps({
	modelValue: { type: [String, Number, null], default: null },
	options: { type: Array, default: () => [] },
	placeholder: { type: String, default: "Choose" },
	label: String, // for screen readers (the visible label is the page's)
	height: { type: String, default: "9" },
	invalid: Boolean,
	disabled: Boolean,
	searchable: { type: Boolean, default: undefined },
	emptyText: { type: String, default: "Nothing matches" },
	variant: { type: String, default: "outline" },
});
const emit = defineEmits(["update:modelValue", "change"]);

const opts = computed(() =>
	props.options.map((o) => (typeof o === "object" && o !== null ? { label: String(o.label ?? o.value), value: o.value, description: o.description, disabled: o.disabled } : { label: String(o), value: o })),
);
const search = computed(() => (props.searchable === undefined ? opts.value.length > 7 : props.searchable));

// a button trigger (short lists) doesn't take aria-label from the props: name it here
const uid = `rx-choice-u${Math.random().toString(36).slice(2, 9)}`;
function name() {
	nextTick(() => {
		const el = document.querySelector(`.${uid}`);
		if (el?.tagName === "BUTTON" && props.label) el.setAttribute("aria-label", props.label);
	});
}
onMounted(name);
watch(search, name);

function pick(v) {
	const val = v === undefined ? null : v;
	if (val === props.modelValue) return;
	emit("update:modelValue", val);
	emit("change", val);
}
</script>

<style>
/* the root is frappe-ui's trigger: as tall as the plain inputs beside it, full width like them */
.rx-choice {
	width: 100%;
}
/* text the size of the plain inputs beside it (base on phones, sm from 640px) */
.rx-choice,
.rx-choice input {
	font-size: 1rem;
}
@media (min-width: 640px) {
	.rx-choice,
	.rx-choice input {
		font-size: 0.875rem;
	}
}
.rx-choice.rx-choice-9 {
	min-height: 2.25rem;
}
.rx-choice.rx-choice-10 {
	min-height: 2.5rem;
}
.rx-choice.rx-choice-invalid {
	border-color: var(--outline-red-3, #f87171) !important;
}
</style>
