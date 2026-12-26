<template>
	<section class="mx-auto max-w-md pt-6 text-center">
		<div class="mx-auto mb-4 size-14 grid place-items-center rounded-full bg-surface-green-2">
			<span class="lucide-check size-7 text-ink-green-7" />
		</div>
		<h2 class="text-lg font-semibold text-ink-gray-9">{{ res.docstatus === 1 ? "Received" : "Saved as draft" }}</h2>
		<p class="mt-1 text-sm text-ink-gray-6">
			{{ res.name }} · {{ res.lines }} {{ res.lines === 1 ? "line" : "lines" }} · {{ money(res.grand_total, res.currency) }}
		</p>
		<p v-if="res.docstatus !== 1" class="mt-1 text-xs text-ink-gray-5">It isn't in stock until it's submitted.</p>
		<div class="mt-6 flex flex-col gap-2">
			<RouterLink v-if="r.s.draft?.invoice_import" :to="`/invoice-imports/${encodeURIComponent(r.s.draft.invoice_import)}`">
				<Button variant="subtle" size="md" icon-left="lucide-file-input" class="w-full">Back to the supplier's invoice</Button>
			</RouterLink>
			<Button variant="solid" size="md" icon-left="lucide-plus" @click="r.again()">Receive another purchase</Button>
			<a :href="res.desk_url" class="inline-flex items-center justify-center gap-1.5 py-2 text-sm text-ink-gray-6 hover:text-ink-gray-9"><span class="lucide-external-link size-4" />Open {{ res.name }} in the desk</a>
		</div>
	</section>
</template>

<script setup>
import { computed } from "vue";
import { Button } from "frappe-ui";
import { money } from "@/format";

const props = defineProps({ r: Object });
const res = computed(() => props.r.s.result);
</script>
