<!-- /return/<sale>: a return to the customer's account (a credit note), line by line.
     Each line goes back on its shelf, or, ticked "Not fit to sell", to the branch's
     Expired-Damaged warehouse. Cash refunds are made at the till. -->
<template>
	<PageTop :menu="false" :desk="`/app/sales-invoice/${encodeURIComponent(name)}`" desk-title="The sale in the desk" title="Return to account" :subtitle="inv ? `${inv.customer_name} · ${inv.name}` : ''" :crumbs="crumbs">
		<template v-if="inv && !inv.why_not && !done" #actions>
			<div class="text-right text-sm">
				<div class="font-medium tabular-nums text-ink-gray-9">{{ money(total, inv.currency) }}</div>
				<div class="text-xs text-ink-gray-5">{{ chosen.length }} {{ chosen.length === 1 ? "line" : "lines" }} back</div>
			</div>
			<Button variant="solid" size="sm" icon-left="lucide-undo-2" :loading="busy" :disabled="!ok" @click="go">Return</Button>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<DetailSkeleton v-if="!inv && !error" :heading="false" :fields="2" :lines="4" />

		<section v-if="done" class="mx-auto max-w-md pt-6 text-center">
			<div class="mx-auto mb-4 size-14 grid place-items-center rounded-full bg-surface-green-2"><span class="lucide-undo-2 size-6 text-ink-green-7" /></div>
			<h2 class="text-lg font-semibold text-ink-gray-9">{{ done.submitted ? "Credited to the account" : "Saved for a manager" }}</h2>
			<p class="mt-1 text-sm text-ink-gray-6">
				{{ done.name }}: {{ money(done.amount, inv.currency) }} for {{ inv.customer_name }}.{{ done.submitted ? "" : " A manager submits it to credit the account and take the goods back." }}
			</p>
			<div class="mt-6 flex flex-col gap-2">
				<RouterLink :to="`/customers/${encodeURIComponent(inv.customer)}`"><Button variant="solid" size="md" class="w-full" icon-left="lucide-arrow-left">Back to {{ inv.customer_name }}</Button></RouterLink>
				<a :href="`/printview?doctype=Sales%20Invoice&name=${encodeURIComponent(done.name)}&trigger_print=1`" target="_blank" class="inline-flex items-center justify-center gap-1.5 py-2 text-sm text-ink-gray-6 hover:text-ink-gray-9"><span class="lucide-printer size-4" />Print the credit note</a>
				<RouterLink :to="`/doc/sales-invoice/${encodeURIComponent(done.name)}`" class="inline-flex items-center justify-center gap-1.5 py-1 text-sm text-ink-gray-6 hover:text-ink-gray-9"><span class="lucide-file-text size-4" />View {{ done.name }}</RouterLink>
				<RouterLink to="/returns" class="inline-flex items-center justify-center gap-1.5 py-1 text-sm text-ink-gray-6 hover:text-ink-gray-9"><span class="lucide-undo-2 size-4" />All customer returns</RouterLink>
			</div>
		</section>

		<template v-else-if="inv">
			<div class="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-ink-gray-6">
				<span>Sold {{ date(inv.posting_date) }}</span>
				<span class="tabular-nums">{{ money(inv.grand_total, inv.currency) }}</span>
				<span v-if="inv.outstanding_amount > 0" class="tabular-nums text-ink-amber-7">owes {{ money(inv.outstanding_amount, inv.currency) }}</span>
			</div>

			<div v-if="inv.why_not" class="mt-3 rounded-6 border border-outline-amber-2 bg-surface-amber-1 px-4 py-3 text-sm text-ink-amber-7">
				{{ inv.why_not }}
				<RouterLink :to="`/doc/sales-invoice/${encodeURIComponent(inv.name)}`" class="mt-1 block font-medium">View {{ inv.name }} →</RouterLink>
			</div>

			<template v-else>
				<div v-if="inv.is_pos" class="mt-3 rounded-6 border border-outline-gray-1 bg-surface-gray-1 px-4 py-2.5 text-sm text-ink-gray-7">
					Paid at the till. To give cash back, return it at the till; here it becomes credit on {{ inv.customer_name }}'s account.
				</div>
				<div v-else-if="inv.outstanding_amount > 0" class="mt-3 text-xs text-ink-gray-5">The credit comes off what they owe on this sale first.</div>

				<!-- wide: the lines on the left, why on the right -->
				<div class="mt-3 grid items-start gap-6 @3xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
					<div class="grid min-w-0 gap-2">
						<div v-if="!lines.some((l) => l.left > 0)" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-6 text-center text-sm text-ink-gray-5">Everything on this sale has been returned.</div>
						<article
							v-for="l in lines"
							v-else
							:key="l.row"
							class="rounded-6 border bg-surface-base p-3"
							:class="[l.qty > 0 ? 'border-outline-gray-3' : 'border-outline-gray-1', l.left > 0 ? '' : 'opacity-60']"
						>
							<div class="flex items-start gap-3">
								<div class="min-w-0 flex-1">
									<div class="text-sm font-medium text-ink-gray-9">{{ l.item_name }}</div>
									<div class="text-xs text-ink-gray-5">
										{{ [l.batch_no, `sold ${qty(l.sold)} ${l.uom}`, l.returned ? `${qty(l.returned)} back already` : null].filter(Boolean).join(" · ") }}
									</div>
									<div class="text-xs tabular-nums text-ink-gray-5">{{ money(l.rate, inv.currency) }} each</div>
								</div>
								<QtyStepper v-if="l.left > 0 && l.mine" v-model="l.qty" :max="l.left" :label="`Returning ${l.item_name}`" />
								<span v-else class="text-xs text-ink-gray-5">{{ l.left > 0 ? "Another branch" : "All returned" }}</span>
							</div>
							<Checkbox v-if="l.qty > 0" v-model="l.unfit" size="md" class="mt-2" :disabled="!l.unfit_warehouse">
								<template #label>
									<span class="text-sm text-ink-gray-7">Not fit to sell</span>
									<span class="ms-2 text-xs text-ink-gray-5">{{ l.unfit ? `to ${short(l.unfit_warehouse)}` : `back to ${short(l.warehouse)}` }}</span>
								</template>
							</Checkbox>
						</article>
					</div>
					<div>
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Why is it coming back?</span>
						<div class="mb-2 flex flex-wrap gap-1.5">
							<button
								v-for="r in REASONS"
								:key="r"
								class="rounded-full border px-2.5 py-1 text-xs"
								:class="reason === r ? 'border-outline-gray-5 bg-surface-gray-3 text-ink-gray-9' : 'border-outline-gray-2 text-ink-gray-6 hover:text-ink-gray-9'"
								@click="reason = r"
							>{{ r }}</button>
						</div>
						<input v-model="reason" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="Or say in a few words" aria-label="Reason" />
					</div>
				</div>
			</template>
		</template>
	</div>
	<ActionBar v-if="inv && !inv.why_not && !done">
		<div class="flex items-center gap-3">
			<div class="min-w-0 flex-1 text-sm">
				<div class="font-medium tabular-nums text-ink-gray-9">{{ money(total, inv.currency) }} to the account</div>
				<div class="truncate text-xs text-ink-gray-5">{{ chosen.length ? `${chosen.length} ${chosen.length === 1 ? "line" : "lines"} back` : "Choose what's coming back" }}{{ chosen.length && !reason.trim() ? " · say why" : "" }}</div>
			</div>
			<Button variant="solid" size="md" icon-left="lucide-undo-2" :loading="busy" :disabled="!ok" @click="go">Return</Button>
		</div>
	</ActionBar>
