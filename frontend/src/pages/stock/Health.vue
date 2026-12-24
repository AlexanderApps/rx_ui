<!-- /stock-health: one branch's stock at a glance (rx_ui.api.health). Three tiles that are
     also the tabs: Running low (out of stock first, with any open stock advice), Expiring
     (expired ones to write off, then soonest), Not moving (most money tied up first).
     Each item opens its card in Item lookup. -->
<template>
	<PageTop desk="/app/query-report/Stock Balance" desk-title="Stock Balance in the desk" title="Stock health" :subtitle="data ? data.branch : 'Running low, expiring and not moving'" back="/" />
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<div v-if="data?.branches?.length > 1" class="mb-3">
			<div class="w-48"><Choice v-model="branch" :options="data.branches" label="Branch" height="8" /></div>
		</div>

		<ErrorNote v-if="error" :text="error" />
		<FigureSkeleton v-else-if="!data" :figures="3" grid="grid-cols-3" :lines="6" />
		<template v-else>
			<div class="grid grid-cols-3 gap-2 sm:gap-3" role="tablist" aria-label="Stock health">
				<button
					v-for="t in tiles"
					:key="t.k"
					role="tab"
					:aria-selected="tab === t.k"
					class="rounded-6 border px-3 py-2.5 text-left transition-colors sm:px-4 sm:py-3"
					:class="tab === t.k ? 'border-outline-gray-4 bg-surface-base' : 'border-outline-gray-1 bg-surface-base hover:border-outline-gray-2'"
					@click="tab = t.k"
				>
					<div class="flex items-center gap-1.5 text-xs font-medium text-ink-gray-6">
						<span :class="[t.icon, 'size-3.5 shrink-0']" />
						<span class="truncate sm:hidden">{{ t.s }}</span><span class="hidden truncate sm:inline">{{ t.l }}</span>
					</div>
					<div class="mt-1 text-xl font-semibold tabular-nums" :class="t.alert ? 'text-ink-red-7' : 'text-ink-gray-9'">{{ t.n }}</div>
					<div class="truncate text-xs text-ink-gray-5">{{ t.sub }}</div>
				</button>
			</div>

			<div class="relative mt-4">
				<RxLoader cover :show="loading" compact />

				<!-- running low -->
				<template v-if="tab === 'low'">
					<Empty v-if="!data.low.length" text="Nothing is running low" />
					<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
						<li v-for="r in data.low" :key="r.item_code">
							<RouterLink :to="card(r)" class="flex items-start gap-3 px-4 py-2.5 hover:bg-surface-gray-1">
								<div class="min-w-0 flex-1">
									<div class="truncate text-sm text-ink-gray-9">{{ r.item_name }}</div>
									<div class="truncate text-xs text-ink-gray-5">
										{{ [r.per_day ? `sells ${qty(r.per_day)}/day` : null, r.reorder_point ? `reorder at ${qty(r.reorder_point)}` : null, r.on_order ? `${qty(r.on_order)} on order` : null].filter(Boolean).join(" · ") }}
									</div>
									<div v-for="(a, i) in r.advice" :key="i" class="mt-1 inline-flex items-center gap-1 text-xs text-ink-blue-7">
										<span class="lucide-lightbulb size-3.5" />Suggested: {{ a.kind === "Transfer" ? "transfer" : "buy" }} {{ qty(a.qty) }}{{ a.from ? ` from ${a.from}` : "" }}
									</div>
								</div>
								<div class="shrink-0 text-right">
									<div class="text-sm tabular-nums" :class="r.out ? 'text-ink-red-7' : 'text-ink-gray-9'">{{ r.out ? "Out of stock" : `${qty(r.qty)} ${r.uom || ""}` }}</div>
									<div v-if="!r.out && r.days != null" class="text-xs tabular-nums" :class="r.days < r.lead ? 'text-ink-amber-7' : 'text-ink-gray-5'">{{ cover(r.days) }}</div>
								</div>
							</RouterLink>
						</li>
					</ul>
					<p v-if="data.low.length >= 200" class="mt-2 text-xs text-ink-gray-5">The first 200 are shown.</p>
					<a v-if="data.advice && data.low.some((r) => r.advice.length)" href="/app/stock-advice" class="mt-3 inline-flex items-center gap-1.5 text-sm text-ink-gray-6 hover:text-ink-gray-9">
						<span class="lucide-external-link size-4" />Decide on the suggestions in Stock advice (desk)
					</a>
				</template>

				<!-- expiring -->
				<template v-else-if="tab === 'expiring'">
					<div class="mb-2 flex items-center gap-2 text-sm text-ink-gray-6">
						<span>Expiring within</span>
						<div class="w-32"><Choice v-model="windowDays" :options="[30, 90, 180, 365].map((d) => ({ value: d, label: `${d} days` }))" label="Expiring within" height="8" /></div>
						<RouterLink v-if="data.can_write_off && data.summary.expired" to="/write-off" class="ms-auto">
							<Button variant="subtle" size="sm" icon-left="lucide-archive-x">Write off expired</Button>
						</RouterLink>
					</div>
					<Empty v-if="!data.expiring.length" :text="`Nothing expires within ${data.window} days`" />
					<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
						<li v-for="r in data.expiring" :key="r.batch_no + r.warehouse">
							<RouterLink :to="card(r)" class="flex items-start gap-3 px-4 py-2.5 hover:bg-surface-gray-1">
								<div class="min-w-0 flex-1">
									<div class="truncate text-sm text-ink-gray-9">{{ r.item_name }}</div>
									<div class="truncate text-xs text-ink-gray-5">
										{{ [`batch ${r.batch_no}`, multiWh ? r.warehouse_label : null, `${qty(r.qty)} ${r.uom || ""}`, r.value ? money(r.value) : null].filter(Boolean).join(" · ") }}
									</div>
									<div v-if="r.at_risk && !r.expired" class="mt-1 inline-flex items-center gap-1 text-xs text-ink-amber-7"><span class="lucide-hourglass size-3.5" />Won't all sell in time</div>
								</div>
								<div class="shrink-0 text-right">
									<div class="text-sm tabular-nums text-ink-gray-9">{{ date(r.expiry_date) }}</div>
									<div class="text-xs tabular-nums" :class="r.expired ? 'text-ink-red-7' : r.past_sell_by ? 'text-ink-amber-7' : 'text-ink-gray-5'">{{ left(r) }}</div>
								</div>
							</RouterLink>
						</li>
					</ul>
					<p v-if="data.expiring.length >= 200" class="mt-2 text-xs text-ink-gray-5">The first 200 are shown.</p>
				</template>

				<!-- not moving -->
				<template v-else>
					<p class="mb-2 text-sm text-ink-gray-6">In stock here for over {{ data.still_days }} days and not sold in that time.</p>
					<Empty v-if="!data.still.length" text="Everything here has sold recently" />
					<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
						<li v-for="r in data.still" :key="r.item_code">
							<RouterLink :to="card(r)" class="flex items-start gap-3 px-4 py-2.5 hover:bg-surface-gray-1">
								<div class="min-w-0 flex-1">
									<div class="truncate text-sm text-ink-gray-9">{{ r.item_name }}</div>
									<div class="truncate text-xs text-ink-gray-5">{{ r.last_sale ? `last sold ${date(r.last_sale)}` : "never sold here" }} · here since {{ date(r.since) }}</div>
								</div>
								<div class="shrink-0 text-right">
									<div class="text-sm tabular-nums text-ink-gray-9">{{ money(r.value) }}</div>
									<div class="text-xs tabular-nums text-ink-gray-5">{{ qty(r.qty) }} {{ r.uom }}</div>
								</div>
							</RouterLink>
						</li>
					</ul>
					<p v-if="data.still.length >= 200" class="mt-2 text-xs text-ink-gray-5">The first 200 are shown.</p>
				</template>
			</div>
		</template>
	</div>
