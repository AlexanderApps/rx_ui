<!-- One order waiting for approval: who raised it and for what; its lines (a purchase
     order's each against the item's last purchase price, jumps pointed out); totals; a
     sales order's customer balance against their credit limit. Then Approve (submits it)
     or Reject (needs a reason: a comment on the order for whoever raised it). -->
<template>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<DetailSkeleton v-if="!o && !error" :heading="false" :fields="4" :lines="4" />
		<template v-else-if="o">
			<div v-if="done" class="mb-4 flex items-center gap-3 rounded-6 px-4 py-3 text-sm" :class="done.state === 'Approved' ? 'bg-surface-green-2 text-ink-green-8' : 'bg-surface-red-2 text-ink-red-8'">
				<span :class="done.state === 'Approved' ? 'lucide-badge-check' : 'lucide-circle-x'" class="size-5 shrink-0" />
				<span class="flex-1">{{ done.state === "Approved" ? `${o.name} approved${done.docstatus === 1 ? " and submitted" : ""}.` : `${o.name} rejected: back to ${o.by}.` }}</span>
			</div>
			<div v-else-if="!o.pending" class="mb-4 rounded-6 bg-surface-gray-2 px-4 py-3 text-sm text-ink-gray-7">
				{{ o.name }} isn't waiting for approval any more ({{ o.state || "submitted" }}).
			</div>

			<section class="flex items-start gap-3">
				<div class="min-w-0 flex-1">
					<div class="flex flex-wrap items-center gap-2">
						<h2 class="text-lg font-semibold text-ink-gray-9">{{ o.party_name }}</h2>
						<Badge :theme="o.kind === 'po' ? 'blue' : 'violet'" :label="o.kind_label" />
					</div>
					<div class="mt-0.5 text-sm text-ink-gray-6">
						{{ o.name }} · raised by {{ o.by }} on {{ date(o.date) }}{{ o.branch ? ` · ${o.branch}` : "" }}
					</div>
					<div v-if="o.needed_by" class="text-sm" :class="o.overdue ? 'text-ink-red-7' : 'text-ink-gray-6'">
						{{ o.kind === "po" ? "Needed by" : "To deliver by" }} {{ date(o.needed_by) }}{{ o.overdue ? " (already past)" : "" }}
					</div>
				</div>
				<div class="shrink-0 text-right">
					<div class="text-xl font-semibold tabular-nums text-ink-gray-9">{{ money(o.total, o.currency) }}</div>
					<div v-if="o.approval_amount" class="text-xs text-ink-gray-5">over {{ money(o.approval_amount, o.currency) }} needs approval</div>
				</div>
			</section>

			<div class="mt-4 grid items-start gap-x-6 gap-y-4 @3xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
				<div class="min-w-0">
					<div v-if="o.jumps" class="mb-2 flex items-center gap-2 rounded-6 bg-surface-amber-1 px-3 py-2 text-sm text-ink-amber-8">
						<span class="lucide-triangle-alert size-4 shrink-0" />
						{{ o.jumps }} {{ o.jumps === 1 ? "line costs" : "lines cost" }} more than {{ Math.round(JUMP * 100) }}% above the last purchase price.
					</div>
					<ul class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
						<li v-for="(l, i) in o.lines" :key="i" class="flex items-start gap-3 px-4 py-2.5">
							<div class="min-w-0 flex-1">
								<div class="truncate text-sm text-ink-gray-9">{{ l.item_name }}</div>
								<div class="text-xs tabular-nums text-ink-gray-5">{{ qty(l.qty) }} {{ l.uom }} × {{ money(l.rate, o.currency) }}</div>
								<div v-if="l.last_rate" class="text-xs tabular-nums" :class="l.jump > JUMP ? 'text-ink-red-7' : 'text-ink-gray-5'">
									last bought at {{ money(l.last_rate, o.currency) }}<template v-if="l.jump">
										({{ l.jump > 0 ? "+" : "" }}{{ Math.round(l.jump * 100) }}%)</template>
								</div>
								<div v-else-if="o.kind === 'po'" class="text-xs text-ink-gray-5">never bought before</div>
							</div>
							<div class="shrink-0 text-sm tabular-nums text-ink-gray-9">{{ money(l.amount, o.currency) }}</div>
						</li>
					</ul>
					<dl class="mt-2 space-y-1 px-1 text-sm">
						<div class="flex justify-between text-ink-gray-6"><dt>Before tax</dt><dd class="tabular-nums">{{ money(o.net_total, o.currency) }}</dd></div>
						<div v-if="o.taxes" class="flex justify-between text-ink-gray-6"><dt>Tax</dt><dd class="tabular-nums">{{ money(o.taxes, o.currency) }}</dd></div>
						<div class="flex justify-between font-medium text-ink-gray-9"><dt>Total</dt><dd class="tabular-nums">{{ money(o.total, o.currency) }}</dd></div>
					</dl>
				</div>

				<div class="min-w-0 space-y-3">
					<div v-if="o.customer" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3 text-sm">
						<div class="mb-1 font-medium text-ink-gray-9">{{ o.party_name }}'s account</div>
						<div class="flex justify-between text-ink-gray-6"><span>Owes now</span><span class="tabular-nums">{{ money(o.customer.owing, o.currency) }}</span></div>
						<div class="flex justify-between text-ink-gray-6"><span>Credit limit</span><span class="tabular-nums">{{ o.customer.credit_limit ? money(o.customer.credit_limit, o.currency) : "None" }}</span></div>
						<div v-if="o.customer.credit_limit && o.customer.owing + o.total > o.customer.credit_limit" class="mt-1 text-ink-red-7">
							With this order they'd owe {{ money(o.customer.owing + o.total, o.currency) }}, over their limit.
						</div>
					</div>

					<div v-if="canDecide" class="rounded-6 border border-outline-gray-1 bg-surface-base p-4">
						<label class="block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">Note <span class="font-normal text-ink-gray-5">(needed to reject)</span></span>
							<textarea
								ref="noteBox"
								v-model="note"
								rows="2"
								class="w-full rounded-4 border bg-surface-base px-2.5 py-2 text-sm"
								:class="needNote ? 'border-outline-red-3' : 'border-outline-gray-2'"
								placeholder="Why it's rejected, or a word with the approval"
							/>
						</label>
						<div v-if="!isMobile" class="mt-3 flex justify-end gap-2">
							<Button v-if="o.actions.includes('Reject')" variant="subtle" theme="red" size="md" icon-left="lucide-x" :loading="busy === 'Reject'" :disabled="!!busy" @click="decide('Reject')">Reject</Button>
							<Button v-if="o.actions.includes('Approve')" variant="solid" size="md" icon-left="lucide-check" :loading="busy === 'Approve'" :disabled="!!busy" @click="decide('Approve')">Approve</Button>
						</div>
					</div>

					<div class="flex flex-col items-start gap-1 px-1 text-sm">
						<a :href="printUrl" target="_blank" class="inline-flex items-center gap-1.5 text-ink-gray-6 hover:text-ink-gray-9"><span class="lucide-printer size-4" />Print / PDF</a>
						<a :href="deskUrl" class="inline-flex items-center gap-1.5 text-ink-gray-6 hover:text-ink-gray-9"><span class="lucide-external-link size-4" />Open in the desk (change it, other options)</a>
					</div>
				</div>
			</div>
		</template>
	</div>
	<ActionBar v-if="o && canDecide">
		<div class="flex gap-2">
			<Button v-if="o.actions.includes('Reject')" class="flex-1" variant="subtle" theme="red" size="md" icon-left="lucide-x" :loading="busy === 'Reject'" :disabled="!!busy" @click="decide('Reject')">Reject</Button>
			<Button v-if="o.actions.includes('Approve')" class="flex-1" variant="solid" size="md" icon-left="lucide-check" :loading="busy === 'Approve'" :disabled="!!busy" @click="decide('Approve')">Approve</Button>
		</div>
	</ActionBar>