</template>

<script setup>
import DetailSkeleton from "@/components/skeletons/DetailSkeleton.vue";
import { computed, onMounted, ref } from "vue";
import { useRoute } from "vue-router";
import { Button, Checkbox, toast } from "frappe-ui";
import ActionBar from "@/components/ActionBar.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import QtyStepper from "@/components/QtyStepper.vue";
import { api, errorText } from "@/api";
import { date, money, qty } from "@/format";
import { confirmAction, useLeaveGuard } from "@/leave";

const REASONS = ["Wrong item", "Prescription changed", "Reaction / side effect", "Damaged", "Not needed"];
const route = useRoute();
const name = decodeURIComponent(route.params.invoice);
const inv = ref(null);
const lines = ref([]);
const reason = ref("");
const busy = ref(false);
const error = ref("");
const done = ref(null);

const crumbs = computed(() => [
	{ label: "Customers", to: "/customers" },
	...(inv.value ? [{ label: inv.value.customer_name, to: `/customers/${encodeURIComponent(inv.value.customer)}` }] : []),
]);
const short = (w) => (w || "").replace(/ - [^-]+$/, "");

onMounted(async () => {
	try {
		inv.value = await api("rx_ui.api.returns.invoice", { name });
		lines.value = inv.value.lines.map((l) => ({ ...l, qty: 0, unfit: false }));
	} catch (e) {
		error.value = errorText(e);
	}
});

const chosen = computed(() => lines.value.filter((l) => Number(l.qty) > 0));
const total = computed(() => chosen.value.reduce((t, l) => t + Number(l.qty) * l.rate, 0));
const ok = computed(() => chosen.value.length > 0 && !!reason.value.trim() && !busy.value);

async function go() {
	if (!ok.value) return;
	const unfit = chosen.value.filter((l) => l.unfit).length;
	const msg = `${money(total.value, inv.value.currency)} is credited to ${inv.value.customer_name}'s account.` + (unfit ? ` ${unfit} ${unfit === 1 ? "line goes" : "lines go"} to the not-for-sale warehouse.` : "");
	if (!(await confirmAction(`Return ${chosen.value.length} ${chosen.value.length === 1 ? "line" : "lines"}?`, msg, "Return", "gray"))) return;
	busy.value = true;
	error.value = "";
	try {
		done.value = await api("rx_ui.api.returns.make", {
			invoice: name,
			lines: chosen.value.map((l) => ({ row: l.row, qty: Number(l.qty), unfit: l.unfit ? 1 : 0 })),
			reason: reason.value.trim(),
		});
		toast.success(`${done.value.name}: ${done.value.submitted ? "credited" : "saved"}`);
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}

useLeaveGuard(() => !done.value && chosen.value.length > 0);
</script>
