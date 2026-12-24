<!-- /offline: sales POS Next tills made offline (rx_setup's Rx POS Offline Issue). Not
     saved first (the till retries them; the error says why, usually stock), then saved
     with another batch than the one picked, then the latest resolved. -->
<template>
	<PageTop title="Offline sales" subtitle="Sales made offline that need a look" back="/" />
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ScreenTabs :tabs="[{ key: 'shifts', l: 'Tills and shifts' }, { key: 'offline', l: 'Offline sales' }]" current="offline" label="Tills" />
		<ErrorNote v-if="error" :text="error" />
		<ListSkeleton v-else-if="!data" class="mt-2" end="amount" />
		<template v-else>
			<h3 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Open</h3>
			<div v-if="!data.open.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center">
				<div class="mx-auto mb-3 size-12 grid place-items-center rounded-full bg-surface-green-2"><span class="lucide-check size-6 text-ink-green-7" /></div>
				<div class="text-base font-medium text-ink-gray-9">Every offline sale is saved</div>
			</div>
			<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<li v-for="r in data.open" :key="r.name"><Row :r="r" /></li>
			</ul>
			<template v-if="data.done.length">
				<h3 class="mb-2 mt-6 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Resolved lately</h3>
				<ul class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
					<li v-for="r in data.done" :key="r.name"><Row :r="r" /></li>
				</ul>
			</template>
			<a :href="data.desk_list_url" class="mt-4 inline-flex items-center gap-1.5 text-sm text-ink-gray-6 hover:text-ink-gray-9"><span class="lucide-external-link size-4" />All in the desk</a>
		</template>
	</div>
</template>

<script setup>
import { h, ref } from "vue";
import { RouterLink } from "vue-router";
import { Badge } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import ScreenTabs from "@/components/ScreenTabs.vue";
import PageTop from "@/components/PageTop.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { api, errorText } from "@/api";
import { dateTime, money } from "@/format";

const data = ref(null);
const error = ref("");

const badge = (r) =>
	r.status === "Resolved"
		? { theme: "gray", label: "Resolved" }
		: r.kind === "Sync Failed"
			? { theme: "red", label: "Not saved" }
			: { theme: "amber", label: "Batch changed" };

const Row = (p) => {
	const r = p.r;
	const sub = r.kind === "Sync Failed" && r.status === "Open" ? r.error : [r.sales_invoice, r.note].filter(Boolean).join(" · ");
	return h(RouterLink, { to: `/offline/${encodeURIComponent(r.name)}`, class: "flex items-center gap-3 px-4 py-2.5 hover:bg-surface-gray-1" }, () => [
		h("span", { class: `${r.kind === "Sync Failed" ? "lucide-wifi-off" : "lucide-layers"} size-4 shrink-0 text-ink-gray-5` }),
		h("div", { class: "min-w-0 flex-1" }, [
			h("div", { class: "truncate text-sm text-ink-gray-9" }, `${r.till || "A till"} · ${r.cashier || ""} · ${money(r.total)}`),
			h("div", { class: "truncate text-xs text-ink-gray-5" }, [dateTime(r.sold_on), r.customer, sub].filter(Boolean).join(" · ")),
		]),
		h(Badge, badge(r)),
		h("span", { class: "lucide-chevron-right size-4 shrink-0 text-ink-gray-4" }),
	]);
};
Row.props = ["r"];

(async () => {
	try {
		data.value = await api("rx_ui.api.offline.listing");
	} catch (e) {
		error.value = errorText(e);
	}
})();
</script>
