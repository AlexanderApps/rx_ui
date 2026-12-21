<!-- The delivery's summary and its buttons: in the page header on desktop (compact),
     in the bottom bar on phones. -->
<template>
	<div class="flex items-center gap-3" :class="compact ? '' : 'w-full'">
		<div class="min-w-0 text-sm" :class="compact ? 'text-right' : 'flex-1'">
			<div class="font-medium tabular-nums text-ink-gray-9">
				{{ r.receiving.value.length }} {{ r.receiving.value.length === 1 ? "line" : "lines" }} · {{ money(r.total.value, currency) }}
			</div>
			<div class="truncate text-xs" :class="r.problems.value.length ? 'text-ink-red-7' : 'text-ink-gray-5'">
				{{ r.problems.value.length ? `${r.problems.value.length} to fix` : "before tax" }}
			</div>
		</div>
		<Button variant="subtle" :size="compact ? 'sm' : 'md'" icon-left="lucide-save" :loading="r.s.saving === 'draft'" :disabled="!r.ready.value || !!r.s.saving" @click="r.save(false)">Save draft</Button>
		<Button
			v-if="r.s.ctx.can_submit"
			variant="solid"
			:size="compact ? 'sm' : 'md'"
			icon-left="lucide-package-check"
			:loading="r.s.saving === 'submit'"
			:disabled="!r.ready.value || r.s.saving === 'draft'"
			@click="r.save(true)"
		>Receive</Button>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { Button } from "frappe-ui";
import { bootNow } from "@/boot";
import { money } from "@/format";

const props = defineProps({ r: Object, compact: Boolean });
const currency = computed(() => props.r.s.order?.currency || bootNow()?.currency);
</script>
