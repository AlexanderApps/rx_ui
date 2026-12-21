<!-- A document's actions: Open in desk (what's typed is saved as a draft first), then,
     while it can be edited here, Save draft and Submit. -->
<template>
	<Button
		variant="ghost"
		size="sm"
		icon-left="lucide-external-link"
		title="More options in the desk: taxes, discounts, attachments… (what's typed is saved as a draft first)"
		@click="f.toDesk()"
	>Open in desk</Button>
	<template v-if="f.s.def && f.editable.value">
		<!-- only the button pressed spins; the other waits -->
		<Button variant="subtle" size="sm" icon-left="lucide-save" :loading="f.s.saving === 'draft'" :disabled="!!f.missing.value.length || !!f.s.saving" @click="$emit('save', false)">Save draft</Button>
		<Button v-if="canSubmit" variant="solid" size="sm" icon-left="lucide-check" :loading="f.s.saving === 'submit'" :disabled="!!f.missing.value.length || f.s.saving === 'draft'" @click="$emit('save', true)">{{ f.s.def.submit_label }}</Button>
	</template>
</template>

<script setup>
import { Button } from "frappe-ui";

defineProps({ f: Object, canSubmit: Boolean, busy: Boolean });
defineEmits(["save"]);
</script>
