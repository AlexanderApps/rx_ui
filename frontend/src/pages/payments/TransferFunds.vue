<!-- Transfer funds: move money between the business's own accounts, e.g. bank the day's MoMo
     or cash. From one of the branch's ways to pay (with its balance there) to another bank or
     cash account; a reference when a bank is involved. One Internal Transfer payment entry
     (rx_ui.api.funds); Payments by Method shows it as a Transfer. -->
<template>
	<PageTop desk="/app/payment-entry?payment_type=Internal%20Transfer" title="Transfer funds" subtitle="Move money between your own accounts" />
	<div class="@container mx-auto w-full max-w-[640px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<LinesSkeleton v-if="!ctx && !error" look="form" :rows="4" />

		<section v-else-if="done" class="mx-auto max-w-md pt-6 text-center">
			<div class="mx-auto mb-4 grid size-14 place-items-center rounded-full bg-surface-green-2"><span class="lucide-check size-6 text-ink-green-7" /></div>
			<h2 class="text-lg font-semibold text-ink-gray-9">{{ done.submitted ? "Funds transferred" : "Saved for a manager" }}</h2>
			<p class="mt-1 text-sm text-ink-gray-6">{{ done.name }}: {{ money(done.amount, cur) }} from {{ done.from }} to {{ done.to }}.</p>
			<p v-if="done.submitted" class="mt-1 text-sm text-ink-gray-6">{{ done.from }} at {{ branch || "the company" }} now holds {{ money(done.balance, cur) }}.</p>
			<div class="mt-6 flex flex-col gap-2">
				<Button variant="solid" size="md" class="w-full" icon-left="lucide-check" @click="again">Done</Button>
				<RouterLink :to="`/doc/payment-entry/${encodeURIComponent(done.name)}`" class="inline-flex items-center justify-center gap-1.5 py-1 text-sm text-ink-gray-6 hover:text-ink-gray-9"><span class="lucide-file-text size-4" />View {{ done.name }}</RouterLink>
				<a :href="`/printview?doctype=Payment%20Entry&name=${encodeURIComponent(done.name)}&trigger_print=1`" target="_blank" class="inline-flex items-center justify-center gap-1.5 py-1 text-sm text-ink-gray-6 hover:text-ink-gray-9"><span class="lucide-printer size-4" />Print the voucher</a>
			</div>
		</section>

		<template v-else-if="ctx">
			<div v-if="!ctx.branches.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">You have no branch to move money for.</div>
			<div v-else class="grid gap-4">
				<label v-if="ctx.branches.length > 1" class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Branch</span>
					<Choice v-model="branch" :options="ctx.branches.map((x) => ({ value: x.name, label: x.name || x.company }))" label="Branch" height="10" />
				</label>

				<!-- from: the branch's ways to pay, with what each holds here -->
				<div>
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">From</span>
					<div v-if="!b.from.length" class="rounded-6 border border-outline-amber-2 bg-surface-amber-1 px-3 py-2.5 text-sm text-ink-amber-7">This branch has no way to pay with an account set up.</div>
					<div v-else class="grid gap-1.5 @md:grid-cols-2" role="radiogroup" aria-label="From">
						<button
							v-for="m in b.from"
							:key="m.mode"
							type="button"
							role="radio"
							:aria-checked="mode === m.mode"
							class="flex items-center justify-between gap-3 rounded-6 border px-3 py-2.5 text-left"
							:class="mode === m.mode ? 'border-outline-gray-5 bg-surface-gray-2' : 'border-outline-gray-2 hover:bg-surface-gray-1'"
							@click="pickFrom(m)"
						>
							<span class="min-w-0 truncate text-sm font-medium text-ink-gray-9">{{ m.mode }}</span>
							<span class="shrink-0 text-xs tabular-nums" :class="m.balance < 0 ? 'text-ink-red-7' : 'text-ink-gray-6'">{{ money(m.balance, cur) }}</span>
						</button>
					</div>
				</div>

				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">To</span>
					<Choice v-model="to" :options="toOptions" label="To" height="10" placeholder="Choose the account" />
				</label>

				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Amount</span>
					<div class="flex h-10 items-center gap-2 rounded-4 border border-outline-gray-2 bg-surface-base px-3 focus-within:border-outline-gray-4">
						<span class="text-sm text-ink-gray-5">{{ cur }}</span>
						<input v-model="amount" type="number" inputmode="decimal" min="0" step="0.01" class="min-w-0 flex-1 border-0 bg-transparent p-0 text-base tabular-nums shadow-none focus:ring-0" aria-label="Amount" />
					</div>
					<button v-if="way && way.balance > 0" type="button" class="mt-1 text-xs font-medium text-ink-gray-6 hover:text-ink-gray-9" @click="amount = String(way.balance)">All of it: {{ money(way.balance, cur) }}</button>
					<div v-if="over" class="mt-1 text-xs text-ink-amber-7">More than {{ mode }} holds at this branch ({{ money(way.balance, cur) }}).</div>
				</label>

				<div class="grid gap-3 sm:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
					<label class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Reference{{ needsRef ? "" : " (optional)" }}</span>
						<input v-model="refNo" class="h-10 w-full rounded-4 border bg-surface-base px-2.5 text-sm" :class="needsRef && !refNo.trim() ? 'border-outline-red-3' : 'border-outline-gray-2'" placeholder="Bank slip or transaction number" />
					</label>
					<label class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Reference date</span>
						<DateField v-model="refDate" height="10" placeholder="Today" />
					</label>
				</div>

				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Note</span>
					<input v-model="note" class="h-10 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="Optional" />
				</label>

				<div class="flex items-center justify-between gap-3 border-t border-outline-gray-1 pt-4">
					<div class="min-w-0 text-sm text-ink-gray-6">
						<template v-if="num > 0 && way && dest">{{ money(num, cur) }} from {{ mode }} to {{ dest.label }}</template>
					</div>
					<Button variant="solid" size="md" icon-left="lucide-arrow-right-left" :loading="busy" :disabled="!ok" @click="go">Transfer</Button>
				</div>
			</div>
		</template>
	</div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from "vue";
