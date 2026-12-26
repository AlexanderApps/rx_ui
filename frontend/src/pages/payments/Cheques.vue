<!-- Cheques: customers' cheques from receipt to the bank (rx_ui.api.cheques on
     rx_setup.cheques). In hand: tick and Deposit (one transfer each, the slip as reference);
     post-dated ones wait for their date. Deposited: Cleared when the bank shows it. Bounced
     (in hand or deposited, not cleared): the receipt and deposit are cancelled and the
     invoices owed again. Cheques are taken in Receive payment. -->
<template>
	<PageTop desk="/app/payment-entry?mode_of_payment=Cheque" title="Cheques" subtitle="Customers' cheques, from receipt to the bank">
		<template #mobile>
			<RouterLink to="/pay-in"><Button variant="ghost" size="md" icon="lucide-hand-coins" label="Receive a cheque" /></RouterLink>
		</template>
		<template #actions>
			<RouterLink to="/pay-in"><Button variant="subtle" size="sm" icon-left="lucide-hand-coins">Receive a cheque</Button></RouterLink>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<ListSkeleton v-if="!d && !error" class="mt-2" end="amount" />
		<template v-else-if="d">
			<StickyBar class="mb-3">
			<div class="flex flex-wrap items-center gap-2">
				<PageTabs v-model="tab" :tabs="TABS.map((t) => ({ k: t, l: t, n: d.counts[t] }))" label="Cheques" :sticky="false" class="!mb-0 min-w-0 flex-1" />
				<Choice v-if="d.branches.length > 1" v-model="branch" :options="[{ value: '', label: 'All my branches' }, ...d.branches]" label="Branch" height="8" class="w-44" />
			</div>
			</StickyBar>

			<div :class="{ 'opacity-60': loading }">
				<EmptyState v-if="!d.rows.length" icon="lucide-banknote">{{ EMPTY[tab] }}</EmptyState>
				<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
					<li v-for="r in d.rows" :key="r.name" class="flex items-center gap-3 px-4 py-3" :class="r.status === 'Bounced' ? 'rx-edge-red' : r.status === 'In hand' && !(r.due_in > 0) ? 'rx-edge-amber' : ''">
						<Checkbox v-if="tab === 'In hand'" :model-value="picked.has(r.name)" size="md" :disabled="r.due_in > 0" :aria-label="`Deposit cheque ${r.cheque_no}`" @update:model-value="toggle(r.name)" />
						<div class="min-w-0 flex-1">
							<div class="flex flex-wrap items-center gap-2">
								<span class="truncate text-sm font-medium text-ink-gray-9">{{ r.party_name }}</span>
								<Badge v-if="r.due_in > 0" theme="amber" :label="`Dated ${date(r.cheque_date)}`" />
							</div>
							<div class="truncate text-xs text-ink-gray-5">
								Cheque {{ r.cheque_no }}<span v-if="r.cheque_date && !(r.due_in > 0)"> · dated {{ date(r.cheque_date) }}</span> · received {{ date(r.received_on) }}<span v-if="r.branch && !branch"> · {{ r.branch }}</span>
								<template v-if="r.deposit"> · banked {{ date(r.deposited_on) }} in {{ r.bank_label }}, slip {{ r.slip }}</template>
								<template v-if="r.cleared_on"> · cleared {{ date(r.cleared_on) }}</template>
								<template v-if="r.status === 'Bounced'"> · {{ r.bounce_reason }}</template>
							</div>
						</div>
						<div class="shrink-0 text-end text-sm tabular-nums" :class="r.status === 'Bounced' ? 'text-ink-gray-5 line-through' : 'text-ink-gray-9'">{{ money(r.amount, d.currency) }}</div>
						<div class="flex shrink-0 items-center gap-1">
							<Button v-if="r.status === 'Deposited'" variant="subtle" size="sm" @click="doClear(r)">Mark cleared</Button>
							<Button v-if="d.can_cancel && (r.status === 'In hand' || r.status === 'Deposited')" variant="ghost" size="sm" @click="openBounce(r)">Mark bounced</Button>
							<RouterLink :to="`/doc/payment-entry/${encodeURIComponent(r.name)}`" class="p-1 text-ink-gray-5 hover:text-ink-gray-8" :aria-label="`Open ${r.name}`"><span class="lucide-chevron-right size-4" /></RouterLink>
						</div>
					</li>
				</ul>
			</div>

			<!-- deposit the ticked cheques -->
			<div v-if="tab === 'In hand' && picked.size" class="sticky bottom-0 mt-3 flex flex-wrap items-center justify-end gap-2 rounded-6 border border-outline-gray-1 bg-surface-base p-2 shadow-sm">
				<span class="flex-1 px-1 text-sm text-ink-gray-7">{{ picked.size }} {{ picked.size === 1 ? "cheque" : "cheques" }}, {{ money(pickedTotal, d.currency) }}</span>
				<Button variant="ghost" size="md" @click="picked = new Set()">Clear</Button>
				<Button variant="solid" size="md" icon-left="lucide-landmark" @click="openDeposit">Deposit</Button>
			</div>
		</template>
	</div>

	<Dialog v-model:open="depositing" title="Deposit cheques" size="sm">
		<div class="space-y-3">
			<p class="text-sm text-ink-gray-6">{{ picked.size }} {{ picked.size === 1 ? "cheque" : "cheques" }}, {{ money(pickedTotal, d?.currency) }}.</p>
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Into</span>
				<Choice v-model="dep.bank" :options="bankOptions" label="Bank account" placeholder="Choose the bank account" />
				<span v-if="!bankOptions.length" class="mt-1 block text-xs text-ink-amber-7">No bank account yet: add one under Payment methods.</span>
			</label>
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Deposit slip number</span>
				<input v-model="dep.slip" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" />
			</label>
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Deposited on</span>
				<DateField v-model="dep.date" height="9" placeholder="Today" />
			</label>
			<ErrorNote v-if="dialogError" :text="dialogError" />
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="depositing = false">Cancel</Button>
				<Button variant="solid" icon-left="lucide-check" :loading="busy" :disabled="!dep.bank || !dep.slip.trim()" @click="doDeposit">Deposit</Button>
			</div>
		</template>
	</Dialog>

	<Dialog v-model:open="bouncing" title="Cheque bounced" size="sm">
		<div v-if="target" class="space-y-3">
			<p class="text-sm text-ink-gray-6">
				Cheque {{ target.cheque_no }} from {{ target.party_name }}, {{ money(target.amount, d?.currency) }}. Its receipt{{ target.deposit ? " and deposit are" : " is" }} cancelled and what it paid is owed again.
			</p>
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Why</span>
				<input v-model="reason" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="e.g. insufficient funds, signature differs" />
			</label>
			<ErrorNote v-if="dialogError" :text="dialogError" />
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="bouncing = false">Cancel</Button>
				<Button variant="solid" theme="red" icon-left="lucide-undo-2" :loading="busy" :disabled="!reason.trim()" @click="doBounce">Record bounce</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import EmptyState from "@/components/EmptyState.vue";
