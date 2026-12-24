<!-- /shifts: tills and shifts (POS Next). Tills open now, with what they've sold; one left
     open from an earlier day is flagged and can be closed here for the cashier (Close the
     till: the amounts counted against what's expected). Then the closings of the last two
     weeks, short / over / balanced; each opens its count by way of payment. -->
<template>
	<PageTop title="Tills and shifts" subtitle="Open tills and how each closing counted" back="/" />
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ScreenTabs :tabs="[{ key: 'shifts', l: 'Tills and shifts' }, { key: 'offline', l: 'Offline sales' }]" current="shifts" label="Tills" />
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<ListSkeleton v-if="!data && !error" class="mt-2" end="amount" />
		<template v-else-if="data">
			<h3 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Open now</h3>
			<div v-if="!data.open.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-6 text-center text-sm text-ink-gray-6">No till is open.</div>
			<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<li v-for="o in data.open" :key="o.name" class="flex flex-wrap items-center gap-3 px-4 py-2.5">
					<span class="lucide-monitor size-4 shrink-0 text-ink-gray-5" />
					<div class="min-w-0 flex-1">
						<div class="flex items-center gap-2">
							<span class="truncate text-sm font-medium text-ink-gray-9">{{ o.till }}</span>
							<Badge v-if="o.stale" theme="red" label="Left open" />
						</div>
						<div class="truncate text-xs text-ink-gray-5">{{ o.cashier }} · since {{ dateTime(o.since) }} · {{ o.sales }} {{ o.sales === 1 ? "sale" : "sales" }}, {{ money(o.amount, data.currency) }}</div>
					</div>
					<Button v-if="data.can_close" :variant="o.stale ? 'solid' : 'subtle'" size="sm" icon-left="lucide-lock" @click="closing = o.name">Close the till</Button>
				</li>
			</ul>

			<div class="mb-2 mt-6 flex items-center gap-2">
				<h3 class="me-auto text-xs font-medium uppercase tracking-wide text-ink-gray-5">Closed in the last {{ data.days }} days</h3>
				<div class="flex rounded-4 bg-surface-gray-2 p-0.5 text-sm" role="tablist" aria-label="Which closings">
					<button v-for="t in [{ k: 0, l: 'All' }, { k: 1, l: 'Short or over' }]" :key="t.k" role="tab" :aria-selected="only === t.k" class="rounded-3 px-2.5 py-1" :class="only === t.k ? 'bg-surface-base text-ink-gray-9 shadow-sm' : 'text-ink-gray-6'" @click="only = t.k; load()">{{ t.l }}</button>
				</div>
			</div>
			<div v-if="!data.closings.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-6 text-center text-sm text-ink-gray-6">{{ only ? "Every closing balanced." : "No closing yet." }}</div>
			<ul v-else class="relative divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<RxLoader cover :show="loading" compact />
				<li v-for="c in data.closings" :key="c.name">
					<RouterLink :to="`/shifts/${encodeURIComponent(c.name)}`" class="flex items-center gap-3 px-4 py-2.5 hover:bg-surface-gray-1">
						<div class="min-w-0 flex-1">
							<div class="truncate text-sm text-ink-gray-9">{{ c.till }} · {{ c.cashier }}</div>
							<div class="truncate text-xs text-ink-gray-5">{{ dateTime(c.start) }} – {{ dateTime(c.end) }} · {{ money(c.total, data.currency) }}</div>
						</div>
						<Badge v-bind="tone(c)" />
						<span class="lucide-chevron-right size-4 shrink-0 text-ink-gray-4" />
					</RouterLink>
				</li>
			</ul>
			<a :href="data.desk_list_url" class="mt-4 inline-flex items-center gap-1.5 text-sm text-ink-gray-6 hover:text-ink-gray-9"><span class="lucide-external-link size-4" />All closings in the desk</a>
		</template>
		<CloseTillDialog v-if="closing" :opening-shift="closing" @update:open="(v) => !v && (closing = null)" @closed="onClosed" />
	</div>
</template>

<script setup>
import { ref } from "vue";
import { useRouter } from "vue-router";
import { Badge, Button } from "frappe-ui";
import CloseTillDialog from "@/components/CloseTillDialog.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import ScreenTabs from "@/components/ScreenTabs.vue";
import PageTop from "@/components/PageTop.vue";
import RxLoader from "@/components/RxLoader.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { api, errorText } from "@/api";
import { dateTime, money } from "@/format";

const router = useRouter();
const data = ref(null);
const error = ref("");
const loading = ref(false);
const only = ref(0);
const closing = ref(null);

function tone(c) {
	if (!c.off) return { theme: "green", label: "Balanced" };
	const m = money(Math.abs(c.difference), data.value.currency);
	if (c.difference < 0) return { theme: "red", label: `Short ${m}` };
	if (c.difference > 0) return { theme: "amber", label: `Over ${m}` };
	return { theme: "amber", label: "Off, evens out" };
}

async function load() {
	loading.value = true;
	error.value = "";
	try {
		data.value = await api("rx_ui.api.shifts.overview", { only_differences: only.value });
	} catch (e) {
		error.value = errorText(e);
	} finally {
		loading.value = false;
	}
}

function onClosed(r) {
	closing.value = null;
	router.push(`/shifts/${encodeURIComponent(r.name)}`);
}

load();
</script>
