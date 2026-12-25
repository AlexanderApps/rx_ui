<template>
	<div class="flex items-center gap-3" :class="wide ? 'w-full' : ''">
		<div class="min-w-0 text-sm" :class="wide ? 'flex-1' : 'text-right'">
			<div class="font-medium text-ink-gray-9">{{ count }} {{ count === 1 ? "line" : "lines" }}</div>
			<div class="text-xs" :class="issues ? 'text-ink-red-7' : 'text-ink-gray-5'">{{ issues ? `${issues} to fix` : "leaves your stock now" }}</div>
		</div>
		<Button v-if="draftable" variant="subtle" :size="wide ? 'md' : 'sm'" icon-left="lucide-save" :loading="saving" :disabled="!canDraft || busy" @click="$emit('draft')">Save draft</Button>
		<Button variant="solid" :size="wide ? 'md' : 'sm'" icon-left="lucide-send" :loading="busy" :disabled="!ok" @click="$emit('go')">{{ label }}</Button>
	</div>
</template>

<script setup>
import { Button } from "frappe-ui";

// draftable: a Save draft button too (Send stock); canDraft: there's something to save
defineProps({ ok: Boolean, busy: Boolean, count: Number, issues: Number, label: String, wide: Boolean, draftable: Boolean, canDraft: Boolean, saving: Boolean });
defineEmits(["go", "draft"]);
</script>
