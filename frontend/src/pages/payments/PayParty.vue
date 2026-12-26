<!-- Record one payment from a customer / to a supplier: how much, how, and which open
     invoices it settles (all of them, oldest due first, unless some are unticked). What
     doesn't fit stays on the account. -->
<template>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<template v-if="!ctx || !p"><DetailSkeleton v-if="!error" :heading="false" :fields="0" :figures="2" :lines="3" /></template>

		<section v-else-if="done" class="mx-auto max-w-md pt-6 text-center">
			<div class="mx-auto mb-4 size-14 grid place-items-center rounded-full bg-surface-green-2"><span class="lucide-check size-6 text-ink-green-7" /></div>
			<h2 class="text-lg font-semibold text-ink-gray-9">{{ done.submitted ? (kind === "in" ? "Payment received" : "Supplier paid") : "Saved for a manager" }}</h2>
			<p class="mt-1 text-sm text-ink-gray-6">
				{{ done.name }}: {{ money(done.amount, cur) }} {{ kind === "in" ? "from" : "to" }} {{ p.party_name }}.
				<template v-if="done.on_account > 0"> {{ money(done.on_account, cur) }} stays on the account.</template>
			</p>
			<div class="mt-6 flex flex-col gap-2">
				<RouterLink :to="`/${kind === 'in' ? 'pay-in' : 'pay-out'}`"><Button variant="solid" size="md" class="w-full" icon-left="lucide-check">Done</Button></RouterLink>
				<a :href="`/printview?doctype=Payment%20Entry&name=${encodeURIComponent(done.name)}&trigger_print=1`" target="_blank" class="inline-flex items-center justify-center gap-1.5 py-2 text-sm text-ink-gray-6 hover:text-ink-gray-9"><span class="lucide-printer size-4" />Print the {{ kind === "in" ? "receipt" : "payment voucher" }}</a>
				<RouterLink :to="`/doc/payment-entry/${encodeURIComponent(done.name)}`" class="inline-flex items-center justify-center gap-1.5 py-1 text-sm text-ink-gray-6 hover:text-ink-gray-9"><span class="lucide-file-text size-4" />View {{ done.name }}</RouterLink>
			</div>
		</section>

		<template v-else>
			<div class="flex items-start gap-3">
				<div class="min-w-0 flex-1">
					<h2 class="text-lg font-semibold text-ink-gray-9">{{ p.party_name }}</h2>
					<div class="text-sm text-ink-gray-6">
						{{ kind === "in" ? "Owes" : "Owed" }} <span class="font-medium tabular-nums text-ink-gray-9">{{ money(owed, cur) }}</span>
						on {{ p.invoices.length }} {{ p.invoices.length === 1 ? "invoice" : "invoices" }}
					</div>
				</div>
				<RouterLink v-if="kind === 'in'" :to="`/customers/${encodeURIComponent(party)}`" class="shrink-0 text-sm text-ink-gray-6 hover:text-ink-gray-9">Customer card</RouterLink>
			</div>

			<!-- wide: how it's paid on the left, the invoices it settles on the right -->
			<div class="mt-4 grid items-start gap-x-6 gap-y-4 @3xl:grid-cols-[minmax(0,2fr)_minmax(0,3fr)] @3xl:grid-rows-[auto_1fr]">
				<div class="min-w-0 @3xl:col-start-1 @3xl:row-start-1">
					<div class="grid gap-3 sm:grid-cols-2">
						<label class="block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">Amount</span>
							<div class="flex h-10 items-center gap-2 rounded-4 border border-outline-gray-2 bg-surface-base px-3 focus-within:border-outline-gray-4">
								<span class="text-sm text-ink-gray-5">{{ cur }}</span>
								<input ref="amountBox" v-model="amount" type="number" inputmode="decimal" min="0" step="0.01" class="min-w-0 flex-1 border-0 bg-transparent p-0 text-base tabular-nums shadow-none focus:ring-0" aria-label="Amount" />
							</div>
							<button v-if="ticked.length" class="mt-1 text-xs font-medium text-ink-gray-6 hover:text-ink-gray-9" @click="amount = round(tickedTotal)">
								{{ ticked.length === p.invoices.length ? "All of it" : "The ticked ones" }}: {{ money(tickedTotal, cur) }}
							</button>
						</label>
						<label v-if="ctx.branches.length > 1" class="block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">Branch</span>
							<Choice v-model="branch" :options="ctx.branches.map((b) => b.name)" label="Branch" height="10" @change="changeBranch" />
						</label>
					</div>
	
					<div class="mt-3">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">{{ kind === "in" ? "Paid with" : "Paid from" }}</span>
						<div v-if="!ways.length" class="rounded-6 border border-outline-amber-2 bg-surface-amber-1 px-3 py-2.5 text-sm text-ink-amber-7">This branch has no way to pay with an account set up.</div>
						<div v-else class="flex flex-wrap gap-1.5" role="radiogroup" :aria-label="kind === 'in' ? 'Paid with' : 'Paid from'">
							<button
								v-for="m in ways"
								:key="m.mode"
								role="radio"
								:aria-checked="mode === m.mode"
								class="rounded-4 border px-3 py-1.5 text-sm"
								:class="mode === m.mode ? 'border-outline-gray-5 bg-surface-gray-3 text-ink-gray-9' : 'border-outline-gray-2 text-ink-gray-6 hover:text-ink-gray-9'"
								@click="mode = m.mode"
							>{{ m.mode }}</button>
						</div>
					</div>
					<label v-if="way?.needs_ref" class="mt-3 block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">{{ way.cheque ? "Cheque number" : "Transaction reference" }}</span>
						<input v-model="ref_no" class="h-9 w-full rounded-4 border bg-surface-base px-2.5 text-sm" :class="ref_no.trim() ? 'border-outline-gray-2' : 'border-outline-red-3'" :placeholder="way.cheque ? 'As printed on the cheque' : `${mode} reference or cheque number`" />
					</label>
					<!-- a cheque: the date written on it (a post-dated one waits in Cheques in Hand until then) -->
					<label v-if="way?.cheque" class="mt-3 block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Date on the cheque</span>
						<DateField v-model="chequeDate" height="9" placeholder="Today" />
						<span v-if="postDated" class="mt-1 block text-xs text-ink-amber-7">Post-dated: it can be banked from {{ date(chequeDate) }}.</span>
					</label>

				</div>
				<div class="min-w-0 @3xl:col-start-2 @3xl:row-span-2 @3xl:row-start-1">
					<div class="mb-1.5 flex items-center justify-between">
						<h3 class="text-xs font-medium uppercase tracking-wide text-ink-gray-5">Invoices, oldest due first</h3>
						<button v-if="p.invoices.length > 1" class="text-xs font-medium text-ink-gray-7" @click="tickAll(!allTicked)">{{ allTicked ? "Untick all" : "Tick all" }}</button>
					</div>
					<div v-if="!p.invoices.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-6 text-center text-sm text-ink-gray-5">Nothing open: the payment stays on the account.</div>
					<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
						<li v-for="i in p.invoices" :key="i.name">
							<label class="flex cursor-pointer items-center gap-3 px-4 py-2.5" :class="i.days_overdue ? 'rx-edge-red' : ''">
								<Checkbox v-model="i.ticked" size="md" :aria-label="`Pay ${i.name}`" />
								<div class="min-w-0 flex-1">
									<div class="truncate text-sm text-ink-gray-9">{{ i.bill_no ? `${i.bill_no} · ` : "" }}{{ i.name }}</div>
									<div class="truncate text-xs" :class="i.days_overdue ? 'text-ink-red-7' : 'text-ink-gray-5'">
										{{ date(i.posting_date) }}{{ i.days_overdue ? ` · ${i.days_overdue} ${i.days_overdue === 1 ? "day" : "days"} overdue` : i.due_date ? ` · due ${date(i.due_date)}` : "" }}
									</div>
								</div>
								<div class="shrink-0 text-right">
									<div class="text-sm tabular-nums text-ink-gray-9">{{ money(i.outstanding_amount, cur) }}</div>
									<div v-if="share[i.name]" class="text-xs tabular-nums" :class="share[i.name] >= i.outstanding_amount - 0.005 ? 'text-ink-green-7' : 'text-ink-amber-7'">
										{{ share[i.name] >= i.outstanding_amount - 0.005 ? "paid" : `${money(share[i.name], cur)} of it` }}
									</div>
								</div>
							</label>
						</li>
					</ul>
				</div>
				<div class="min-w-0 @3xl:col-start-1 @3xl:row-start-2">
					<label class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Note</span>
						<input v-model="note" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="Optional" />
					</label>
					<a :href="deskNew" class="mt-4 block text-sm text-ink-gray-6 hover:text-ink-gray-9">Deductions, another currency or writing off a balance: in the desk →</a>
	
					<div v-if="!isMobile" class="mt-5 flex items-center justify-end gap-3 border-t border-outline-gray-1 pt-4">
						<div class="text-right text-sm">
							<div class="font-medium tabular-nums text-ink-gray-9">{{ money(num, cur) }}</div>
							<div class="text-xs" :class="hint.warn ? 'text-ink-amber-7' : 'text-ink-gray-5'">{{ hint.text }}</div>
						</div>
						<Button variant="solid" size="md" :icon-left="kind === 'in' ? 'lucide-hand-coins' : 'lucide-banknote'" :loading="busy" :disabled="!ok" @click="go">{{ kind === "in" ? "Receive" : "Pay" }}</Button>
					</div>
				</div>
			</div>
		</template>
	</div>
	<ActionBar v-if="ctx && p && !done">
		<div class="flex items-center gap-3">
			<div class="min-w-0 flex-1 text-sm">
				<div class="font-medium tabular-nums text-ink-gray-9">{{ money(num, cur) }}{{ mode ? ` · ${mode}` : "" }}</div>
				<div class="truncate text-xs" :class="hint.warn ? 'text-ink-amber-7' : 'text-ink-gray-5'">{{ hint.text }}</div>
			</div>
			<Button variant="solid" size="md" :icon-left="kind === 'in' ? 'lucide-hand-coins' : 'lucide-banknote'" :loading="busy" :disabled="!ok" @click="go">{{ kind === "in" ? "Receive" : "Pay" }}</Button>
		</div>
	</ActionBar>
