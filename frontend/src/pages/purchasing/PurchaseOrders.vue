<!-- /purchase-orders (rx_ui.api.purchasing): To order (rx_stock's purchase suggestions for
     the person's branches, by supplier: tick, change the quantity, Order → a draft order
     in the simple form to check and place) and Orders (drafts, waiting for approval,
     rejected, on their way: Receive). New order: the simple form. All orders: the simple
     form's list (every order, completed too). -->
<template>
	<PageTop title="Purchase orders" :subtitle="subtitle" back="/">
		<template #actions>
			<RouterLink to="/f/purchase_order" title="Every order: drafts, open and completed"><Button variant="ghost" size="sm" icon-left="lucide-list">All orders</Button></RouterLink>
			<a href="/app/purchase-order" title="In the desk"><Button variant="ghost" size="sm" icon-left="lucide-external-link">In the desk</Button></a>
			<RouterLink to="/f/purchase_order/new"><Button variant="solid" size="sm" icon-left="lucide-plus">New order</Button></RouterLink>
		</template>
		<template #mobile>
			<RouterLink to="/f/purchase_order"><Button variant="ghost" size="md" icon="lucide-list" label="All orders" /></RouterLink>
			<a href="/app/purchase-order"><Button variant="ghost" size="md" icon="lucide-external-link" label="In the desk" /></a>
			<RouterLink to="/f/purchase_order/new"><Button variant="ghost" size="md" icon="lucide-plus" label="New order" /></RouterLink>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<PageTabs v-model="tab" :tabs="tabs" label="Purchase orders" />

		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<ListSkeleton v-if="!b && !error" :rows="6" end="amount" />
		<div v-else-if="b" class="relative">
			<RxLoader cover :show="loading" compact />

			<!-- TO ORDER -->
			<template v-if="tab === 'order'">
				<div v-if="!b.suggestions.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-10 text-center">
					<div class="mx-auto mb-3 size-12 grid place-items-center rounded-full bg-surface-green-2"><span class="lucide-check size-6 text-ink-green-7" /></div>
					<div class="text-base font-medium text-ink-gray-9">Nothing suggested to order</div>
					<p class="mt-1 text-sm text-ink-gray-5">Suggestions come from stock advice, worked out each night from what sells.</p>
				</div>
				<section v-for="g in b.suggestions" :key="g.supplier || '-'" class="mb-4 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
					<header class="flex flex-wrap items-center gap-2 border-b border-outline-gray-1 px-4 py-2.5">
						<Checkbox v-if="b.can_decide" :model-value="g.rows.every((r) => picked.has(r.name))" size="sm" :aria-label="`All from ${g.supplier_name || 'no supplier'}`" @update:model-value="(v) => g.rows.forEach((r) => pick(r, v))" />
						<span class="min-w-0 flex-1 text-sm font-medium text-ink-gray-9">{{ g.supplier_name || "No supplier set" }}<span class="font-normal text-ink-gray-5"> · {{ g.rows.length }} {{ g.rows.length === 1 ? "item" : "items" }}{{ g.value ? ` · about ${m(g.value)}` : "" }}</span></span>
						<template v-if="b.can_decide && chosen(g).length">
							<div v-if="!g.supplier" class="w-48"><LinkInput v-model="otherSupplier" :search="suppliers" label="Supplier" placeholder="Supplier…" /></div>
							<Button variant="ghost" size="sm" icon-left="lucide-bell-off" @click="dismissing = chosen(g).map((r) => r.name)">Dismiss</Button>
							<Button variant="solid" size="sm" icon-left="lucide-file-plus" :disabled="!g.supplier && !otherSupplier" :loading="busy === (g.supplier || '-')" @click="orderFrom(g)">Order {{ chosen(g).length }}</Button>
						</template>
					</header>
					<ul class="divide-y divide-outline-gray-1">
						<li v-for="r in g.rows" :key="r.name" class="flex items-center gap-3 px-4 py-2.5">
							<Checkbox v-if="b.can_decide" :model-value="picked.has(r.name)" size="sm" :aria-label="`Order ${r.item_name}`" @update:model-value="(v) => pick(r, v)" />
							<div class="min-w-0 flex-1">
								<div class="flex items-center gap-2">
									<RouterLink :to="{ path: '/lookup', query: { item: r.item } }" class="truncate text-sm text-ink-gray-9 hover:underline">{{ r.item_name || r.item }}</RouterLink>
									<Badge v-if="r.priority === 'Urgent'" theme="red" label="Urgent" />
									<Badge v-else-if="r.priority === 'High'" theme="amber" label="Soon" />
								</div>
								<div class="truncate text-xs text-ink-gray-5" :title="r.reason">{{ [`${qty(r.position)} in stock`, `${Math.round(r.days_cover)} days left`, multiWh ? wh(r.warehouse) : null].filter(Boolean).join(" · ") }}</div>
							</div>
							<div class="flex shrink-0 items-center gap-1.5">
								<input v-if="b.can_decide" :value="qtys[r.name] ?? r.order_qty" type="number" inputmode="decimal" min="0" step="any" class="h-8 w-20 rounded-4 border border-outline-gray-2 bg-surface-base px-2 text-right text-sm tabular-nums" :aria-label="`Quantity of ${r.item_name}`" @input="qtys[r.name] = Number($event.target.value)" />
								<span v-else class="text-sm tabular-nums text-ink-gray-9">{{ qty(r.order_qty) }}</span>
								<span class="w-10 truncate text-xs text-ink-gray-5">{{ r.order_uom }}</span>
							</div>
						</li>
					</ul>
				</section>
				<RouterLink v-if="b.advice_page" to="/advice" class="inline-flex items-center gap-1.5 text-sm text-ink-gray-6 hover:text-ink-gray-9"><span class="lucide-lightbulb size-4" />Transfers and batches at risk of expiry: Stock advice</RouterLink>
			</template>

			<!-- ORDERS -->
			<template v-else>
				<div v-if="!b.orders.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-10 text-center text-sm text-ink-gray-5">No orders on their way.</div>
				<section v-for="grp in orderGroups" :key="grp.k" class="mb-4">
					<h3 class="mb-1.5 text-xs font-medium uppercase tracking-wide text-ink-gray-5">{{ grp.l }} · {{ grp.rows.length }}</h3>
					<ul class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
						<li v-for="o in grp.rows" :key="o.name" class="flex items-center gap-3 px-4 py-2.5">
							<RouterLink :to="`/f/purchase_order/${encodeURIComponent(o.name)}`" class="min-w-0 flex-1">
								<span class="flex items-center gap-2">
									<span class="truncate text-sm text-ink-gray-9">{{ o.supplier_name }}</span>
									<Badge v-if="o.late" theme="red" label="Late" />
								</span>
								<span class="block truncate text-xs text-ink-gray-5">
									{{ [o.name, `${o.lines} ${o.lines === 1 ? "line" : "lines"}`, o.needed_by ? `needed by ${date(o.needed_by)}` : null, o.received ? `${Math.round(o.received)}% in` : null, multiWh ? o.warehouse : null].filter(Boolean).join(" · ") }}
								</span>
							</RouterLink>
							<span class="shrink-0 text-sm tabular-nums text-ink-gray-9">{{ money(o.total, o.currency) }}</span>
							<RouterLink v-if="o.stage === 'coming' && b.can_receive" :to="{ path: '/receive', query: { supplier: o.supplier, supplier_name: o.supplier_name, order: o.name } }" class="shrink-0">
								<Button variant="subtle" size="sm" icon-left="lucide-package-open">Receive</Button>
							</RouterLink>
						</li>
					</ul>
				</section>
			</template>
		</div>
		<DismissAdviceDialog v-if="b?.can_decide" :open="!!dismissing" :names="dismissing || []" :reasons="b.reasons" :snooze-days="b.snooze_days" @update:open="(v) => !v && (dismissing = null)" @done="dismissed" />
	</div>