import StickyBar from "@/components/StickyBar.vue";
import { computed, onMounted, reactive, ref, watch } from "vue";
import { Badge, Button, Checkbox, Dialog, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import DateField from "@/components/DateField.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTabs from "@/components/PageTabs.vue";
import PageTop from "@/components/PageTop.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { api, errorText } from "@/api";
import { date, money } from "@/format";

const TABS = ["In hand", "Deposited", "Cleared", "Bounced"];
const EMPTY = {
	"In hand": "No cheques waiting to be banked.",
	Deposited: "No cheques waiting to clear.",
	Cleared: "No cleared cheques yet.",
	Bounced: "No bounced cheques.",
};
const d = ref(null);
const tab = ref("In hand");
const branch = ref("");
const error = ref("");
const loading = ref(false);
const busy = ref(false);
const picked = ref(new Set());
const depositing = ref(false);
const bouncing = ref(false);
const dialogError = ref("");
const target = ref(null);
const reason = ref("");
const dep = reactive({ bank: null, slip: "", date: "" });

async function load() {
	loading.value = true;
	error.value = "";
	try {
		d.value = await api("rx_ui.api.cheques.overview", { status: tab.value, branch: branch.value || null });
		const here = new Set(d.value.rows.map((r) => r.name));
		picked.value = new Set([...picked.value].filter((n) => here.has(n)));
	} catch (e) {
		error.value = errorText(e);
	} finally {
		loading.value = false;
	}
}
onMounted(load);
watch([tab, branch], () => {
	picked.value = new Set();
	load();
});

function toggle(n) {
	const s = new Set(picked.value);
	s.has(n) ? s.delete(n) : s.add(n);
	picked.value = s;
}
const pickedRows = computed(() => (d.value?.rows || []).filter((r) => picked.value.has(r.name)));
const pickedTotal = computed(() => pickedRows.value.reduce((t, r) => t + r.amount, 0));
const bankOptions = computed(() => Object.values(d.value?.banks || {}).flat().map((b) => ({ value: b.account, label: b.label })));

function openDeposit() {
	Object.assign(dep, { bank: bankOptions.value.length === 1 ? bankOptions.value[0].value : dep.bank, slip: "", date: "" });
	dialogError.value = "";
	depositing.value = true;
}
async function doDeposit() {
	busy.value = true;
	dialogError.value = "";
	try {
		const r = await api("rx_ui.api.cheques.deposit", { cheques: [...picked.value], bank: dep.bank, slip: dep.slip.trim(), posting_date: dep.date || null });
		toast.success(`${r.deposits.length} ${r.deposits.length === 1 ? "cheque" : "cheques"} deposited`);
		depositing.value = false;
		picked.value = new Set();
		await load();
	} catch (e) {
		dialogError.value = errorText(e);
	} finally {
		busy.value = false;
	}
}
async function doClear(r) {
	try {
		await api("rx_ui.api.cheques.clear", { cheque: r.name });
		toast.success(`Cheque ${r.cheque_no} cleared`);
		await load();
	} catch (e) {
		error.value = errorText(e);
	}
}
function openBounce(r) {
	target.value = r;
	reason.value = "";
	dialogError.value = "";
	bouncing.value = true;
}
async function doBounce() {
	busy.value = true;
	dialogError.value = "";
	try {
		await api("rx_ui.api.cheques.bounce", { cheque: target.value.name, reason: reason.value.trim() });
		toast.success(`Cheque ${target.value.cheque_no} recorded as bounced: ${target.value.party_name} owes it again`);
		bouncing.value = false;
		await load();
	} catch (e) {
		dialogError.value = errorText(e);
	} finally {
		busy.value = false;
	}
}
</script>
