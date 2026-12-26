<!-- The delivery's summary and its buttons: in the page header on desktop (compact),
     in the bottom bar on phones. -->
<template>
	<div class="flex items-center gap-3" :class="compact ? '' : 'w-full'">
		<div class="min-w-0 text-sm" :class="compact ? 'text-right' : 'flex-1'">
			<div class="font-semibold tabular-nums text-ink-gray-9">
				{{ r.receiving.value.length }} {{ r.receiving.value.length === 1 ? "line" : "lines" }} · {{ money(r.total.value, currency) }}
			</div>
			<div class="truncate text-xs text-ink-gray-5">before tax</div>
		</div>
		<FixBadge :count="r.problems.value.length" :title="r.problems.value[0]" />
		<!-- a button that can't be pressed says why (a disabled button shows no title itself) -->
		<span :title="why" class="inline-flex"><Button variant="subtle" :size="compact ? 'sm' : 'md'" icon-left="lucide-save" :loading="r.s.saving === 'draft'" :disabled="!r.ready.value || !!r.s.saving" @click="r.save(false)">Save draft</Button></span>
		<span v-if="r.s.ctx.can_submit" :title="why" class="inline-flex"><Button
			variant="solid"
			:size="compact ? 'sm' : 'md'"
			icon-left="lucide-package-check"
			:loading="r.s.saving === 'submit'"
			:disabled="!r.ready.value || r.s.saving === 'draft'"
			@click="r.save(true)"
		>Receive</Button></span>
	</div>
</template>

<script setup>
import { computed } from "vue";
import { Button } from "frappe-ui";
import FixBadge from "@/components/FixBadge.vue";
import { bootNow } from "@/boot";
import { money } from "@/format";

const props = defineProps({ r: Object, compact: Boolean });
const currency = computed(() => props.r.s.order?.currency || bootNow()?.currency);
// why the buttons wait, in a line (their tooltip)
const why = computed(() => {
	const r = props.r;
	if (r.ready.value) return undefined;
	const n = r.problems.value.length;
	if (n) return `Fix ${n === 1 ? "1 line" : `${n} lines`} first: ${r.problems.value[0]}`;
	if (!r.receiving.value.length) return "Enter a quantity on at least one line";
	return "Choose where the goods go";
});
</script>
