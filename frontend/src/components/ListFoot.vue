<!-- Under a list that comes a page at a time: how many are shown, and Show more while there are
     more; once the list is complete, "All N shown" (from a dozen rows: shorter lists need no
     word). note: a word before the count (e.g. where the prices come from). -->
<template>
	<div v-if="more || shown >= 12 || note" class="mt-3 flex flex-wrap items-center justify-between gap-2">
		<span class="text-xs text-ink-gray-5">
			<template v-if="more">{{ shown }} shown<template v-if="total"> of {{ total }}</template></template>
			<template v-else-if="shown >= 12">All {{ total || shown }} shown</template>
			<template v-if="note">{{ more || shown >= 12 ? " · " : "" }}{{ note }}</template>
		</span>
		<Button v-if="more" variant="subtle" size="sm" icon-left="lucide-chevrons-down" :loading="loading" @click="emit('more')">Show more</Button>
	</div>
</template>

<script setup>
import { Button } from "frappe-ui";

defineProps({ shown: { type: Number, default: 0 }, more: Boolean, loading: Boolean, total: { type: Number, default: 0 }, note: { type: String, default: "" } });
const emit = defineEmits(["more"]);
</script>