</template>

<script setup>
import Choice from "@/components/Choice.vue";
import { computed, h, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Button } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import RxLoader from "@/components/RxLoader.vue";
import FigureSkeleton from "@/components/skeletons/FigureSkeleton.vue";
import { api, errorText } from "@/api";
import { date, money, qty } from "@/format";

// nothing to show: says so, and offers the other lists that have something in them
const OTHERS = { low: "Running low", expiring: "Expiring", still: "Not moving" };
const Empty = (props) =>
	h("div", { class: "rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-10 text-center" }, [
		h("div", { class: "mx-auto mb-3 size-12 grid place-items-center rounded-full bg-surface-green-2" }, [h("span", { class: "lucide-check size-6 text-ink-green-7" })]),
		h("div", { class: "text-base font-medium text-ink-gray-9" }, props.text),
		h(
			"div",
			{ class: "mt-3 flex flex-wrap justify-center gap-2" },
			Object.entries(OTHERS)
				.filter(([k]) => k !== tab.value && data.value?.[k]?.length)
				.map(([k, l]) => h(Button, { variant: "subtle", size: "sm", onClick: () => (tab.value = k) }, () => `${l} (${data.value[k].length})`)),
		),
	]);
Empty.props = ["text"];

const route = useRoute();
const router = useRouter();
const data = ref(null);
const loading = ref(false);
const error = ref("");
const branch = ref(null);
const windowDays = ref(90);
const tab = ref(["low", "expiring", "still"].includes(route.query.tab) ? route.query.tab : "low");
watch(tab, (t) => router.replace({ query: { ...route.query, tab: t } }));

