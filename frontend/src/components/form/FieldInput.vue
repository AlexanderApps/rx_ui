<!-- One field of a simple form, by its type (rx_ui.forms.base.Field). -->
<template>
	<label class="block" :class="{ 'sm:col-span-2': field.type === 'text' }">
		<span v-if="field.type !== 'check'" class="mb-1 block text-xs font-medium text-ink-gray-6">
			{{ field.label }}<span v-if="field.required" class="text-ink-red-7"> *</span>
		</span>
		<LinkInput
			v-if="field.type === 'link'"
			:model-value="modelValue"
			:display="display"
			:label="field.label"
			:search="(t) => search(field.fieldname, t)"
			@update:model-value="(v, l) => emit('update:modelValue', v, l)"
		/>
		<Choice
			v-else-if="field.type === 'select'"
			:model-value="modelValue"
			:options="field.required ? field.options : [{ value: '', label: '—' }, ...field.options]"
			:label="field.label"
			@update:model-value="(v) => emit('update:modelValue', v)"
		/>
		<textarea
			v-else-if="field.type === 'text'"
			:value="modelValue"
			rows="2"
			:class="[box, 'h-auto py-2']"
			@input="emit('update:modelValue', $event.target.value)"
		/>
		<DateField
			v-else-if="field.type === 'date'"
			:model-value="modelValue"
			@update:model-value="(v) => emit('update:modelValue', v)"
		/>
		<div v-else-if="field.type === 'check'" class="pt-5">
			<Checkbox size="md" :model-value="!!modelValue" :label="field.label" @update:model-value="(v) => emit('update:modelValue', v ? 1 : 0)" />
		</div>
		<input
			v-else
			:type="inputType"
			:value="modelValue"
			:inputmode="numeric ? 'decimal' : undefined"
			:step="field.type === 'int' ? 1 : numeric ? 'any' : undefined"
			:class="[box, numeric ? 'tabular-nums' : '']"
			@input="emit('update:modelValue', numeric ? ($event.target.value === '' ? null : Number($event.target.value)) : $event.target.value)"
		/>
		<span v-if="field.description" class="mt-1 block text-xs text-ink-gray-5">{{ field.description }}</span>
	</label>
</template>

<script setup>
import Choice from "@/components/Choice.vue";
import { Checkbox } from "frappe-ui";
import { computed } from "vue";
import DateField from "@/components/DateField.vue";
import LinkInput from "./LinkInput.vue";

const props = defineProps({ field: Object, modelValue: null, display: String, search: Function });
const emit = defineEmits(["update:modelValue"]);
const numeric = computed(() => ["int", "float", "currency"].includes(props.field.type));
const inputType = computed(() => (numeric.value ? "number" : "text"));
const box =
	"h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm text-ink-gray-9 focus:border-outline-gray-4 focus:outline-none";
</script>
