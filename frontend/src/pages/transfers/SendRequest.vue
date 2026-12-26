<!-- Send for a request from another branch: quantities and batches (earliest expiry first,
     split over batches when one isn't enough), the logistic area each is taken from (where
     the warehouse has areas: Auto, or one chosen), then send; or make a pick list first (the
     Next step card): while it's open it decides what's sent (picked on it, then Confirm picked
     & send). The stock leaves at once and goes through the receiving branch's transit warehouse. -->
<template>
	<PageTop :menu="false" :desk="r ? `/app/material-request/${encodeURIComponent(r.name)}` : ''" :title="r ? `For ${r.to_label}` : 'Send'" :subtitle="sub" :crumbs="[{ label: 'Transfers', to: '/transfers?tab=sent' }]">
		<template v-if="r && !done && !locked" #actions>
			<SendBar :ok="ok" :busy="busy" :count="sending.length" :issues="issues.length" label="Send" :pickable="r.can_pick" :picking="picking" @go="send" @pick="pickList" />
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<DetailSkeleton v-if="!r && !error" :heading="false" :fields="2" :lines="4" />

		<SentDone v-if="done" :done="done" :to="r?.to_label" />

		<template v-else-if="r">
			<div v-if="r.state === 'Waiting for Approval'" class="mb-3 flex flex-wrap items-center gap-2 rounded-6 border border-outline-amber-2 bg-surface-amber-1 px-3 py-2.5 text-sm text-ink-amber-7">
				<span class="flex-1">{{ r.can_decide ? "Waiting for your approval: approve it to send it." : `Waiting for ${r.from_label}'s manager to approve it; it can't be sent until then.` }}</span>
				<template v-if="r.can_decide">
					<Button variant="subtle" theme="red" size="sm" icon-left="lucide-x" @click="declining = true">Decline</Button>
					<Button variant="solid" size="sm" icon-left="lucide-check" :loading="approving" @click="approve">Approve</Button>
				</template>
			</div>
			<div v-else-if="!r.can_send" class="mb-3 rounded-6 border border-outline-amber-2 bg-surface-amber-1 px-3 py-2.5 text-sm text-ink-amber-7">
				Only {{ r.from_label }}'s staff send this request.
			</div>
			<p class="mb-3 text-sm text-ink-gray-6">
				{{ r.from_label }} → {{ r.to_label }}<span v-if="r.needed_by"> · needed by {{ date(r.needed_by) }}</span> · asked by {{ r.asked_by }}.
				<span v-if="r.through_transit">It goes into {{ r.to_label }}'s transit until they receive it.</span>
			</p>
			<TransferNext kind="request" :name="name" :rider="rider" :disabled="!ok || picking" :reload="nk" class="mb-3" @send="send" @make-pick="pickList" @sent="sentPicked" @changed="load" />

			<div v-if="!locked" class="grid items-start gap-2 @3xl:grid-cols-2">
				<article v-for="row in rows" :key="row.key" class="rounded-6 border bg-surface-base p-3" :class="problem(row) ? 'border-outline-red-3' : 'border-outline-gray-1'">
					<div class="flex items-start gap-3">
						<div class="min-w-0 flex-1">
							<div class="text-sm font-medium text-ink-gray-9">{{ row.item_name }}</div>
							<div class="text-xs text-ink-gray-5">
								{{ row.item_code }} · {{ qty(row.left) }} {{ row.uom }} to send of {{ qty(row.asked) }} · {{ qty(row.in_stock) }} in stock
							</div>
						</div>
						<QtyStepper v-model="row.qty" :label="`Quantity of ${row.item_name}`" />
						<!-- an added batch line set to nothing: its batch row is hidden, so remove it here -->
						<button v-if="!row.first && !(row.qty > 0)" class="size-10 shrink-0 grid place-items-center rounded-4 text-ink-gray-5 hover:bg-surface-gray-2 hover:text-ink-red-7" :aria-label="`Remove this line of ${row.item_name}`" title="Remove" @click="remove(row)">
							<span class="lucide-trash-2 size-4" />
						</button>
					</div>
					<div v-if="row.has_batch_no && row.qty > 0" class="mt-2 flex items-center gap-2">
						<BatchSelect v-model="row.batch_no" :batches="row.batches" :label="`Batch of ${row.item_name}`" :invalid="!row.batch_no" class="flex-1" />
						<button v-if="row.first" class="shrink-0 text-xs font-medium text-ink-gray-6 hover:text-ink-gray-9" @click="split(row)">+ Batch</button>
						<button v-else class="shrink-0 text-xs font-medium text-ink-gray-6 hover:text-ink-red-7" @click="remove(row)">Remove</button>
					</div>
					<div v-if="row.areas && row.qty > 0" class="mt-2 flex items-center gap-2">
						<span class="lucide-map-pin size-4 shrink-0 text-ink-gray-5" />
						<Choice v-model="row.area" :options="areaOptions(row)" :label="`Area of ${row.item_name}`" height="8" class="flex-1" />
					</div>
					<div v-if="problem(row)" class="mt-1.5 text-xs text-ink-red-7">{{ problem(row) }}</div>
				</article>
			</div>

			<p v-if="locked" class="rounded-6 border border-outline-gray-1 bg-surface-gray-1 px-3 py-2.5 text-sm text-ink-gray-6">The lines are on pick list {{ r.pick_list }}: record there what was found on the shelves. To change them here, discard the pick list.</p>
			<Checkbox v-if="r.rider && r.through_transit" v-model="rider" size="md" class="mt-3" label="A rider takes it (makes a delivery)" />
			<div v-if="r.can_decide && r.state === 'To Send'" class="mt-4 text-sm text-ink-gray-7">
				Can't send it? <button class="font-medium text-ink-red-7 underline" @click="declining = true">Decline {{ r.lines.length < r.asked_lines ? "the rest" : "it" }}</button>
				<span class="text-ink-gray-5">, with a reason {{ r.to_label }} sees.</span>
			</div>
			<div class="mt-4 flex flex-wrap gap-x-5 gap-y-1 text-sm">
				<a :href="`/app/material-request/${encodeURIComponent(r.name)}`" class="text-ink-gray-6 hover:text-ink-gray-9">Open {{ r.name }} in the desk →</a>
			</div>
		</template>
	</div>
	<ReasonDialog
		v-model:open="declining"
		:title="`Decline ${name}`"
		:text="`${r?.to_label} sees why. Nothing more is sent for it; you can still approve it later.`"
		action="Decline"
		icon="lucide-x"
		method="rx_setup.ui_api.transfer_requests.decline"
		:args="{ name }"
		@done="decided('declined')"
	/>
	<ActionBar v-if="r && !done && !locked"><SendBar :ok="ok" :busy="busy" :count="sending.length" :issues="issues.length" label="Send" wide :pickable="r.can_pick" :picking="picking" @go="send" @pick="pickList" /></ActionBar>
