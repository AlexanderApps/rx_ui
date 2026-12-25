<!-- A transfer: where it stands (TransferSteps) and what was sent. On its way: what arrived in
     good condition, what's damaged (to the branch's Expired-Damaged), the rest stays on its
     way; a manager can mark the rest lost. A straight move (Moved) is only to look at. -->
<template>
	<PageTop :desk="a?.desk_url || ''" :title="title" :subtitle="sub" :crumbs="[{ label: 'Transfers', to: listUrl }]">
		<template v-if="a" #actions>
			<a v-if="printable" :href="transferNote(a.name)" target="_blank"><Button :variant="receiving ? 'ghost' : 'subtle'" size="sm" icon-left="lucide-printer">Transfer note</Button></a>
			<template v-if="receiving">
			<div class="text-right text-sm">
				<div class="font-medium text-ink-gray-9">{{ totals.received }} in · {{ totals.damaged }} damaged · {{ totals.missing }} missing</div>
				<div class="text-xs" :class="issues.length ? 'text-ink-red-7' : 'text-ink-gray-5'">{{ issues.length ? `${issues.length} to fix` : "missing stays on its way" }}</div>
			</div>
			<Button variant="solid" size="sm" icon-left="lucide-package-check" :loading="busy" :disabled="!ok" @click="receive">Receive</Button>
			</template>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<DetailSkeleton v-if="!a && !error" :heading="false" :fields="2" :lines="4" />

		<section v-if="finished" class="mx-auto max-w-md pt-6 text-center">
			<div class="mx-auto mb-4 size-14 grid place-items-center rounded-full bg-surface-green-2">
				<span class="lucide-package-check size-6 text-ink-green-7" />
			</div>
			<h2 class="text-lg font-semibold text-ink-gray-9">{{ finished.title }}</h2>
			<p class="mt-1 text-sm text-ink-gray-6">{{ finished.text }}</p>
			<div class="mt-6 flex flex-col gap-2">
				<RouterLink :to="listUrl"><Button variant="solid" size="md" class="w-full" icon-left="lucide-arrow-left">Back to transfers</Button></RouterLink>
				<RouterLink v-if="finished.entry" :to="`/doc/stock-entry/${encodeURIComponent(finished.entry)}`" class="inline-flex items-center justify-center gap-1.5 py-2 text-sm text-ink-gray-6 hover:text-ink-gray-9"><span class="lucide-file-text size-4" />View {{ finished.entry }}</RouterLink>
			</div>
		</section>

		<template v-else-if="a">
			<p class="mb-3 text-sm text-ink-gray-6">
				{{ a.from_label }} → {{ a.to_label }}<template v-if="!a.transit"> · straight in, nothing to receive</template>
				<span v-if="a.delivery"> · delivery {{ a.delivery.name }}</span>
			</p>
			<TransferSteps :status="a.status" />
			<div v-if="!a.can_receive && a.lines.length" class="mb-3 rounded-6 border border-outline-amber-2 bg-surface-amber-1 px-3 py-2.5 text-sm text-ink-amber-7">
				{{ a.to_label }}'s staff receive this transfer. You can see what's on its way.
			</div>
			<div v-if="a.received_before.length" class="mb-3 rounded-6 border border-outline-gray-1 bg-surface-base px-3 py-2.5 text-sm">
				<div class="mb-1 text-xs font-medium text-ink-gray-5">Received before</div>
				<div v-for="n in a.received_before" :key="n.name" class="text-ink-gray-7">
					{{ date(n.on) }} · {{ n.name }}<span v-if="n.note" class="whitespace-pre-line text-ink-gray-5"> · {{ n.note }}</span>
				</div>
			</div>
			<!-- nothing to receive (received, refused, recalled, moved straight in): what was sent -->
			<section v-if="!a.lines.length" class="overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<div class="bg-surface-gray-1 px-4 py-2 text-xs font-medium text-ink-gray-5">{{ a.transit ? "What was sent" : "What moved" }}</div>
				<ul class="divide-y divide-outline-gray-1">
					<li v-for="(l, i) in a.sent" :key="i" class="flex items-center justify-between gap-3 px-4 py-2.5 text-sm">
						<div class="min-w-0">
							<div class="truncate font-medium text-ink-gray-9">{{ l.item_name }}</div>
							<div class="truncate text-xs text-ink-gray-5">{{ l.item_code }}<span v-if="l.batch_no"> · batch {{ l.batch_no }}</span></div>
						</div>
						<span class="shrink-0 tabular-nums text-ink-gray-7">{{ qty(l.qty) }} {{ l.uom }}</span>
					</li>
				</ul>
			</section>

			<div class="grid items-start gap-2 @3xl:grid-cols-2">
				<article v-for="row in rows" :key="row.ste_detail" class="rounded-6 border bg-surface-base p-3" :class="problem(row) ? 'border-outline-red-3' : 'border-outline-gray-1'">
					<div class="text-sm font-medium text-ink-gray-9">{{ row.item_name }}</div>
					<div class="text-xs text-ink-gray-5">{{ row.item_code }}<span v-if="row.batch_no"> · batch {{ row.batch_no }}</span> · {{ qty(row.remaining) }} {{ row.uom }} on its way</div>
					<div v-if="a.can_receive" class="mt-2 grid grid-cols-2 gap-3">
						<div>
							<div class="mb-1 text-xs text-ink-gray-6">Arrived fine</div>
							<QtyStepper v-model="row.received" :max="row.remaining" :label="`Arrived fine: ${row.item_name}`" />
						</div>
						<div>
							<div class="mb-1 text-xs text-ink-gray-6">Damaged</div>
							<QtyStepper v-model="row.damaged" :max="row.remaining" :label="`Damaged: ${row.item_name}`" />
						</div>
					</div>
					<div v-if="problem(row)" class="mt-1.5 text-xs text-ink-red-7">{{ problem(row) }}</div>
					<div v-else-if="a.can_receive && missing(row) > 0" class="mt-1.5 text-xs text-ink-amber-7">{{ qty(missing(row)) }} missing: stays on its way</div>
				</article>
			</div>

			<div v-if="a.can_write_off && a.lines.length" class="mt-4 rounded-6 border border-outline-gray-1 bg-surface-base px-3 py-2.5 text-sm text-ink-gray-7">
				Never coming? <button class="font-medium text-ink-red-7 underline" :disabled="busy" @click="writeOff">Mark what's still on its way lost</button>
				<span class="text-ink-gray-5"> (to {{ a.to_label }}'s Expired-Damaged, for writing off)</span>
			</div>
			<div v-if="a.can_refuse" class="mt-4 rounded-6 border border-outline-gray-1 bg-surface-base px-3 py-2.5 text-sm text-ink-gray-7">
				Don't want it? <button class="font-medium text-ink-red-7 underline" :disabled="busy" @click="back = 'refuse'">Refuse it and send it all back</button>
				<span class="text-ink-gray-5"> to {{ a.from_label }}</span>
			</div>
			<div v-if="a.can_recall" class="mt-4 rounded-6 border border-outline-gray-1 bg-surface-base px-3 py-2.5 text-sm text-ink-gray-7">
				Sent by mistake? <button class="font-medium text-ink-red-7 underline" :disabled="busy" @click="back = 'recall'">Recall it</button>
				<span class="text-ink-gray-5"> before {{ a.to_label }} receives it: the stock comes back to you{{ a.delivery ? " and the delivery is cancelled" : "" }}.</span>
			</div>
			<div v-else-if="a.recall_why && a.lines.length" class="mt-4 text-sm text-ink-gray-5">Can't recall it: {{ a.recall_why }}</div>
			<a :href="a.desk_url" class="mt-4 block text-sm text-ink-gray-6 hover:text-ink-gray-9">Open {{ a.name }} in the desk →</a>
		</template>
	</div>
	<ActionBar v-if="a?.lines.length && a.can_receive && !finished">
		<div class="flex items-center gap-3">
			<div class="min-w-0 flex-1 text-sm">
				<div class="font-medium text-ink-gray-9">{{ totals.received }} in · {{ totals.damaged }} damaged · {{ totals.missing }} missing</div>
				<div v-if="issues.length" class="text-xs text-ink-red-7">{{ issues.length }} to fix</div>
			</div>
			<Button variant="solid" size="md" icon-left="lucide-package-check" :loading="busy" :disabled="!ok" @click="receive">Receive</Button>
		</div>
	</ActionBar>
	<ReasonDialog
		:open="!!back"
		:title="back === 'refuse' ? `Refuse ${name}` : `Recall ${name}`"
		:text="back === 'refuse' ? `Everything still on its way goes back to ${a?.from_label}'s stock, and they see why.` : `It comes back to your stock, and ${a?.to_label} is told it isn't coming. A request it was sent for is open to send again.`"
		:action="back === 'refuse' ? 'Refuse and send back' : 'Recall'"
		icon="lucide-undo-2"
		:required="back === 'refuse'"
		:method="`rx_setup.ui_api.transfer_requests.${back || 'recall'}`"
		:args="{ outgoing: name }"
		@update:open="(v) => !v && (back = '')"
		@done="sentBack"
	/>
</template>

<script setup>
import DetailSkeleton from "@/components/skeletons/DetailSkeleton.vue";
import { computed, onMounted, ref } from "vue";
import { useRoute } from "vue-router";
import { Button, toast } from "frappe-ui";
import ActionBar from "@/components/ActionBar.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import QtyStepper from "@/components/QtyStepper.vue";
import ReasonDialog from "@/components/ReasonDialog.vue";
import TransferSteps from "./TransferSteps.vue";
import { transferNote } from "./prints.js";
import { api, errorText } from "@/api";
import { refreshCounts } from "@/boot";
import { date, qty } from "@/format";
import { confirmAction, useLeaveGuard } from "@/leave";

const route = useRoute();
const name = decodeURIComponent(route.params.name);
const a = ref(null);
const rows = ref([]);
const busy = ref(false);
const error = ref("");
const finished = ref(null);

const sub = computed(() => (a.value ? `${name} · to ${a.value.to_label}` : name));
const receiving = computed(() => !!(a.value?.lines.length && a.value.can_receive && !finished.value));
// the desk doesn't print a cancelled (recalled) entry
const printable = computed(() => a.value && !["Recalled", "Cancelled", "Draft"].includes(a.value.status?.state));
const title = computed(() => (!a.value ? "Transfer" : a.value.transit ? `From ${a.value.from_label}` : `Moved to ${a.value.to_label}`));
// back to the tab it was opened from (Sent or Arriving)
const listUrl = `/transfers?tab=${route.query.from === "sent" ? "sent" : "arriving"}`;

async function load() {
	try {
		a.value = await api("rx_ui.api.transfers.arrival", { name });
		// everything arrived fine, unless the person says otherwise
		rows.value = a.value.lines.map((l) => ({ ...l, received: l.remaining, damaged: 0 }));
	} catch (e) {
		error.value = errorText(e);
	}
}
onMounted(load);

const missing = (row) => Math.max(0, row.remaining - (Number(row.received) || 0) - (Number(row.damaged) || 0));
function problem(row) {
	if ((Number(row.received) || 0) + (Number(row.damaged) || 0) > row.remaining + 1e-9) return `Only ${qty(row.remaining)} on its way`;
	if ((Number(row.damaged) || 0) > 0 && !a.value?.damaged_warehouse) return `${a.value?.to_label} has no Expired-Damaged warehouse`;
	return "";
}
const issues = computed(() => rows.value.map(problem).filter(Boolean));
const totals = computed(() => ({
	received: qty(rows.value.reduce((s, r) => s + (Number(r.received) || 0), 0)),
	damaged: qty(rows.value.reduce((s, r) => s + (Number(r.damaged) || 0), 0)),
	missing: qty(rows.value.reduce((s, r) => s + missing(r), 0)),
}));
const ok = computed(() => !!a.value?.can_receive && !issues.value.length && !busy.value);

async function receive() {
	if (!ok.value) return;
	const nothing = rows.value.every((r) => !(Number(r.received) || 0) && !(Number(r.damaged) || 0));
	if (nothing && !(await confirmAction("Nothing arrived?", "Nothing moves; both branches are told it hasn't arrived.", "Nothing arrived", "gray"))) return;
	busy.value = true;
	error.value = "";
	try {
		const res = await api("rx_ui.api.transfers.receive", {
			name,
			lines: rows.value.map((r) => ({ ste_detail: r.ste_detail, received: Number(r.received) || 0, damaged: Number(r.damaged) || 0 })),
		});
		toast.success(res.entry ? `${res.entry} received` : "Noted: nothing arrived");
		refreshCounts();
		finished.value = {
			title: res.still_on_the_way ? "Received in part" : "Received",
			text: res.still_on_the_way ? `${res.still_on_the_way} line(s) still on their way: receive them when they arrive.` : "Everything is in.",
			entry: res.entry,
		};
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}

// recall (the sender) or refuse (the receiver): rx_setup.transfer_requests
const back = ref("");
function sentBack(res) {
	const refused = back.value === "refuse";
	back.value = "";
	refreshCounts();
	toast.success(refused ? `${name} refused: on its way back` : `${name} recalled`);
	finished.value = refused
		? { title: "Refused and sent back", text: `It's back in ${a.value.from_label}'s stock, and they've been told why.`, entry: res }
		: { title: "Recalled", text: `The stock is back with you. ${a.value.to_label} has been told it isn't coming.`, entry: null };
}

async function writeOff() {
	if (!(await confirmAction("Mark it lost?", "What's still on its way goes to the branch's Expired-Damaged warehouse, to be written off.", "Mark lost"))) return;
	busy.value = true;
	error.value = "";
	try {
		const res = await api("rx_ui.api.transfers.write_off", { name });
		toast.success(`${res.entry}: marked lost`);
		refreshCounts();
		finished.value = { title: "Marked lost", text: "It's in the Expired-Damaged warehouse for writing off.", entry: res.entry };
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}

// changing a quantity counts as something to lose
const dirty = () => !finished.value && rows.value.some((r) => Number(r.received) !== r.remaining || Number(r.damaged) !== 0);
useLeaveGuard(dirty);
</script>
