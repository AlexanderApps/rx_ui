<!-- Transfers: requests from other branches to approve and send, what's arriving, what I
     sent, and my branches' own requests (where each stands; stop / reopen). Approve,
     decline, stop and reopen are rx_setup's (rx_setup.transfer_requests). -->
<template>
	<PageTop desk="/app/material-request?material_request_type=Material%20Transfer" title="Transfers" subtitle="Between branches, through transit" back="/">
		<template #actions>
			<RouterLink to="/f/material_request/new?material_request_type=Material%20Transfer"><Button variant="subtle" size="sm" icon-left="lucide-clipboard-list">Ask a branch</Button></RouterLink>
			<RouterLink v-if="o?.can_push" to="/transfers/push"><Button variant="solid" size="sm" icon-left="lucide-send">Send stock</Button></RouterLink>
		</template>
		<template #mobile>
			<RouterLink to="/f/material_request/new?material_request_type=Material%20Transfer"><Button variant="ghost" size="md" icon="lucide-clipboard-list" label="Ask a branch" /></RouterLink>
			<RouterLink v-if="o?.can_push" to="/transfers/push"><Button variant="ghost" size="md" icon="lucide-send" label="Send stock" /></RouterLink>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1200px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<PageTabs v-model="tab" :tabs="tabs" label="Transfers" />

		<ListSkeleton v-if="loading && !o" class="mt-2" />
		<template v-else-if="o">
			<EmptyState v-if="!rows.length" icon="lucide-arrow-left-right">
{{ empty[tab] }}
<template v-if="tab === 'to_send' || tab === 'asked'" #actions><RouterLink to="/f/material_request/new?material_request_type=Material%20Transfer"><Button variant="subtle" size="sm" icon-left="lucide-clipboard-list">Ask another branch for stock</Button></RouterLink></template>
</EmptyState>

			<!-- requests waiting for my branch's approval -->
			<ul v-else-if="tab === 'to_approve'" class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<li v-for="r in rows" :key="r.name" class="flex flex-wrap items-center gap-3 px-4 py-3">
					<RouterLink :to="`/transfers/send/${encodeURIComponent(r.name)}`" class="flex min-w-0 flex-1 items-center gap-3">
						<div class="size-9 shrink-0 grid place-items-center rounded-4 bg-surface-amber-1"><span class="lucide-badge-check size-4 text-ink-amber-7" /></div>
						<div class="min-w-0 flex-1">
							<div class="truncate text-sm font-medium text-ink-gray-9">{{ r.to_label }} asks {{ r.from_label }}</div>
							<div class="truncate text-xs text-ink-gray-5">{{ r.lines }} {{ r.lines === 1 ? "item" : "items" }}<span v-if="r.needed_by"> · needed {{ when(r.needed_by) }}</span> · asked by {{ r.asked_by }} · {{ r.name }}</div>
						</div>
						<Badge v-if="r.overdue" theme="red" :label="late(r)" />
					</RouterLink>
					<div v-if="r.can_decide" class="flex gap-2">
						<Button variant="subtle" theme="red" size="sm" icon-left="lucide-x" @click="ask(r)">Decline</Button>
						<Button variant="solid" size="sm" icon-left="lucide-check" :loading="busy === r.name" @click="approve(r)">Approve</Button>
					</div>
					<span v-else class="text-xs text-ink-gray-5">Waiting for {{ r.from_label }}'s manager</span>
				</li>
			</ul>

			<!-- drafts of stock sent without a request: finished on Send stock -->
			<ul v-else-if="tab === 'drafts'" class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<li v-for="r in rows" :key="r.name">
					<RouterLink :to="`/transfers/push/${encodeURIComponent(r.name)}`" class="flex items-center gap-3 px-4 py-3 hover:bg-surface-gray-1">
						<div class="size-9 shrink-0 grid place-items-center rounded-4 bg-surface-gray-2"><span class="lucide-file-pen-line size-4 text-ink-gray-7" /></div>
						<div class="min-w-0 flex-1">
							<div class="truncate text-sm font-medium text-ink-gray-9">To {{ r.to_label || "—" }} <span class="font-normal text-ink-gray-5">from {{ r.from_label }}</span></div>
							<div class="truncate text-xs text-ink-gray-5">{{ r.lines }} {{ r.lines === 1 ? "line" : "lines" }}<span v-if="r.transit"> · through transit</span> · saved {{ when(r.modified.slice(0, 10)) }} by {{ r.by }} · {{ r.name }}</div>
						</div>
						<Badge theme="gray" label="Draft" />
					</RouterLink>
				</li>
			</ul>

			<!-- my branches' own requests -->
			<ul v-else-if="tab === 'asked'" class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<li v-for="r in rows" :key="r.name" class="flex flex-wrap items-center gap-3 px-4 py-3">
					<RouterLink :to="`/f/material_request/${encodeURIComponent(r.name)}`" class="flex min-w-0 flex-1 items-center gap-3">
						<div class="size-9 shrink-0 grid place-items-center rounded-4 bg-surface-gray-2"><span class="lucide-clipboard-list size-4 text-ink-gray-7" /></div>
						<div class="min-w-0 flex-1">
							<div class="truncate text-sm font-medium text-ink-gray-9">From {{ r.from_label }} <span class="font-normal text-ink-gray-5">for {{ r.to_label }}</span></div>
							<div class="truncate text-xs text-ink-gray-5">{{ r.lines }} {{ r.lines === 1 ? "item" : "items" }}<span v-if="r.needed_by"> · needed {{ when(r.needed_by) }}</span> · asked by {{ r.asked_by }} · {{ r.name }}</div>
							<div v-if="r.reason" class="mt-0.5 text-xs text-ink-red-7">{{ r.decided_by ? `${r.decided_by}: ` : "" }}{{ r.reason }}</div>
						</div>
						<Badge :theme="STATES[r.state]?.theme || 'gray'" :label="r.part_sent && r.state === 'To Send' ? 'Part sent' : STATES[r.state]?.label || r.state" />
					</RouterLink>
					<Button v-if="r.can_stop" variant="subtle" size="sm" icon-left="lucide-circle-stop" :loading="busy === r.name" @click="stop(r)">Stop</Button>
					<Button v-else-if="r.can_reopen" variant="subtle" size="sm" icon-left="lucide-rotate-ccw" :loading="busy === r.name" @click="reopen(r)">Reopen</Button>
				</li>
			</ul>

			<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<!-- wide: a table, each detail in its own column -->
				<li class="hidden items-center gap-3 bg-surface-gray-1 px-4 py-2 text-xs font-medium text-ink-gray-5 @3xl:flex" aria-hidden="true">
					<span class="w-9 shrink-0" />
					<span class="min-w-0 flex-1">{{ tab === "arriving" ? "From" : "To" }}</span>
					<span class="w-16 shrink-0 text-end">Items</span>
					<span class="w-28 shrink-0">{{ tab === "to_send" ? "Needed" : "Sent" }}</span>
					<span class="w-40 shrink-0">{{ tab === "to_send" ? "Asked by" : "Delivery" }}</span>
					<span class="w-44 shrink-0">{{ tab === "to_send" ? "Request" : "Transfer" }}</span>
					<span class="w-32 shrink-0" />
				</li>
				<li v-for="r in rows" :key="r.name">
					<RouterLink :to="link(r)" class="flex items-center gap-3 px-4 py-3 hover:bg-surface-gray-1">
						<div class="size-9 shrink-0 grid place-items-center rounded-4 bg-surface-gray-2">
							<span :class="[tab === 'to_send' ? 'lucide-package' : tab === 'arriving' ? 'lucide-package-open' : r.transit ? 'lucide-truck' : 'lucide-arrow-right-left', 'size-4 text-ink-gray-7']" />
						</div>
						<div class="min-w-0 flex-1">
							<div class="truncate text-sm font-medium text-ink-gray-9">
								<template v-if="tab === 'to_send'">For {{ r.to_label }}</template>
								<template v-else-if="tab === 'arriving'">From {{ r.from_label }}</template>
								<template v-else>To {{ r.to_label }}</template>
							</div>
							<div class="truncate text-xs text-ink-gray-5 @3xl:hidden">
								{{ r.lines }} {{ r.lines === 1 ? "item" : "items" }}
								<template v-if="tab === 'to_send'"><span v-if="r.needed_by"> · needed {{ when(r.needed_by) }}</span> · asked by {{ r.asked_by }}</template>
								<template v-else> · sent {{ r.days === 0 ? "today" : `${r.days} d ago` }}<span v-if="r.delivery"> · {{ r.delivery }}</span></template>
								· {{ r.name }}
							</div>
						</div>
						<span class="hidden w-16 shrink-0 text-end text-sm tabular-nums text-ink-gray-7 @3xl:block">{{ r.lines }}</span>
						<span class="hidden w-28 shrink-0 text-sm text-ink-gray-7 @3xl:block">
							<template v-if="tab === 'to_send'">{{ r.needed_by ? when(r.needed_by) : "—" }}</template>
							<template v-else>{{ r.days === 0 ? "today" : `${r.days} d ago` }}</template>
						</span>
						<span class="hidden w-40 shrink-0 truncate text-sm text-ink-gray-7 @3xl:block">{{ tab === "to_send" ? r.asked_by : r.delivery || (r.transit === false ? "Straight in" : "—") }}</span>
						<span class="hidden w-44 shrink-0 truncate text-xs text-ink-gray-5 @3xl:block">{{ r.name }}</span>
						<span class="flex shrink-0 items-center justify-end gap-3 @3xl:w-32">
							<Badge v-if="r.overdue" theme="red" :label="tab === 'to_send' ? late(r) : 'Overdue'" />
							<Badge v-else-if="r.part_sent" theme="amber" label="Part sent" />
							<Badge v-else-if="r.state" :theme="r.theme" :label="r.state" />
							<span class="lucide-chevron-right size-4 text-ink-gray-4" />
						</span>
					</RouterLink>
				</li>
			</ul>
			<div class="mt-3 flex flex-wrap justify-between gap-2 text-sm">
				<span v-if="tab === 'asked'" class="text-ink-gray-5">Open requests, and those finished in the last 30 days.</span>
				<span v-else-if="tab === 'to_send' && o.approval" class="text-ink-gray-5">Approved requests. New ones wait under To approve.</span>
				<span v-else-if="tab === 'sent'" class="text-ink-gray-5">On its way, and the rest of the last 30 days. Open one to see where it is.</span>
				<span v-else />
				<span class="flex gap-4">
					<RouterLink v-if="canRegister" to="/transfer-register" class="text-ink-gray-6 hover:text-ink-gray-9">Transfer register →</RouterLink>
					<a href="/app/query-report/Goods in Transit" class="text-ink-gray-6 hover:text-ink-gray-9">Goods in Transit report in the desk →</a>
				</span>
			</div>
		</template>
	</div>
	<ReasonDialog
		v-model:open="reasonOpen"
		:title="`Decline ${current?.name || ''}`"
		:text="current ? `${current.to_label} sees why. Nothing more is sent for it; you can still approve it later.` : ''"
		action="Decline"
		icon="lucide-x"
		method="rx_setup.ui_api.transfer_requests.decline"
		:args="{ name: current?.name }"
		@done="done('Declined')"
	/>
