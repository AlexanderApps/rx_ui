<!-- /adr: adverse reaction reports to the FDA (Rx Care's Rx ADR Report). Open ones first,
     by when they're due (serious: 7 days from when the pharmacy learned of it, others 28),
     then the latest sent. New report opens the short form. -->
<template>
	<PageTop title="Adverse reactions" subtitle="Reports to the FDA" back="/">
		<template #actions>
			<RouterLink to="/adr/new"><Button variant="solid" size="sm" icon-left="lucide-plus">New report</Button></RouterLink>
		</template>
		<template #mobile>
			<RouterLink to="/adr/new"><Button variant="ghost" size="md" icon="lucide-plus" label="New report" /></RouterLink>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" />
		<ListSkeleton v-else-if="!data" :rows="6" />
		<template v-else>
			<h3 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Open</h3>
			<div v-if="!data.open.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center">
				<div class="mx-auto mb-3 size-12 grid place-items-center rounded-full bg-surface-green-2"><span class="lucide-check size-6 text-ink-green-7" /></div>
				<div class="text-base font-medium text-ink-gray-9">Nothing waiting to go to the FDA</div>
				<p class="mt-1 text-sm text-ink-gray-6">A patient reports a reaction, a product fails or a medicine doesn't work: start a new report.</p>
			</div>
			<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<li v-for="r in data.open" :key="r.name"><Row :r="r" /></li>
			</ul>

			<template v-if="data.done.length">
				<h3 class="mb-2 mt-6 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Sent lately</h3>
				<ul class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
					<li v-for="r in data.done" :key="r.name"><Row :r="r" /></li>
				</ul>
			</template>
			<a :href="data.desk_list_url" class="mt-4 inline-flex items-center gap-1.5 text-sm text-ink-gray-6 hover:text-ink-gray-9"><span class="lucide-external-link size-4" />All reports in the desk</a>
		</template>
	</div>
</template>

<script setup>
import { h, ref } from "vue";
import { RouterLink } from "vue-router";
import { Badge, Button } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { api, errorText } from "@/api";
import { date } from "@/format";

const data = ref(null);
const error = ref("");

function due(r) {
	if (r.status === "Sent to FDA" || r.status === "Closed") return { theme: r.on_time ? "green" : "gray", label: `${r.status === "Closed" ? "Closed" : "Sent"} ${date(r.sent_on)}${r.on_time ? "" : " (late)"}` };
	const d = r.days_left;
	if (d < 0) return { theme: "red", label: `${-d} ${-d === 1 ? "day" : "days"} late` };
	if (d === 0) return { theme: "red", label: "Due today" };
	return { theme: d <= 2 ? "amber" : "gray", label: `Due in ${d} ${d === 1 ? "day" : "days"}` };
}

const Row = (p) => {
	const r = p.r;
	const b = due(r);
	return h(RouterLink, { to: `/adr/${encodeURIComponent(r.name)}`, class: "flex items-center gap-3 px-4 py-2.5 hover:bg-surface-gray-1" }, () => [
		h("div", { class: "min-w-0 flex-1" }, [
			h("div", { class: "flex items-center gap-2" }, [
				h("span", { class: "truncate text-sm font-medium text-ink-gray-9" }, r.patient_name),
				r.serious ? h(Badge, { theme: "red", label: "Serious", size: "sm" }) : null,
				r.status === "Ready" ? h(Badge, { theme: "blue", label: "Ready", size: "sm" }) : null,
			]),
			h("div", { class: "truncate text-xs text-ink-gray-5" }, [r.report_type, r.reaction].filter(Boolean).join(" · ")),
		]),
		h(Badge, { theme: b.theme, label: b.label }),
		h("span", { class: "lucide-chevron-right size-4 shrink-0 text-ink-gray-4" }),
	]);
};
Row.props = ["r"];

(async () => {
	try {
		data.value = await api("rx_ui.api.adr.listing");
	} catch (e) {
		error.value = errorText(e);
	}
})();
</script>