import { Button } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import DateField from "@/components/DateField.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import LinesSkeleton from "@/components/skeletons/LinesSkeleton.vue";
import { api, errorText } from "@/api";
import { money } from "@/format";

const ctx = ref(null);
const error = ref("");
const busy = ref(false);
const done = ref(null);
const branch = ref(null);
const mode = ref(null);
const to = ref(null);
const amount = ref("");
const refNo = ref("");
const refDate = ref("");
const note = ref("");

const b = computed(() => ctx.value?.branches.find((x) => x.name === branch.value) || ctx.value?.branches[0] || { from: [], to: [] });
const cur = computed(() => b.value.currency);
const way = computed(() => b.value.from.find((m) => m.mode === mode.value) || null);
// to: every other bank or cash account, banks first (the server's order)
const toOptions = computed(() => b.value.to.filter((d) => d.account !== way.value?.account).map((d) => ({ value: d.account, label: d.label, description: d.type })));
const dest = computed(() => b.value.to.find((d) => d.account === to.value) || null);
const num = computed(() => Math.round((parseFloat(amount.value) || 0) * 100) / 100);
const over = computed(() => way.value && num.value > 0 && num.value > way.value.balance + 0.005);
const needsRef = computed(() => way.value?.needs_ref || dest.value?.type === "Bank");
const ok = computed(() => !busy.value && way.value && dest.value && num.value > 0 && (!needsRef.value || refNo.value.trim()));

function pickFrom(m) {
	mode.value = m.mode;
	if (to.value === m.account) to.value = null;
}
watch(branch, () => {
	mode.value = b.value.from[0]?.mode || null;
	to.value = null;
});

async function load() {
	error.value = "";
	try {
		ctx.value = await api("rx_ui.api.funds.context");
		branch.value = ctx.value.default;
		mode.value = b.value.from[0]?.mode || null;
	} catch (e) {
		error.value = errorText(e);
	}
}
onMounted(load);

async function go() {
	busy.value = true;
	error.value = "";
	try {
		done.value = await api("rx_ui.api.funds.transfer", {
			branch: branch.value,
			mode: mode.value,
			to_account: to.value,
			amount: num.value,
			reference_no: refNo.value,
			reference_date: refDate.value || null,
			note: note.value,
		});
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}
async function again() {
	done.value = null;
	amount.value = "";
	refNo.value = "";
	note.value = "";
	const keep = { branch: branch.value, mode: mode.value, to: to.value };
	await load(); // fresh balances
	branch.value = keep.branch;
	mode.value = keep.mode;
	to.value = keep.to;
}
</script>