</template>

<script setup>
import EmptyState from "@/components/EmptyState.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { computed, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Badge, Button, toast } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTabs from "@/components/PageTabs.vue";
import PageTop from "@/components/PageTop.vue";
import ReasonDialog from "@/components/ReasonDialog.vue";
import { api, errorText } from "@/api";
import { bootNow, refreshCounts } from "@/boot";
import { confirmAction } from "@/leave";
import { date } from "@/format";

const KEYS = ["to_approve", "to_send", "arriving", "sent", "drafts", "asked"];
const STATES = {
	"Waiting for Approval": { label: "Waiting for approval", theme: "orange" },
	"To Send": { label: "To send", theme: "blue" },
	Declined: { label: "Declined", theme: "red" },
	Stopped: { label: "Stopped", theme: "gray" },
	Done: { label: "Sent", theme: "green" },
};
const o = ref(null);
const loading = ref(false);
const error = ref("");
const busy = ref("");
const route = useRoute();
const router = useRouter();
// the tab is in the address (?tab=arriving): back and links return to it
const tab = ref(KEYS.includes(route.query.tab) ? route.query.tab : "to_send");
watch(tab, (t) => router.replace({ query: { ...route.query, tab: t } }));
const amber = "bg-surface-amber-2 text-ink-amber-7";
const tabs = computed(() =>
	[
		(o.value?.to_approve?.length || (o.value?.approval && o.value?.can_decide_any)) && { k: "to_approve", l: "To approve", n: o.value.to_approve.length, tone: amber },
		{ k: "to_send", l: "To send", n: o.value?.to_send?.length },
		{ k: "arriving", l: "Arriving", n: o.value?.arriving?.length },
		{ k: "sent", l: "Sent", n: o.value?.sent?.filter((r) => r.open).length },
		// while loading too, so ?tab=drafts holds until the overview says whether there are any
		(!o.value || o.value.drafts?.length || o.value.can_push) && { k: "drafts", l: "Drafts", n: o.value?.drafts?.length },
		{ k: "asked", l: "My requests", n: o.value?.asked?.filter((r) => r.state === "Waiting for Approval" || r.state === "To Send").length },
	].filter(Boolean)
);
const empty = {
	to_approve: "No request is waiting for your approval.",
	to_send: "No branch is waiting for stock from you.",
	arriving: "Nothing is on its way to your branch.",
	sent: "Nothing sent in the last 30 days.",
	drafts: "No draft transfer. On Send stock, Save draft keeps one to finish later.",
	asked: "Your branch hasn't asked for stock lately.",
};
// requests by when they're needed: the most overdue first, those with no date last
const NEEDED = ["to_approve", "to_send", "asked"];
const rows = computed(() => {
	const list = o.value?.[tab.value] || [];
	if (!NEEDED.includes(tab.value)) return list;
	return [...list].sort((a, b) => (a.needed_by || "9999").localeCompare(b.needed_by || "9999"));
});
// a needed-by date, without the year when it's this year's ("Dec 16")
function when(d) {
	const t = new Date(`${d}T00:00:00`);
	if (Number.isNaN(+t)) return d;
	return t.getFullYear() === new Date().getFullYear() ? t.toLocaleDateString(undefined, { day: "numeric", month: "short" }) : date(d);
}
// how late a request is: "3 days late" (from its needed-by date)
function late(r) {
	const d = r.needed_by && Math.round((new Date(new Date().toDateString()) - new Date(`${r.needed_by}T00:00:00`)) / 86400000);
	return d > 0 ? `${d} ${d === 1 ? "day" : "days"} late` : "Late";
}
const canRegister = (bootNow()?.actions || []).some((a) => a.key === "transfer-register");
const link = (r) => (tab.value === "to_send" ? `/transfers/send/${encodeURIComponent(r.name)}` : `/transfers/arrive/${encodeURIComponent(r.name)}?from=${tab.value}`);