const multiWh = computed(() => new Set((data.value?.expiring || []).map((r) => r.warehouse)).size > 1);
const tiles = computed(() => {
	const s = data.value?.summary || {};
	return [
		{ k: "low", l: "Running low", s: "Low", icon: "lucide-trending-down", n: s.low, alert: s.out > 0, sub: s.out ? `${s.out} out of stock` : "run out soon" },
		{ k: "expiring", l: "Expiring", s: "Expiring", icon: "lucide-hourglass", n: s.expiring, alert: s.expired > 0, sub: s.expired ? `${s.expired} expired` : s.expiring_value ? money(s.expiring_value) : `within ${data.value?.window} days` },
		{ k: "still", l: "Not moving", s: "Still", icon: "lucide-snail", n: s.still, alert: false, sub: s.still_value ? money(s.still_value) : `${data.value?.still_days} days unsold` },
	];
});

const card = (r) => ({ path: "/lookup", query: { item: r.item_code } });
function cover(d) {
	if (d < 1) return "less than a day";
	return `${Math.round(d)} ${Math.round(d) === 1 ? "day" : "days"} left`;
}
function left(r) {
	if (r.expired) return `expired ${-r.days} ${-r.days === 1 ? "day" : "days"} ago`;
	if (r.days === 0) return "expires today";
	return `${r.days} ${r.days === 1 ? "day" : "days"}${r.past_sell_by ? ", past sell-by" : ""}`;
}

let n = 0;
async function load() {
	const me = ++n;
	loading.value = !!data.value;
	error.value = "";
	try {
		const d = await api("rx_ui.api.health.health", { branch: branch.value, window: windowDays.value });
		if (me !== n) return;
		data.value = d;
		branch.value = d.branch;
	} catch (e) {
		if (me === n) error.value = errorText(e);
	} finally {
		if (me === n) loading.value = false;
	}
}
watch([branch, windowDays], (now, was) => {
	if (was && was[0] === null && now[0] && now[1] === was[1]) return; // the first answer setting the branch
	load();
});
load();
</script>