</template>

<script setup>
import Choice from "@/components/Choice.vue";
import DateField from "@/components/DateField.vue";
import DetailSkeleton from "@/components/skeletons/DetailSkeleton.vue";
import { computed, onMounted, ref } from "vue";
import { Button, Checkbox, toast } from "frappe-ui";
import ActionBar from "@/components/ActionBar.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import { api, errorText } from "@/api";
import { date, money } from "@/format";
import { confirmAction, useLeaveGuard } from "@/leave";
import { isMobile } from "@/screen";

const props = defineProps({ kind: String, party: String });
const emit = defineEmits(["paid"]);
const M = "rx_ui.api.payments.";
const ctx = ref(null);
const p = ref(null);
const branch = ref(null);
const mode = ref(null);
const amount = ref("");
const ref_no = ref("");
const note = ref("");
const busy = ref(false);
const error = ref("");
const done = ref(null);
const amountBox = ref(null);

const round = (v) => Math.round(v * 100) / 100;
const b = computed(() => ctx.value?.branches.find((x) => x.name === branch.value));
// a customer's cheque is a way to receive, not to pay a supplier
const ways = computed(() => (b.value?.modes || []).filter((m) => props.kind === "in" || !m.cheque));
const chequeDate = ref("");
const postDated = computed(() => !!way.value?.cheque && !!chequeDate.value && chequeDate.value > new Date().toISOString().slice(0, 10));
const way = computed(() => ways.value.find((m) => m.mode === mode.value));
const cur = computed(() => b.value?.currency);
const owed = computed(() => (p.value?.invoices || []).reduce((t, i) => t + i.outstanding_amount, 0));
const ticked = computed(() => (p.value?.invoices || []).filter((i) => i.ticked));
const tickedTotal = computed(() => ticked.value.reduce((t, i) => t + i.outstanding_amount, 0));
const allTicked = computed(() => p.value?.invoices.length && p.value.invoices.every((i) => i.ticked));
const tickAll = (v) => p.value.invoices.forEach((i) => (i.ticked = v));
const num = computed(() => round(Number(amount.value) || 0));