</template>

<script setup>
import PageTabs from "@/components/PageTabs.vue";
import { computed, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Badge, Button, Checkbox, toast } from "frappe-ui";
import DismissAdviceDialog from "@/components/DismissAdviceDialog.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import RxLoader from "@/components/RxLoader.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import LinkInput from "@/components/form/LinkInput.vue";
import { api, errorText } from "@/api";
import { bootNow } from "@/boot";
import { date, money, qty } from "@/format";

const route = useRoute();
const router = useRouter();
const b = ref(null);
const loading = ref(false);
const error = ref("");
const busy = ref("");
const picked = ref(new Set());
const qtys = reactive({});
const otherSupplier = ref(null);
const dismissing = ref(null);

function dismissed() {
	dismissing.value = null;
	picked.value = new Set();
	load();
}
const tab = ref(route.query.tab === "orders" ? "orders" : "order");
watch(tab, (t) => router.replace({ query: { tab: t } }));

const m = (v) => money(v, bootNow()?.currency);
const multiWh = computed(() => (b.value?.warehouses || []).length > 1);
const wh = (w) => b.value?.warehouses.find((x) => x.value === w)?.label || w;
const nSugg = computed(() => (b.value?.suggestions || []).reduce((s, g) => s + g.rows.length, 0));
const tabs = computed(() => [
	{ k: "order", l: "To order", n: nSugg.value, tone: "bg-surface-amber-2 text-ink-amber-7" },
	{ k: "orders", l: "Orders", n: b.value?.orders.length, tone: (b.value?.orders || []).some((o) => o.late || o.stage === "rejected") ? "bg-surface-red-2 text-ink-red-7" : "bg-surface-gray-3 text-ink-gray-7" },
]);
const subtitle = computed(() => {
	if (!b.value) return "What to order, and orders on their way";
	const late = b.value.orders.filter((o) => o.late).length;
	return [nSugg.value ? `${nSugg.value} to order` : null, `${b.value.orders.length} open`, late ? `${late} late` : null].filter(Boolean).join(" · ");
});
const STAGES = [
	{ k: "rejected", l: "Rejected" },
	{ k: "draft", l: "Drafts" },
	{ k: "approval", l: "Waiting for approval" },
	{ k: "coming", l: "On their way" },
];
const orderGroups = computed(() => STAGES.map((s) => ({ ...s, rows: (b.value?.orders || []).filter((o) => o.stage === s.k) })).filter((g) => g.rows.length));
const chosen = (g) => g.rows.filter((r) => picked.value.has(r.name));

