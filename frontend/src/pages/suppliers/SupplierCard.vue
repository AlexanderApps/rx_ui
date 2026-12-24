<!-- A supplier's card (rx_ui.api.suppliers): contact and terms, what we owe them (overdue),
     bought in 12 months; their prices for what we buy most (last, change, a small trend),
     open orders and recent deliveries at the person's branches, unpaid invoices.
     New order, Receive, Return goods and Pay start from here. -->
<template>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" />
		<DetailSkeleton v-else-if="!c" :fields="0" :figures="3" :lines="3" />
		<template v-else>
			<section class="flex flex-wrap items-start gap-x-3 gap-y-2">
				<div class="min-w-[min(100%,15rem)] flex-1">
					<h2 v-if="!isMobile" class="text-lg font-semibold text-ink-gray-9">{{ c.supplier_name }}</h2>
					<div class="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-ink-gray-6">
						<a v-if="c.mobile_no" :href="`tel:${c.mobile_no}`" class="inline-flex items-center gap-1 hover:text-ink-gray-9"><span class="lucide-phone size-3.5" />{{ c.mobile_no }}</a>
						<a v-if="c.email_id" :href="`mailto:${c.email_id}`" class="inline-flex items-center gap-1 hover:text-ink-gray-9"><span class="lucide-mail size-3.5" />{{ c.email_id }}</a>
						<span>{{ c.group }}</span>
						<span v-if="c.terms" class="text-ink-gray-5">{{ c.terms }}</span>
					</div>
					<div v-if="c.on_hold" class="mt-2"><Badge theme="red" :label="`On hold${c.hold_type ? `: ${c.hold_type}` : ''}`" /></div>
				</div>
				<div class="ms-auto flex shrink-0 flex-wrap justify-end gap-1">
					<RouterLink v-if="c.can_order && !c.on_hold" :to="{ path: '/f/purchase_order/new', query: { supplier: c.name, label: c.supplier_name } }">
						<Button variant="solid" size="sm" icon-left="lucide-file-plus">New order</Button>
					</RouterLink>
					<RouterLink v-if="c.can_receive" :to="{ path: '/receive', query: { supplier: c.name, supplier_name: c.supplier_name } }">
						<Button variant="subtle" size="sm" icon-left="lucide-package-open">Receive</Button>
					</RouterLink>
					<RouterLink v-if="c.can_return" :to="{ path: '/supplier-return', query: { supplier: c.name } }">
						<Button variant="subtle" size="sm" icon-left="lucide-package-minus">Return goods</Button>
					</RouterLink>
					<RouterLink v-if="c.can_pay && c.owed > 0" :to="`/pay-out/${encodeURIComponent(c.name)}`">
						<Button variant="subtle" size="sm" icon-left="lucide-banknote">Pay</Button>
					</RouterLink>
					<a :href="`/app/supplier/${encodeURIComponent(c.name)}`" title="Open in the desk"><Button variant="ghost" size="sm" icon="lucide-external-link" label="Open in the desk" /></a>
				</div>
			</section>

			<section class="mt-4 grid grid-cols-3 gap-2">
				<div class="rounded-6 border border-outline-gray-1 bg-surface-base px-3 py-2.5">
					<div class="text-xs text-ink-gray-5">We owe</div>
					<div class="mt-0.5 text-sm font-semibold tabular-nums text-ink-gray-9 sm:text-base">{{ money(c.owed) }}</div>
				</div>
				<div class="rounded-6 border border-outline-gray-1 bg-surface-base px-3 py-2.5">
					<div class="text-xs text-ink-gray-5">Overdue</div>
					<div class="mt-0.5 text-sm font-semibold tabular-nums sm:text-base" :class="c.overdue > 0 ? 'text-ink-red-7' : 'text-ink-gray-9'">{{ money(c.overdue) }}</div>
				</div>
				<div class="rounded-6 border border-outline-gray-1 bg-surface-base px-3 py-2.5">
					<div class="text-xs text-ink-gray-5">Bought, 12 months</div>
					<div class="mt-0.5 text-sm font-semibold tabular-nums text-ink-gray-9 sm:text-base">{{ money(c.bought) }}</div>
				</div>
			</section>

			<div class="mt-5 grid items-start gap-5 @3xl:grid-cols-2">
				<!-- prices -->
				<section class="min-w-0 @3xl:col-span-2">
					<h3 class="mb-1.5 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Their prices for what we buy most</h3>
					<div v-if="!c.prices.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-6 text-center text-sm text-ink-gray-5">No orders in the last 12 months.</div>
					<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
						<li v-for="p in c.prices" :key="p.item_code" class="flex items-center gap-3 px-4 py-2">
							<RouterLink :to="{ path: '/lookup', query: { item: p.item_code } }" class="min-w-0 flex-1">
								<span class="block truncate text-sm text-ink-gray-9 hover:underline">{{ p.item_name }}</span>
								<span class="block truncate text-xs text-ink-gray-5">{{ qty(p.qty) }} {{ p.uom }} · {{ money(p.amount) }} in 12 months{{ p.last_date ? ` · last ${date(p.last_date)}` : "" }}</span>
							</RouterLink>
							<svg v-if="p.history.length > 1" class="hidden h-6 w-20 shrink-0 sm:block" viewBox="0 0 80 24" role="img" :aria-label="`Price trend for ${p.item_name}`">
								<polyline :points="spark(p.history)" fill="none" stroke="currentColor" stroke-width="1.5" class="text-ink-gray-5" stroke-linejoin="round" stroke-linecap="round" />
							</svg>
							<div class="shrink-0 text-right">
								<div class="text-sm tabular-nums text-ink-gray-9">{{ money(p.last) }}<span class="text-xs text-ink-gray-5"> /{{ p.uom }}</span></div>
								<div v-if="p.change != null" class="text-xs tabular-nums" :class="p.change > 0 ? 'text-ink-red-7' : 'text-ink-green-7'">{{ p.change > 0 ? "▲" : "▼" }} {{ Math.abs(p.change) }}% from {{ money(p.before) }}</div>
								<div v-else class="text-xs text-ink-gray-5">unchanged</div>
							</div>
						</li>
					</ul>
				</section>

				<!-- unpaid invoices -->
				<section class="min-w-0">
					<h3 class="mb-1.5 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Unpaid invoices</h3>
					<div v-if="!c.invoices.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-6 text-center text-sm text-ink-gray-5">Nothing owed.</div>
					<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
						<li v-for="i in more.inv ? c.invoices : c.invoices.slice(0, CAP)" :key="i.name">
							<RouterLink :to="`/doc/purchase-invoice/${encodeURIComponent(i.name)}`" class="flex items-center gap-3 px-4 py-2 hover:bg-surface-gray-1">
								<span class="min-w-0 flex-1">
									<span class="block truncate text-sm text-ink-gray-9">{{ i.bill_no || i.name }}</span>
									<span class="block truncate text-xs" :class="i.overdue ? 'text-ink-red-7' : 'text-ink-gray-5'">{{ i.due ? (i.overdue ? `${i.overdue} ${i.overdue === 1 ? 'day' : 'days'} overdue` : `due ${date(i.due)}`) : date(i.date) }}</span>
								</span>
								<span class="text-sm tabular-nums text-ink-gray-9">{{ money(i.left) }}</span>
							</RouterLink>
						</li>
						<li v-if="c.invoices.length > CAP && !more.inv"><button class="w-full px-4 py-2 text-left text-sm text-ink-gray-6 hover:text-ink-gray-9" @click="more.inv = true">{{ c.invoices.length - CAP }} more</button></li>
					</ul>
				</section>

				<!-- open orders -->
				<section class="min-w-0">
					<h3 class="mb-1.5 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Open orders</h3>
					<div v-if="!c.orders.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-6 text-center text-sm text-ink-gray-5">No open orders at your branches.</div>
					<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
						<li v-for="o in more.ord ? c.orders : c.orders.slice(0, CAP)" :key="o.name">
							<RouterLink :to="`/f/purchase_order/${encodeURIComponent(o.name)}`" class="flex items-center gap-3 px-4 py-2 hover:bg-surface-gray-1">
								<span class="min-w-0 flex-1">
									<span class="block truncate text-sm text-ink-gray-9">{{ o.name }}</span>
									<span class="block truncate text-xs" :class="o.late ? 'text-ink-red-7' : 'text-ink-gray-5'">{{ stage(o) }}</span>
								</span>
								<span class="text-sm tabular-nums text-ink-gray-9">{{ money(o.total) }}</span>
							</RouterLink>
						</li>
						<li v-if="c.orders.length > CAP && !more.ord"><button class="w-full px-4 py-2 text-left text-sm text-ink-gray-6 hover:text-ink-gray-9" @click="more.ord = true">{{ c.orders.length - CAP }} more</button></li>
					</ul>
				</section>

				<!-- deliveries -->
				<section class="min-w-0">
					<h3 class="mb-1.5 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Recent deliveries</h3>
					<div v-if="!c.deliveries.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-6 text-center text-sm text-ink-gray-5">No deliveries at your branches yet.</div>
					<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
						<li v-for="d in c.deliveries" :key="d.name">
							<RouterLink :to="`/doc/purchase-receipt/${encodeURIComponent(d.name)}`" class="flex items-center gap-3 px-4 py-2 hover:bg-surface-gray-1">
								<span class="min-w-0 flex-1">
									<span class="block truncate text-sm text-ink-gray-9">{{ date(d.date) }}{{ d.note ? ` · ${d.note}` : "" }}</span>
									<span class="block truncate text-xs text-ink-gray-5">{{ [d.name, d.return ? "return" : null, d.billed >= 100 ? "billed" : "not billed yet"].filter(Boolean).join(" · ") }}</span>
								</span>
								<span class="text-sm tabular-nums" :class="d.return ? 'text-ink-red-7' : 'text-ink-gray-9'">{{ money(d.total) }}</span>
							</RouterLink>
						</li>
					</ul>
				</section>
			</div>
		</template>
	</div>
