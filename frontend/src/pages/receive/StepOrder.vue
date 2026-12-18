<template>
	<section class="space-y-3">
		<h2 class="text-sm font-medium text-ink-gray-6">Which order?</h2>
		<div v-if="!r.s.orders.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3 text-sm text-ink-gray-6">
			No open orders from {{ r.s.supplier?.supplier_name }}.
		</div>
		<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
			<li v-for="o in r.s.orders" :key="o.name">
				<button class="flex w-full items-center gap-3 px-4 py-3 text-left hover:bg-surface-gray-1" :disabled="r.s.loading" @click="r.pickOrder(o)">
					<div class="min-w-0 flex-1">
						<div class="font-medium text-ink-gray-9">{{ o.name }}</div>
						<div class="text-xs text-ink-gray-5">
							{{ o.lines }} {{ o.lines === 1 ? "line" : "lines" }} · due {{ date(o.schedule_date) }}
							<span v-if="o.per_received > 0"> · {{ Math.round(o.per_received) }}% received</span>
						</div>
					</div>
					<div class="text-sm tabular-nums text-ink-gray-7">{{ money(o.grand_total, o.currency) }}</div>
					<span class="lucide-chevron-right size-4 text-ink-gray-4" />
				</button>
			</li>
		</ul>
		<div v-if="r.s.ctx.orders_required" class="text-xs text-ink-gray-5">Deliveries are received against an order here.</div>
		<Button v-else variant="outline" size="md" class="w-full" icon-left="lucide-package-open" @click="r.withoutOrder()">Receive without an order</Button>
	</section>
</template>

<script setup>
import { Button } from "frappe-ui";
import { date, money } from "@/format";

defineProps({ r: Object });
</script>
