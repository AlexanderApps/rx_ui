<!-- /advice: Rx Stock's nightly suggestions for the person's branches. To transfer (move
     stock before a branch runs out) and At risk of expiry (move a batch to a branch that
     will sell it in time, or take it on: sell first, ask the supplier, mark down). Tick,
     change a quantity, Accept (draft transfer requests, opened in the simple form) or
     Dismiss for a while. Purchases are decided on Purchase orders. -->
<template>
	<PageTop title="Stock advice" :subtitle="b?.computed_on ? `Worked out ${dateTime(b.computed_on)}` : 'Suggestions from what sells'" back="/" />
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<div class="mb-3 flex rounded-4 bg-surface-gray-2 p-0.5 text-sm" role="tablist" aria-label="Stock advice">
			<button v-for="t in tabs" :key="t.k" role="tab" :aria-selected="tab === t.k" class="flex flex-1 items-center justify-center rounded-3 px-2.5 py-1 sm:flex-none" :class="tab === t.k ? 'bg-surface-base text-ink-gray-9 shadow-sm' : 'text-ink-gray-6'" @click="go(t.k)">
				{{ t.l }}<span v-if="t.n" class="ms-1.5 rounded-full bg-surface-gray-3 px-1.5 text-xs tabular-nums text-ink-gray-7">{{ t.n }}</span>
			</button>
		</div>

		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<RxLoader v-if="!b && !error" />
		<div v-else-if="b" class="relative">
			<RxLoader cover :show="loading" compact />
			<div v-if="!rows.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-10 text-center">
				<div class="mx-auto mb-3 size-12 grid place-items-center rounded-full bg-surface-green-2"><span class="lucide-check size-6 text-ink-green-7" /></div>
				<div class="text-base font-medium text-ink-gray-9">{{ tab === "expiry" ? "No batch at risk of expiry" : "Nothing to move between branches" }}</div>
			</div>
			<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<li v-for="r in rows" :key="r.name" class="flex items-start gap-3 px-4 py-3" :class="r.status === 'Accepted' ? 'bg-surface-gray-1' : ''">
					<Checkbox v-if="r.status === 'Open'" :model-value="picked.has(r.name)" size="sm" class="mt-0.5" :aria-label="`Pick ${r.item_name}`" @update:model-value="(v) => pick(r, v)" />
					<span v-else class="lucide-user-check mt-0.5 size-4 text-ink-gray-5" />
					<div class="min-w-0 flex-1">
						<div class="flex flex-wrap items-center gap-2">
							<RouterLink :to="{ path: '/lookup', query: { item: r.item } }" class="text-sm text-ink-gray-9 hover:underline">{{ r.item_name || r.item }}</RouterLink>
							<Badge v-if="r.priority === 'Urgent'" theme="red" label="Urgent" />
							<Badge v-else-if="r.priority === 'High'" theme="amber" label="Soon" />
							<Badge v-if="r.status === 'Accepted'" theme="blue" label="Taken on" />
						</div>
						<div class="mt-0.5 text-xs text-ink-gray-6">
							<template v-if="r.attention">Batch {{ r.batch_no }} · expires {{ date(r.expiry_date) }} · {{ qty(r.move_qty) }} {{ r.move_uom }} won't sell in time{{ r.from ? ` at ${r.from}` : "" }}</template>
							<template v-else>{{ r.from || "—" }} → <span class="font-medium text-ink-gray-8">{{ r.to }}</span>{{ r.batch_no ? ` · batch ${r.batch_no}, expires ${date(r.expiry_date)}` : ` · ${Math.round(r.days_cover)} days left there` }}</template>
						</div>
						<details class="mt-1">
							<summary class="cursor-pointer text-xs text-ink-gray-5 hover:text-ink-gray-7">Why</summary>
							<p class="mt-1 text-xs text-ink-gray-6">{{ r.reason }}</p>
						</details>
					</div>
					<div v-if="!r.attention && r.status === 'Open'" class="flex shrink-0 items-center gap-1.5">
						<input :value="qtys[r.name] ?? r.move_qty" type="number" inputmode="decimal" min="0" step="any" class="h-8 w-20 rounded-4 border border-outline-gray-2 bg-surface-base px-2 text-right text-sm tabular-nums" :aria-label="`Quantity of ${r.item_name}`" @input="qtys[r.name] = Number($event.target.value)" />
						<span class="w-10 truncate text-xs text-ink-gray-5">{{ r.move_uom }}</span>
					</div>
				</li>
			</ul>
			<RouterLink v-if="b.purchases" to="/purchase-orders" class="mt-4 inline-flex items-center gap-1.5 text-sm text-ink-gray-6 hover:text-ink-gray-9"><span class="lucide-shopping-cart size-4" />{{ b.purchases }} {{ b.purchases === 1 ? "item" : "items" }} to order: on Purchase orders</RouterLink>
		</div>

		<component :is="isMobile ? ActionBar : 'div'" v-if="chosen.length">
			<div class="flex items-center gap-2" :class="isMobile ? '' : 'sticky bottom-0 mt-4 border-t border-outline-gray-1 bg-surface-base py-3'">
				<span class="me-auto text-sm text-ink-gray-7">{{ chosen.length }} picked</span>
				<Button variant="subtle" size="md" icon-left="lucide-bell-off" @click="dismissOpen = true">Dismiss</Button>
				<Button variant="solid" size="md" icon-left="lucide-check" :loading="busy" @click="accept">{{ acceptLabel }}</Button>
			</div>
		</component>
		<DismissAdviceDialog v-if="b" v-model:open="dismissOpen" :names="chosen" :reasons="b.reasons" :snooze-days="b.snooze_days" @done="done" />
	</div>
