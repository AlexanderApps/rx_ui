<!-- /payment-methods: the ways to pay at the till (rx_setup's Rx Payment Method, through
     rx_ui.api.payment_methods), in POS button order: type, own per branch or shared, the modes of
     payment and accounts rx_setup made, each account's balance, how many tills offer it. Add
     one, or change the order; rx_setup then applies it to every branch. Below: the company's
     bank accounts (Rx Bank Account), where takings are banked; add one the same way. -->
<template>
	<PageTop desk="/app/rx-payment-method" title="Payment methods" subtitle="The ways to pay at the till, and your bank accounts" back="/">
		<template #actions>
			<Button variant="solid" size="sm" icon-left="lucide-plus" @click="openAdd">Add payment method</Button>
		</template>
		<template #mobile>
			<Button variant="ghost" size="md" icon="lucide-plus" label="Add payment method" @click="openAdd" />
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<ListSkeleton v-if="!o && !error" :rows="5" />
		<template v-else-if="o">
			<p v-if="!o.can_apply" class="mb-3 rounded-6 bg-surface-amber-1 px-3 py-2 text-sm text-ink-amber-8">Changes you make here reach the tills when the owner next applies Rx Setup.</p>
			<ul class="space-y-3">
				<li v-for="(r, i) in order" :key="r.name" class="rounded-6 border border-outline-gray-1 bg-surface-base">
					<div class="flex items-center gap-2 px-4 py-3">
						<span class="grid size-8 shrink-0 place-items-center rounded-full bg-surface-gray-2 text-ink-gray-6"><span :class="ICON[r.type] || 'lucide-wallet'" class="size-4" /></span>
						<div class="min-w-0 flex-1">
							<div class="flex flex-wrap items-center gap-2">
								<span class="text-sm font-medium text-ink-gray-9">{{ r.name }}</span>
								<Badge theme="gray" :label="r.type" />
								<Badge v-if="r.per_branch" theme="blue" label="Own per branch" />
							</div>
							<div class="text-xs text-ink-gray-5">{{ r.per_branch ? "Each branch has its own account, so each till balances on its own" : "One account for every branch" }}</div>
						</div>
						<div class="flex shrink-0 items-center">
							<Button variant="ghost" size="sm" icon="lucide-arrow-up" :label="`Move ${r.name} up`" :disabled="i === 0" @click="move(i, -1)" />
							<Button variant="ghost" size="sm" icon="lucide-arrow-down" :label="`Move ${r.name} down`" :disabled="i === order.length - 1" @click="move(i, 1)" />
						</div>
					</div>
					<ul class="divide-y divide-outline-gray-1 border-t border-outline-gray-1">
						<li v-for="x in r.modes" :key="x.mode" class="flex flex-wrap items-center gap-x-3 gap-y-0.5 px-4 py-2 text-sm">
							<span class="min-w-[8rem] flex-1 text-ink-gray-8 sm:flex-none">{{ x.branch || "All branches" }}</span>
							<span class="hidden min-w-0 flex-1 truncate text-xs text-ink-gray-5 sm:block">{{ x.made ? [x.mode, x.account].filter(Boolean).join(" · ") : "Not made yet" }}</span>
							<span class="text-xs text-ink-gray-5">{{ x.tills }} till{{ x.tills === 1 ? "" : "s" }}</span>
							<span v-if="o.show_money && x.account" class="w-28 text-end tabular-nums" :class="x.balance < 0 ? 'text-ink-red-7' : 'text-ink-gray-8'">{{ m(x.balance) }}</span>
						</li>
						<li v-if="!r.modes.length" class="px-4 py-2 text-xs text-ink-gray-5">Not made for any branch yet.</li>
					</ul>
				</li>
			</ul>
			<div v-if="orderDirty" class="sticky bottom-0 mt-3 flex items-center justify-end gap-2 rounded-6 border border-outline-gray-1 bg-surface-base p-2 shadow-sm">
				<span class="flex-1 px-1 text-sm text-ink-gray-7">The till shows them in this order.</span>
				<Button variant="ghost" size="md" @click="order = [...o.rows]">Undo</Button>
				<Button variant="solid" size="md" icon-left="lucide-check" :loading="busy" @click="saveOrder">Save order</Button>
			</div>
			<p class="mt-4 text-xs text-ink-gray-5">A method's type and whether it's per branch are fixed once made (its accounts hold money); change or remove one in Rx Setup. <a href="/app/rx-payment-method" class="underline">In the desk</a></p>

			<!-- the company's bank accounts: where the tills' money is banked -->
			<div class="mb-2 mt-8 flex items-center gap-2">
				<h2 class="flex-1 text-base font-semibold text-ink-gray-9">Bank accounts</h2>
				<Button variant="subtle" size="sm" icon-left="lucide-plus" @click="openBank">Add bank account</Button>
			</div>
			<div v-if="!o.banks.length" class="rounded-6 border border-dashed border-outline-gray-2 px-4 py-6 text-center text-sm text-ink-gray-5">
				No bank accounts yet. Add the business's accounts so takings can be banked into them (Transfer funds) and reconciled.
			</div>
			<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<li v-for="k in o.banks" :key="k.name" class="flex items-center gap-3 px-4 py-3">
					<span class="grid size-8 shrink-0 place-items-center rounded-full bg-surface-gray-2 text-ink-gray-6"><span class="lucide-landmark size-4" /></span>
					<div class="min-w-0 flex-1">
						<div class="flex flex-wrap items-center gap-2">
							<span class="text-sm font-medium text-ink-gray-9">{{ k.name }}</span>
							<Badge v-if="k.default" theme="blue" label="Default" />
						</div>
						<div class="truncate text-xs text-ink-gray-5">
							{{ k.bank }}<span v-if="k.account_no"> · {{ k.account_no }}</span><span v-if="k.branch_code"> · {{ k.branch_code }}</span>
							· {{ k.made ? k.account : "Not made yet" }}
						</div>
					</div>
					<span v-if="o.show_money && k.made" class="w-28 shrink-0 text-end text-sm tabular-nums" :class="k.balance < 0 ? 'text-ink-red-7' : 'text-ink-gray-8'">{{ m(k.balance) }}</span>
				</li>
			</ul>
			<p class="mt-2 text-xs text-ink-gray-5">Renaming or removing a bank account stays in Rx Setup. <a href="/app/rx-bank-account" class="underline">In the desk</a></p>
		</template>
	</div>
	<Dialog v-model:open="adding" title="New payment method" size="sm">
		<div class="space-y-3">
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Name <span class="text-ink-red-6">*</span></span>
				<input v-model="n.method_name" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="e.g. Vodafone Cash, Bank transfer" />
			</label>
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Type</span>
				<Choice v-model="n.type" :options="o?.types || []" label="Type" />
			</label>
			<Checkbox v-model="n.per_branch" size="sm" label="Each branch gets its own (e.g. Adenta Cash)" />
			<p class="text-xs text-ink-gray-5">{{ o?.can_apply ? "Rx Setup then makes its account(s) and puts it on every till, a minute later." : "It reaches the tills when the owner next applies Rx Setup." }}</p>
			<ErrorNote v-if="addError" :text="addError" />
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="adding = false">Cancel</Button>
				<Button variant="solid" icon-left="lucide-check" :loading="busy" :disabled="!n.method_name.trim()" @click="add">Add</Button>
			</div>
		</template>
	</Dialog>
	<Dialog v-model:open="banking" title="New bank account" size="sm">
		<div class="space-y-3">
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Account name <span class="text-ink-red-6">*</span></span>
				<input v-model="k.account_name" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="e.g. GCB Current" />
			</label>
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Bank <span class="text-ink-red-6">*</span></span>
				<input v-model="k.bank" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="e.g. GCB Bank" />
			</label>
			<div class="grid grid-cols-2 gap-2">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Account number</span>
					<input v-model="k.account_no" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" inputmode="numeric" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Bank branch</span>
					<input v-model="k.branch_code" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="Optional" />
				</label>
			</div>
			<Checkbox v-model="k.is_default" size="sm" label="The company's default bank account" />
			<p class="text-xs text-ink-gray-5">{{ o?.can_apply ? "Rx Setup then makes its account under Bank Accounts and the bank's records, a minute later." : "It's made when the owner next applies Rx Setup." }}</p>
			<ErrorNote v-if="bankError" :text="bankError" />
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="banking = false">Cancel</Button>
				<Button variant="solid" icon-left="lucide-check" :loading="busy" :disabled="!k.account_name.trim() || !k.bank.trim()" @click="addBank">Add</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, reactive, ref } from "vue";