</template>

<script setup>
import { onMounted, reactive, ref } from "vue";
import { Badge, Button } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import DetailSkeleton from "@/components/skeletons/DetailSkeleton.vue";
import { api, errorText } from "@/api";
import { date, money, qty } from "@/format";
import { isMobile } from "@/screen";

const props = defineProps({ name: String });
const emit = defineEmits(["loaded"]);
const c = ref(null);
const error = ref("");
const CAP = 6;
const more = reactive({ inv: false, ord: false });

function spark(vals) {
	const lo = Math.min(...vals);
	const hi = Math.max(...vals);
	const span = hi - lo || 1;
	return vals.map((v, i) => `${((i / (vals.length - 1)) * 78 + 1).toFixed(1)},${(22 - ((v - lo) / span) * 20).toFixed(1)}`).join(" ");
}
function stage(o) {
	if (o.stage === "rejected") return "rejected";
	if (o.stage === "draft") return "draft";
	if (o.stage === "approval") return "waiting for approval";
	const bits = [o.late ? `late: needed by ${date(o.needed_by)}` : o.needed_by ? `needed by ${date(o.needed_by)}` : null, o.received ? `${Math.round(o.received)}% in` : null];
	return bits.filter(Boolean).join(" · ") || "on its way";
}

onMounted(async () => {
	try {
		c.value = await api("rx_ui.api.suppliers.card", { name: props.name });
		emit("loaded", c.value);
	} catch (e) {
		error.value = errorText(e);
	}
});
</script>