</template>

<script setup>
import DetailSkeleton from "@/components/skeletons/DetailSkeleton.vue";
import { computed, onMounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Button, Checkbox, toast } from "frappe-ui";
import ReasonDialog from "@/components/ReasonDialog.vue";
import ActionBar from "@/components/ActionBar.vue";
import BatchSelect from "@/components/BatchSelect.vue";
import Choice from "@/components/Choice.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import QtyStepper from "@/components/QtyStepper.vue";
import { api, errorText } from "@/api";
import { refreshCounts } from "@/boot";
import { date, qty } from "@/format";
import { useLeaveGuard } from "@/leave";
import { fefo } from "./fefo";
import { AUTO, areaOf, areaOptions, areaProblem } from "./areas.js";
import SendBar from "./SendBar.vue";
import SentDone from "./SentDone.vue";
import TransferNext from "./TransferNext.vue";

const route = useRoute();
const name = decodeURIComponent(route.params.name);
const r = ref(null);
const rows = ref([]);
const rider = ref(false);
const busy = ref(false);
const error = ref("");
const done = ref(null);
let seq = 0;
let initial = "";

const sub = computed(() => (r.value ? `${name} · from ${r.value.from_label}` : name));

async function load() {
	try {
		r.value = await api("rx_ui.api.transfers.request", { name });
		rows.value = r.value.lines.flatMap(start);
		initial = snap();
		nk.value++;
	} catch (e) {
		error.value = errorText(e);
	}
}
onMounted(load);

// approve or decline (the sending branch's manager): rx_setup.transfer_requests
const router = useRouter();
const declining = ref(false);
const approving = ref(false);
async function approve() {
	approving.value = true;
	error.value = "";
	try {
		await api("rx_setup.ui_api.transfer_requests.approve", { name });
		toast.success(`${name} approved`);
		refreshCounts();
		await load();
	} catch (e) {
		error.value = errorText(e);
	} finally {
		approving.value = false;
	}
}
function decided(what) {
	toast.success(`${name} ${what}`);
	refreshCounts();
	initial = snap();
	router.push("/transfers?tab=to_send");
}

