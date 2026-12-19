<!-- One Rx Setup option, drawn by its type: a switch-like checkbox, a choice, a number, text,
     a link (search) or several links (chips). Its label and help are Rx Setup's; a search
     match is highlighted. -->
<template>
	<div :class="field.type === 'check' ? 'flex items-start gap-3' : ''">
		<template v-if="field.type === 'check'">
			<Checkbox :model-value="!!modelValue" size="md" :disabled="disabled" class="mt-0.5" :aria-label="field.label" @update:model-value="(v) => emit('update:modelValue', v ? 1 : 0)" />
			<div class="min-w-0 flex-1">
				<div class="text-sm text-ink-gray-9" v-html="mark(field.label)" />
				<div v-if="field.description" class="text-xs text-ink-gray-5" v-html="mark(field.description)" />
			</div>
		</template>
		<template v-else>
			<label class="mb-1 block text-xs font-medium text-ink-gray-7" v-html="mark(field.label)" />
			<Choice v-if="field.type === 'select'" :model-value="modelValue ?? ''" :options="field.options.map((o) => ({ value: o, label: o || '—' }))" :label="field.label" :disabled="disabled" @update:model-value="(v) => emit('update:modelValue', v)" />
			<LinkInput v-else-if="field.type === 'link'" class="w-full" :model-value="modelValue" :display="modelValue" :search="find" :label="field.label" @update:model-value="(v) => emit('update:modelValue', v)" />
			<div v-else-if="field.type === 'multi'" class="space-y-1.5">
				<div v-if="(modelValue || []).length" class="flex flex-wrap gap-1.5">
					<span v-for="x in modelValue" :key="x" class="inline-flex items-center gap-1 rounded-full bg-surface-gray-2 py-0.5 pe-1 ps-2.5 text-sm text-ink-gray-8">
						{{ x }}
						<button v-if="!disabled" type="button" class="size-5 grid place-items-center rounded-full hover:bg-surface-gray-4" :aria-label="`Remove ${x}`" @click="emit('update:modelValue', modelValue.filter((y) => y !== x))"><span class="lucide-x size-3" /></button>
					</span>
				</div>
				<LinkInput v-if="!disabled" class="w-full" :model-value="null" :search="find" :label="`Add to ${field.label}`" placeholder="Add…" @update:model-value="(v) => v && !(modelValue || []).includes(v) && emit('update:modelValue', [...(modelValue || []), v])" />
			</div>
			<textarea v-else-if="field.type === 'text'" :value="modelValue || ''" rows="3" :disabled="disabled" class="w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 py-2 text-sm disabled:opacity-60" @input="emit('update:modelValue', $event.target.value)" />
			<input
				v-else
				:value="modelValue ?? ''"
				:type="['int', 'float', 'currency', 'percent'].includes(field.type) ? 'number' : 'text'"
				:inputmode="['int'].includes(field.type) ? 'numeric' : ['float', 'currency', 'percent'].includes(field.type) ? 'decimal' : undefined"
				:step="field.type === 'int' ? 1 : 'any'"
				:disabled="disabled"
				class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm disabled:opacity-60"
				:class="['int', 'float', 'currency', 'percent'].includes(field.type) ? 'max-w-[12rem] tabular-nums' : ''"
				@input="emit('update:modelValue', $event.target.value)"
			/>
			<div v-if="field.description" class="mt-1 text-xs text-ink-gray-5" v-html="mark(field.description)" />
		</template>
	</div>
</template>

<script setup>
import { Checkbox } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import LinkInput from "@/components/form/LinkInput.vue";
import { api } from "@/api";

const props = defineProps({ field: Object, modelValue: [String, Number, Array, null], section: String, disabled: Boolean, query: String });
const emit = defineEmits(["update:modelValue"]);

const find = (txt) => api("rx_ui.api.settings.search_link", { key: props.section, fieldname: props.field.fieldname, txt });

function mark(text) {
	const t = (text || "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
	const q = (props.query || "").trim().toLowerCase();
	if (!q) return t;
	const i = t.toLowerCase().indexOf(q);
	return i < 0 ? t : `${t.slice(0, i)}<mark class="rounded-sm bg-surface-amber-2 text-ink-gray-9">${t.slice(i, i + q.length)}</mark>${t.slice(i + q.length)}`;
}
</script>