function pick(r, on) {
	const s = new Set(picked.value);
	on ? s.add(r.name) : s.delete(r.name);
	picked.value = s;
}
async function suppliers(txt) {
	return api("rx_ui.api.forms.search", { key: "purchase_order", fieldname: "supplier", txt, values: {} });
}

async function load() {
	loading.value = !!b.value;
	error.value = "";
	try {
		const r = await api("rx_ui.api.purchasing.board");
		r.can_receive = (bootNow()?.actions || []).some((a) => a.key === "receive");
		b.value = r;
	} catch (e) {
		error.value = errorText(e);
	} finally {
		loading.value = false;
	}
}

async function orderFrom(g) {
	const rows = chosen(g);
	busy.value = g.supplier || "-";
	error.value = "";
	try {
		const r = await api("rx_ui.api.purchasing.order", {
			names: rows.map((x) => x.name),
			supplier: g.supplier || otherSupplier.value,
			qtys: Object.fromEntries(rows.filter((x) => qtys[x.name] > 0).map((x) => [x.name, qtys[x.name]])),
		});
		toast.success(r.orders.length > 1 ? `${r.orders.length} draft orders made` : `Draft ${r.first}: check it and place it`);
		router.push(`/f/purchase_order/${encodeURIComponent(r.first)}`);
	} catch (e) {
		error.value = errorText(e);
		window.scrollTo({ top: 0 });
	} finally {
		busy.value = "";
	}
}

// Rx Home's "New purchase order" tile lands here with ?new=1
if (route.query.new) router.replace("/f/purchase_order/new");
else load();
</script>