// how the amount spreads over the ticked invoices, oldest due first (as the server does)
const share = computed(() => {
	const out = {};
	let left = num.value;
	for (const i of ticked.value) {
		if (left <= 0) break;
		const a = round(Math.min(left, i.outstanding_amount));
		out[i.name] = a;
		left = round(left - a);
	}
	return out;
});
const onAccount = computed(() => round(num.value - Object.values(share.value).reduce((t, a) => t + a, 0)));

const hint = computed(() => {
	if (!num.value) return { text: "Enter the amount" };
	if (!mode.value) return { text: "Choose how it's paid" };
	if (way.value?.needs_ref && !ref_no.value.trim()) return { text: "Add the transaction reference", warn: true };
	const n = Object.keys(share.value).length;
	const parts = [];
	if (n) parts.push(`${n} ${n === 1 ? "invoice" : "invoices"}`);
	if (onAccount.value > 0) return { text: `${parts.length ? parts[0] + ", " : ""}${money(onAccount.value, cur.value)} stays on the account`, warn: true };
	return { text: parts[0] || "" };
});
const ok = computed(() => num.value > 0 && !!mode.value && !(way.value?.needs_ref && !ref_no.value.trim()) && !busy.value);
const deskNew = computed(() => `/app/payment-entry/new?payment_type=${props.kind === "in" ? "Receive" : "Pay"}&party_type=${props.kind === "in" ? "Customer" : "Supplier"}&party=${encodeURIComponent(props.party)}`);