// each request line starts at what's left (or what's in stock), over batches earliest expiry first
function start(l) {
	const want = Math.min(l.left, Math.max(0, l.in_stock));
	if (!l.has_batch_no) return [{ ...l, key: ++seq, qty: want, batch_no: null, area: AUTO, first: true }];
	const { parts } = fefo(want, l.batches);
	if (!parts.length) return [{ ...l, key: ++seq, qty: 0, batch_no: null, area: AUTO, first: true }];
	return parts.map((p, i) => ({ ...l, key: ++seq, qty: p.qty, batch_no: p.batch_no, area: AUTO, first: i === 0 }));
}

function split(row) {
	const sent = rows.value.filter((x) => x.mr_item === row.mr_item).reduce((a, x) => a + (Number(x.qty) || 0), 0);
	const used = new Set(rows.value.filter((x) => x.mr_item === row.mr_item).map((x) => x.batch_no));
	const next = row.batches.find((b) => !used.has(b.batch_no));
	const i = rows.value.indexOf(row);
	rows.value.splice(i + 1, 0, { ...row, key: ++seq, qty: Math.max(0, row.left - sent), batch_no: next?.batch_no || null, area: AUTO, first: false });
}

function remove(row) {
	rows.value.splice(rows.value.indexOf(row), 1);
}

const sending = computed(() => rows.value.filter((x) => Number(x.qty) > 0));

function problem(row) {
	const q = Number(row.qty) || 0;
	if (!q) return "";
	if (row.has_batch_no && !row.batch_no) return "Choose the batch";
	const line = rows.value.filter((x) => x.mr_item === row.mr_item).reduce((a, x) => a + (Number(x.qty) || 0), 0);
	if (line > row.left + 1e-9) return `Only ${qty(row.left)} left to send`;
	if (row.has_batch_no) {
		const b = row.batches.find((x) => x.batch_no === row.batch_no);
		const onBatch = rows.value.filter((x) => x.batch_no === row.batch_no && x.item_code === row.item_code).reduce((a, x) => a + (Number(x.qty) || 0), 0);
		if (b && onBatch > b.qty + 1e-9) return `Only ${qty(b.qty)} in batch ${b.batch_no}`;
	} else if (line > row.in_stock + 1e-9) return `Only ${qty(row.in_stock)} in stock`;
	return areaProblem(row, rows.value);
}

const issues = computed(() => rows.value.map(problem).filter(Boolean));
const ok = computed(() => !!r.value?.can_send && sending.value.length > 0 && !issues.value.length && !busy.value);

async function send() {
	if (!ok.value) return;
	busy.value = true;
	error.value = "";
	try {
		done.value = await api("rx_ui.api.transfers.send", {
			name,
			lines: payload(),
			rider: rider.value ? 1 : 0,
		});
		toast.success(`${done.value.name} sent`);
		refreshCounts();
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}

const payload = () => sending.value.map((x) => ({ mr_item: x.mr_item, qty: Number(x.qty), batch_no: x.batch_no, area: areaOf(x) }));

// a pick list of what's on screen (an ERPNext Pick List): while it's open it decides what's
// sent, so the lines here give way to it (the Next step card: record, print, confirm & send)
const picking = ref(false);
const nk = ref(0); // bumps the Next step card
const locked = computed(() => !!r.value?.pick_list);
async function pickList() {
	if (!ok.value) return;
	picking.value = true;
	error.value = "";
	try {
		const pick = await api("rx_ui.api.transfers.pick_list", { name, lines: payload() });
		toast.success(`Pick list ${pick} made`);
		refreshCounts();
		await load();
	} catch (e) {
		error.value = errorText(e);
	} finally {
		picking.value = false;
	}
}
function sentPicked(got) {
	done.value = got;
	toast.success(`${got.name} sent`);
}

// anything changed from what the screen proposed counts as unsaved
const snap = () => JSON.stringify(rows.value.map((x) => [x.mr_item, Number(x.qty), x.batch_no, x.area]));
useLeaveGuard(() => !done.value && !locked.value && !!initial && snap() !== initial);
</script>