async function load() {
	try {
		o.value = await api("rx_ui.api.transfers.overview");
	} catch (e) {
		error.value = errorText(e);
	}
}
onMounted(async () => {
	loading.value = true;
	await load();
	loading.value = false;
	if (!route.query.tab && o.value) {
		if (o.value.to_approve.some((r) => r.can_decide)) tab.value = "to_approve";
		else if (!o.value.to_send.length && o.value.arriving.length) tab.value = "arriving";
	}
});

const reasonOpen = ref(false);
const current = ref(null);
function ask(r) {
	current.value = r;
	reasonOpen.value = true;
}
async function done(msg) {
	toast.success(`${current.value?.name}: ${msg.toLowerCase()}`);
	refreshCounts();
	await load();
}

async function run(r, method, msg) {
	busy.value = r.name;
	error.value = "";
	try {
		await api(`rx_setup.ui_api.transfer_requests.${method}`, { name: r.name });
		current.value = r;
		await done(msg);
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = "";
	}
}
const approve = (r) => run(r, "approve", "Approved");
const reopen = (r) => run(r, "reopen", "Reopened");
async function stop(r) {
	if (!(await confirmAction(`Stop ${r.name}?`, `${r.from_label} won't send the rest. What's already sent still arrives. You can reopen it.`, "Stop request"))) return;
	await run(r, "stop", "Stopped");
}
</script>