</template>

<script setup>
import { computed, reactive, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Badge, Button, Checkbox, toast } from "frappe-ui";
import ActionBar from "@/components/ActionBar.vue";
import DismissAdviceDialog from "@/components/DismissAdviceDialog.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import RxLoader from "@/components/RxLoader.vue";
import { api, errorText } from "@/api";
import { date, dateTime, qty } from "@/format";
import { isMobile } from "@/screen";

const route = useRoute();
const router = useRouter();
const b = ref(null);
const error = ref("");
const loading = ref(false);
const busy = ref(false);
const tab = ref(route.query.tab === "expiry" ? "expiry" : "transfer");
const picked = reactive(new Set());
const qtys = reactive({});
const dismissOpen = ref(false);

const tabs = computed(() => [
	{ k: "transfer", l: "To transfer", n: b.value?.transfer.filter((r) => r.status === "Open").length },
	{ k: "expiry", l: "At risk of expiry", n: b.value?.expiry.filter((r) => r.status === "Open").length },
]);
const rows = computed(() => (b.value ? b.value[tab.value] : []));
const chosen = computed(() => rows.value.filter((r) => picked.has(r.name)).map((r) => r.name));
const acceptLabel = computed(() => {
	const sel = rows.value.filter((r) => picked.has(r.name));
	return sel.every((r) => r.attention) ? "Take on" : sel.some((r) => r.attention) ? "Move / take on" : "Move";
});

const pick = (r, v) => (v ? picked.add(r.name) : picked.delete(r.name));
function go(k) {
	tab.value = k;
	picked.clear();
	router.replace({ query: k === "expiry" ? { tab: "expiry" } : {} });
}

async function load() {
	loading.value = true;
	try {
		b.value = await api("rx_ui.api.advice.board");
	} catch (e) {
		error.value = errorText(e);
	} finally {
		loading.value = false;
	}
}

async function accept() {
	busy.value = true;
	error.value = "";
	try {
		const q = Object.fromEntries(chosen.value.filter((n) => qtys[n] > 0).map((n) => [n, qtys[n]]));
		const r = await api("rx_ui.api.advice.accept", { names: chosen.value, qtys: q });
		picked.clear();
		if (r.requests.length === 1) {
			toast.success(`Draft transfer ${r.requests[0]}: check it and submit`);
			router.push(`/f/material_request/${encodeURIComponent(r.requests[0])}`);
			return;
		}
		toast.success(r.requests.length ? `${r.requests.length} draft transfers made (in Drafts)` : "Taken on");
		await load();
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}

function done() {
	picked.clear();
	load();
}

load();
</script>
