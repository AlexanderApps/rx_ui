<!-- Where a transfer stands (rx_setup.transfer_status): its state, and its steps in a row.
     Through transit: Sent → (Out for delivery → Delivered, with a rider) → Received; a straight
     move: Moved. Each step done says when and who; one that went wrong (recalled, refused, not
     delivered) is red; the one under way amber. The slot: the Next step's note and actions. -->
<template>
	<section class="mb-3 rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3" data-testid="transfer-steps">
		<div class="flex items-center justify-between gap-2">
			<div class="text-sm font-semibold text-ink-gray-9">{{ title }}</div>
			<Badge :theme="status.theme" :label="status.state" />
		</div>
		<ol class="mt-3 flex items-center gap-1 text-xs">
			<template v-for="(p, i) in status.steps" :key="p.label">
				<li class="flex min-w-0 items-center gap-1.5" :class="p.done || p.on || p.current ? 'text-ink-gray-8' : 'text-ink-gray-5'">
					<span class="flex size-5 shrink-0 items-center justify-center rounded-full" :class="dot(p)">
						<span v-if="p.bad" class="lucide-x size-3" />
						<span v-else-if="p.done" class="lucide-check size-3" />
						<span v-else class="text-[10px] font-medium">{{ i + 1 }}</span>
					</span>
					<span class="truncate">{{ p.label }}</span>
				</li>
				<li v-if="i < status.steps.length - 1" class="h-px min-w-3 flex-1" :class="p.done ? 'bg-outline-gray-4' : 'bg-outline-gray-2'" aria-hidden="true" />
			</template>
		</ol>
		<ul v-if="happened.length" class="mt-3 space-y-1 border-t border-outline-gray-1 pt-2 text-xs text-ink-gray-6">
			<li v-for="p in happened" :key="p.label">
				<span class="font-medium" :class="p.bad ? 'text-ink-red-7' : 'text-ink-gray-8'">{{ p.label }}</span>
				<span v-if="p.on"> · {{ when(p.on) }}</span><span v-if="p.by"> · {{ p.by }}</span>
				<div v-if="p.note" class="whitespace-pre-line text-ink-gray-5">{{ p.note }}</div>
			</li>
		</ul>
		<slot />
	</section>
</template>

<script setup>
import { computed } from "vue";
import { Badge } from "frappe-ui";
import { date } from "@/format";

const props = defineProps({ status: { type: Object, required: true }, title: { type: String, default: "Where it is" } });

const dot = (p) =>
	p.bad
		? "bg-surface-red-2 text-ink-red-7"
		: p.done
			? "bg-surface-green-2 text-ink-green-7"
			: p.on || p.current
				? "bg-surface-amber-2 text-ink-amber-7"
				: "bg-surface-gray-2 text-ink-gray-5";
// the steps that have happened (or begun), with when and who
const happened = computed(() => props.status.steps.filter((p) => p.on || p.by));
const when = (v) => date(String(v).slice(0, 10));
</script>
