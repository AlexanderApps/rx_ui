<template>
	<section class="mx-auto max-w-md pt-6 text-center">
		<div class="mx-auto mb-4 size-14 grid place-items-center rounded-full bg-surface-green-2">
			<span class="lucide-send size-6 text-ink-green-7" />
		</div>
		<h2 class="text-lg font-semibold text-ink-gray-9">Sent</h2>
		<p class="mt-1 text-sm text-ink-gray-6">
			{{ done.name }}{{ to ? ` to ${to}` : "" }}.
			{{ done.through_transit ? "It's on its way until they receive it." : within ? "It's there now." : "It's in their stock now." }}
		</p>
		<p v-if="done.delivery" class="mt-1 text-sm text-ink-gray-6">Delivery {{ done.delivery }} made for a rider.</p>
		<div class="mt-6 flex flex-col gap-2">
			<RouterLink to="/transfers?tab=sent"><Button variant="solid" size="md" class="w-full" icon-left="lucide-arrow-left">Back to transfers</Button></RouterLink>
			<RouterLink :to="`/transfers/arrive/${encodeURIComponent(done.name)}?from=sent`" class="inline-flex items-center justify-center gap-1.5 py-2 text-sm text-ink-gray-6 hover:text-ink-gray-9"><span class="lucide-route size-4" />See where {{ done.name }} is</RouterLink>
			<a :href="transferNote(done.name)" target="_blank" class="inline-flex items-center justify-center gap-1.5 py-1 text-sm text-ink-gray-6 hover:text-ink-gray-9"><span class="lucide-printer size-4" />Print the transfer note</a>
		</div>
	</section>
</template>

<script setup>
import { Button } from "frappe-ui";
import { transferNote } from "./prints.js";

defineProps({ done: Object, to: String, within: Boolean });
</script>