async function load() {
	try {
		// the branches and ways to pay don't change while the app is open
		ctx.value = window.__rxPayCtx ||= await api(M + "context");
		branch.value = ctx.value.default;
		mode.value = ways.value[0]?.mode || null;
		await loadParty();
		if (!isMobile.value) amountBox.value?.focus();
	} catch (e) {
		error.value = errorText(e);
	}
}

async function loadParty() {
	const got = await api(M + "party", { kind: props.kind, name: props.party, branch: branch.value });
	got.invoices.forEach((i) => (i.ticked = true));
	p.value = got;
}

async function changeBranch() {
	mode.value = ways.value[0]?.mode || null; // the branch's own cash first
	try {
		await loadParty();
	} catch (e) {
		error.value = errorText(e);
	}
}

onMounted(load);

async function go() {
	if (!ok.value) return;
	const who = p.value.party_name;
	const msg = (props.kind === "in" ? `From ${who}, ${mode.value}.` : `To ${who}, from ${mode.value}.`) + (hint.value.text ? ` ${hint.value.text}.` : "");
	if (!(await confirmAction(`${props.kind === "in" ? "Receive" : "Pay"} ${money(num.value, cur.value)}?`, msg, props.kind === "in" ? "Receive" : "Pay", "gray"))) return;
	busy.value = true;
	error.value = "";
	try {
		done.value = await api(M + "record", {
			kind: props.kind,
			party: props.party,
			branch: branch.value,
			mode: mode.value,
			amount: num.value,
			invoices: allTicked.value ? null : ticked.value.map((i) => i.name),
			reference_no: ref_no.value.trim() || null,
			reference_date: way.value?.cheque && chequeDate.value ? chequeDate.value : null,
			note: note.value.trim() || null,
		});
		toast.success(`${done.value.name}: ${done.value.submitted ? "recorded" : "saved"}`);
		emit("paid");
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}

useLeaveGuard(() => !done.value && num.value > 0);
</script>