</template>

<script setup>
import { computed, nextTick, onMounted, ref } from "vue";
import { Badge, Button, toast } from "frappe-ui";
import ActionBar from "@/components/ActionBar.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import DetailSkeleton from "@/components/skeletons/DetailSkeleton.vue";
import { api, errorText } from "@/api";
import { date, money, qty } from "@/format";
import { confirmAction } from "@/leave";
import { isMobile } from "@/screen";

const JUMP = 0.1; // as rx_ui.api.approvals.PRICE_JUMP
const props = defineProps({ kind: String, name: String });
const emit = defineEmits(["done"]);
const o = ref(null);
const error = ref("");
const note = ref("");
const needNote = ref(false);
const busy = ref("");
const done = ref(null);
const noteBox = ref(null);

const doctype = computed(() => (props.kind === "po" ? "Purchase Order" : "Sales Order"));
const slug = computed(() => (props.kind === "po" ? "purchase-order" : "sales-order"));
const deskUrl = computed(() => `/app/${slug.value}/${encodeURIComponent(props.name)}`);
const printUrl = computed(() => `/printview?doctype=${encodeURIComponent(doctype.value)}&name=${encodeURIComponent(props.name)}&trigger_print=1`);
const canDecide = computed(() => o.value?.pending && !done.value && o.value.actions.length);

onMounted(async () => {
	try {
		o.value = await api("rx_ui.api.approvals.order", { kind: props.kind, name: props.name });
	} catch (e) {
		error.value = errorText(e);
	}
});

async function decide(action) {
	if (action === "Reject" && !note.value.trim()) {
		needNote.value = true;
		toast.error("Say why it's rejected: whoever raised it will see it.");
		await nextTick();
		noteBox.value?.focus();
		return;
	}
	const sure = action === "Approve"
		? await confirmAction(`Approve ${o.value.name}?`, `${money(o.value.total, o.value.currency)} to ${o.value.party_name}. Approving submits the order.`, "Approve", "gray")
		: await confirmAction(`Reject ${o.value.name}?`, `It goes back to ${o.value.by} with your note.`, "Reject", "red");
	if (!sure) return;
	busy.value = action;
	error.value = "";
	try {
		done.value = await api("rx_ui.api.approvals.act", { kind: props.kind, name: props.name, action, reason: note.value.trim() || null });
		toast.success(`${o.value.name} ${action === "Approve" ? "approved" : "rejected"}`);
		emit("done", done.value);
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = "";
	}
}
</script>