import { Badge, Button, Checkbox, Dialog, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { api, errorText } from "@/api";
import { money } from "@/format";

const ICON = { Cash: "lucide-banknote", Bank: "lucide-landmark", Phone: "lucide-smartphone", General: "lucide-wallet" };
const o = ref(null);
const order = ref([]);
const error = ref("");
const busy = ref(false);
const adding = ref(false);
const addError = ref("");
const n = reactive({ method_name: "", type: "General", per_branch: false });

const m = (x) => money(x, o.value?.currency);
const orderDirty = computed(() => !!o.value && order.value.map((r) => r.name).join("|") !== o.value.rows.map((r) => r.name).join("|"));

function move(i, d) {
	const a = [...order.value];
	[a[i], a[i + d]] = [a[i + d], a[i]];
	order.value = a;
}

async function load() {
	error.value = "";
	try {
		o.value = await api("rx_ui.api.payment_methods.overview");
		order.value = [...o.value.rows];
	} catch (e) {
		error.value = errorText(e);
	}
}

async function saveOrder() {
	busy.value = true;
	error.value = "";
	try {
		const r = await api("rx_ui.api.payment_methods.reorder", { names: order.value.map((x) => x.name) });
		toast.success(r.applying ? "Order saved: the tills follow a minute later" : "Order saved");
		await load();
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}

function openAdd() {
	Object.assign(n, { method_name: "", type: "General", per_branch: false });
	addError.value = "";
	adding.value = true;
}

async function add() {
	busy.value = true;
	addError.value = "";
	try {
		const r = await api("rx_ui.api.payment_methods.add", { values: { ...n, per_branch: n.per_branch ? 1 : 0 } });
		toast.success(r.applying ? `${r.name} added: Rx Setup is putting it on the tills` : `${r.name} added`);
		adding.value = false;
		await load();
	} catch (e) {
		addError.value = errorText(e);
	} finally {
		busy.value = false;
	}
}

const banking = ref(false);
const bankError = ref("");
const k = reactive({ account_name: "", bank: "", account_no: "", branch_code: "", is_default: false });
function openBank() {
	Object.assign(k, { account_name: "", bank: "", account_no: "", branch_code: "", is_default: !o.value?.banks.length });
	bankError.value = "";
	banking.value = true;
}
async function addBank() {
	busy.value = true;
	bankError.value = "";
	try {
		const r = await api("rx_ui.api.payment_methods.add_bank", { values: { ...k, is_default: k.is_default ? 1 : 0 } });
		toast.success(r.applying ? `${r.name} added: Rx Setup is making its account` : `${r.name} added`);
		banking.value = false;
		await load();
	} catch (e) {
		bankError.value = errorText(e);
	} finally {
		busy.value = false;
	}
}

load();
</script>
