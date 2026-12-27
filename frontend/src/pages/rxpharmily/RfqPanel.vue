<!-- RxPharmily → RxRFQs (kind "open") and Awards ("awarded"), on rx_pharmily's own steps
     (rx_pharmily.ui_api: list_rfqs, rfq_preview, rfq_create, send_quotation; the list with each
     document's state through rx_ui.api.rxpharmily.rfqs).
       An RFQ: Review its lines (your item suggested for each, how sure; quantity, unit, rate;
       a line without an item is left out) → Create quotation (a draft, in your items and
       units, at your prices). Taxes, charges or other changes: in the desk. Submit (with the
       delivery date RxPharmily needs) → Send to RxPharmily (quantities and rates back in the
       RFQ's units); Send again replaces the quote while the RFQ is open.
       An award: Review → Create sales order (a draft), opened in the Sales order form. -->
<template>
	<div>
		<ListSkeleton v-if="rows === null && !error" end="badge" :rows="4" />
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<div v-if="rows && !rows.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">
			{{ quote ? "No open RxRFQs for your facility right now." : "No awards in the last 180 days." }}
		</div>
		<ul v-else-if="rows" class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
			<li v-for="r in rows" :key="r.id" class="flex flex-wrap items-center gap-x-3 gap-y-2 px-4 py-3">
				<div class="min-w-0 flex-1 basis-60">
					<div class="flex flex-wrap items-center gap-2">
						<span class="text-sm font-medium text-ink-gray-9">{{ r.requester }}</span>
						<Badge v-if="state(r)" :theme="state(r).theme" :label="state(r).label" />
					</div>
					<div class="text-xs text-ink-gray-5">{{ [r.code, `${r.lines} ${r.lines === 1 ? "line" : "lines"}`, quote ? closes(r.deadline) : r.award_date ? `awarded ${date(r.award_date)}` : null, r.doc ? r.doc.name : null, r.doc?.grand_total ? money(r.doc.grand_total, r.doc.currency) : null].filter(Boolean).join(" · ") }}</div>
					<p v-if="r.description" class="mt-0.5 line-clamp-2 text-xs text-ink-gray-7">{{ r.description }}</p>
				</div>
				<div class="flex flex-wrap gap-1.5">
					<template v-if="!r.doc">
						<Button variant="solid" size="sm" icon-left="lucide-list-checks" :loading="busy === r.id + 'review'" :disabled="!!busy" @click="review(r)">Review</Button>
					</template>
					<template v-else-if="quote">
						<a :href="`/app/quotation/${encodeURIComponent(r.doc.name)}`"><Button variant="ghost" size="sm" icon-left="lucide-external-link">{{ r.doc.docstatus === 0 ? "Edit in the desk" : "In the desk" }}</Button></a>
						<Button v-if="r.doc.docstatus === 0 && canSubmit" variant="solid" size="sm" icon-left="lucide-check" :disabled="!!busy" @click="askSubmit(r)">Submit</Button>
						<Button v-else-if="r.doc.docstatus === 1" :variant="r.doc.rx_pharmily_sent_on ? 'subtle' : 'solid'" size="sm" icon-left="lucide-send" :disabled="!!busy" @click="askSend(r)">{{ r.doc.rx_pharmily_sent_on ? "Send again" : "Send to RxPharmily" }}</Button>
					</template>
					<template v-else>
						<RouterLink :to="`/f/sales_order/${encodeURIComponent(r.doc.name)}`"><Button variant="subtle" size="sm" icon-left="lucide-arrow-right">Open the order</Button></RouterLink>
					</template>
				</div>
			</li>
		</ul>

		<!-- review the lines -->
		<Dialog v-model:open="reviewing" :title="p ? `${p.rfq.code} from ${p.requester.name}` : 'Review'" size="4xl">
			<div v-if="p" class="space-y-3">
				<p class="text-xs text-ink-gray-5">
					Check the item for each line: a line without one is left out. Nothing is sent to RxPharmily yet.
					<template v-if="p.rfq.delivery_date"> Delivery wanted by {{ date(p.rfq.delivery_date) }}.</template>
					<template v-if="p.rfq.submission_deadline && quote"> Quotes close {{ dateTime(p.rfq.submission_deadline) }}.</template>
				</p>
				<div class="overflow-x-auto rounded-6 border border-outline-gray-1">
					<table class="w-full min-w-[46rem] text-sm">
						<thead class="border-b border-outline-gray-1 bg-surface-gray-1 text-xs text-ink-gray-5">
							<tr>
								<th class="px-3 py-2 text-start font-medium">Requested</th>
								<th class="w-[16rem] px-2 py-2 text-start font-medium">Your item</th>
								<th class="w-20 px-2 py-2 text-end font-medium">Qty</th>
								<th class="w-24 px-2 py-2 text-start font-medium">Unit</th>
								<th class="w-28 px-3 py-2 text-end font-medium">Rate ({{ p.rfq.currency || currency }})</th>
							</tr>
						</thead>
						<tbody class="divide-y divide-outline-gray-1">
							<tr v-for="l in lines" :key="l.rfq_item_id" :class="{ 'opacity-60': !l.item_code }">
								<td class="px-3 py-2 align-top">
									<div class="text-ink-gray-9">{{ l.product }}</div>
									<div class="text-xs text-ink-gray-5">{{ qty(l.rfq_qty) }} {{ l.rfq_uom }}<template v-if="l.item_code && l.confidence && l.confidence < 100"> · {{ l.confidence }}% match</template></div>
									<div v-if="l.note" class="text-xs text-ink-amber-8">{{ l.note }}</div>
								</td>
								<td class="px-2 py-2 align-top"><LinkInput v-model="l.item_code" :display="l.item_name" :search="findItem" :label="`Your item for ${l.product}`" placeholder="Leave out" /></td>
								<td class="px-2 py-2 align-top"><input v-model="l.qty" type="text" inputmode="decimal" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2 text-end text-sm tabular-nums" :aria-label="`Quantity of ${l.product}`" /></td>
								<td class="px-2 py-2 align-top"><input v-model="l.uom" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2 text-sm" :aria-label="`Unit of ${l.product}`" /></td>
								<td class="px-3 py-2 align-top"><input v-model="l.rate" type="text" inputmode="decimal" class="h-9 w-full rounded-4 border bg-surface-base px-2 text-end text-sm tabular-nums" :class="l.item_code && !(Number(l.rate) > 0) ? 'border-outline-red-3' : 'border-outline-gray-2'" :aria-label="`Rate of ${l.product}`" /></td>
							</tr>
						</tbody>
					</table>
				</div>
				<div class="flex flex-wrap items-center gap-2 text-sm text-ink-gray-7">
					<span>{{ picked.length }} of {{ lines.length }} lines</span>
					<span v-if="lines.length - picked.length" class="text-ink-amber-8">· {{ lines.length - picked.length }} left out</span>
					<span v-if="unpriced" class="text-ink-red-7">· {{ unpriced }} without a rate: give one (it isn't on your shared price list)</span>
					<span class="ms-auto font-medium tabular-nums text-ink-gray-9">{{ money(total, p.rfq.currency || currency) }}</span>
				</div>
				<ErrorNote v-if="dialogError" :text="dialogError" />
			</div>
			<template #actions>
				<div class="flex justify-end gap-2">
					<Button variant="ghost" @click="reviewing = false">Cancel</Button>
					<Button variant="solid" icon-left="lucide-file-plus" :loading="busy === 'create'" :disabled="!picked.length || !!unpriced || !!busy" @click="create">{{ quote ? "Create quotation" : "Create sales order" }}</Button>
				</div>
			</template>
		</Dialog>

		<!-- submit a quote, or send it -->
		<Dialog v-model:open="confirming" :title="step === 'submit' ? `Submit ${target?.doc?.name}?` : `Send ${target?.doc?.name} to RxPharmily?`" size="sm">
			<div v-if="target" class="space-y-3 text-sm text-ink-gray-7">
				<template v-if="step === 'submit'">
					<p>{{ target.code }} for {{ target.requester }}: {{ money(target.doc.grand_total, target.doc.currency) }}. To add taxes or delivery charges, edit it in the desk first.</p>
					<label class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">You can deliver by <span class="text-ink-red-6">*</span></span>
						<DateField v-model="deliverBy" :min="today" height="9" />
					</label>
				</template>
				<p v-else>
					Your quote for {{ target.code }} goes to {{ target.requester }}, in the RFQ's units, {{ money(target.doc.grand_total, target.doc.currency) }}.
					<template v-if="target.doc.rx_pharmily_sent_on"> It replaces the one sent {{ dateTime(target.doc.rx_pharmily_sent_on) }}.</template>
				</p>
				<ErrorNote v-if="dialogError" :text="dialogError" />
			</div>
			<template #actions>
				<div class="flex justify-end gap-2">
					<Button variant="ghost" @click="confirming = false">Back</Button>
					<Button variant="solid" :icon-left="step === 'submit' ? 'lucide-check' : 'lucide-send'" :loading="!!busy" :disabled="step === 'submit' && !deliverBy" @click="step === 'submit' ? submit() : send()">{{ step === "submit" ? "Submit" : "Send" }}</Button>
				</div>
			</template>
		</Dialog>
	</div>
</template>

<script setup>
import { computed, ref } from "vue";
import { useRouter } from "vue-router";
import { Badge, Button, Dialog, toast } from "frappe-ui";
import DateField from "@/components/DateField.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import LinkInput from "@/components/form/LinkInput.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { api, errorText } from "@/api";
import { date, dateTime, money, qty } from "@/format";

// openRfq: ?rfq=<id> (the till's Quote button): that RFQ's review opens once the list is in
const props = defineProps({ kind: { type: String, default: "open" }, currency: String, openRfq: String });
const emit = defineEmits(["count"]);
const router = useRouter();
const quote = props.kind === "open";
const rows = ref(null);
const canSubmit = ref(false);
const error = ref("");
const dialogError = ref("");
const busy = ref("");
const reviewing = ref(false);
const p = ref(null);
const lines = ref([]);
const confirming = ref(false);
const step = ref("");
const target = ref(null);
const deliverBy = ref(null);
const today = new Date().toISOString().slice(0, 10);

const picked = computed(() => lines.value.filter((l) => l.item_code));
const unpriced = computed(() => picked.value.filter((l) => !(Number(l.rate) > 0)).length);
const total = computed(() => picked.value.reduce((t, l) => t + (Number(l.qty) || 0) * (Number(l.rate) || 0), 0));

function state(r) {
	const d = r.doc;
	if (!d) return null;
	if (!quote) return d.docstatus === 0 ? { theme: "gray", label: "Draft order" } : { theme: "blue", label: d.status };
	if (d.docstatus === 0) return { theme: "gray", label: "Draft quote" };
	if (d.rx_pharmily_sent_on) return { theme: "green", label: `Sent ${dateTime(d.rx_pharmily_sent_on)}` };
	return { theme: "amber", label: "Submitted, not sent" };
}
function closes(deadline) {
	if (!deadline) return "";
	const ms = new Date(deadline) - new Date();
	if (Number.isNaN(ms)) return "";
	if (ms <= 0) return "closed";
	const h = Math.round(ms / 36e5);
	return h < 48 ? `closes in ${Math.max(h, 1)} h` : `closes in ${Math.round(h / 24)} days`;
}

async function load() {
	error.value = "";
	try {
		const r = await api("rx_ui.api.rxpharmily.rfqs", { kind: props.kind });
		rows.value = r.rows;
		canSubmit.value = r.can_submit;
		emit("count", r.rows.filter((x) => !x.doc || (quote && x.doc.docstatus === 1 && !x.doc.rx_pharmily_sent_on)).length);
	} catch (e) {
		error.value = errorText(e);
		if (rows.value === null) rows.value = [];
	}
}
load().then(() => {
	const r = props.openRfq && (rows.value || []).find((x) => String(x.id) === String(props.openRfq));
	if (r && !r.doc) review(r);
	else if (r?.doc && quote) router.push(`/f/quotation/${encodeURIComponent(r.doc.name)}`);
});
defineExpose({ load });

const findItem = (q) => api("rx_ui.api.items.search", { kind: "component", txt: q });

async function review(r) {
	busy.value = r.id + "review";
	error.value = "";
	try {
		p.value = await api("rx_pharmily.ui_api.rfq_preview", { kind: props.kind, rfq_id: r.id });
		lines.value = p.value.lines.map((l) => ({ ...l }));
		dialogError.value = "";
		reviewing.value = true;
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = "";
	}
}

async function create() {
	busy.value = "create";
	dialogError.value = "";
	try {
		const name = await api("rx_pharmily.ui_api.rfq_create", {
			kind: props.kind,
			rfq_id: p.value.rfq.id,
			lines: JSON.stringify(lines.value.map((l) => ({ rfq_item_id: l.rfq_item_id, item_code: l.item_code || null, qty: Number(l.qty) || 0, uom: l.uom, rate: Number(l.rate) || 0 }))),
		});
		reviewing.value = false;
		if (quote) {
			toast.success(`Draft quotation ${name} made`);
			load();
		} else {
			try {
				await api("rx_ui.api.rxpharmily.place_award", { name }); // on the person's branch, as the order form makes orders
			} catch (e) {
				toast.error(`${name} is made, but not on your branch yet: ${errorText(e)}`);
			}
			toast.success(`Draft sales order ${name} made`);
			router.push(`/f/sales_order/${encodeURIComponent(name)}`);
		}
	} catch (e) {
		dialogError.value = errorText(e);
	} finally {
		busy.value = "";
	}
}

function askSubmit(r) {
	target.value = r;
	step.value = "submit";
	deliverBy.value = r.doc.rx_pharmily_delivery_date || null;
	dialogError.value = "";
	confirming.value = true;
}
function askSend(r) {
	target.value = r;
	step.value = "send";
	dialogError.value = "";
	confirming.value = true;
}
async function submit() {
	busy.value = "submit";
	dialogError.value = "";
	try {
		await api("rx_ui.api.rxpharmily.submit_quotation", { name: target.value.doc.name, delivery_date: deliverBy.value });
		toast.success(`${target.value.doc.name} submitted: send it when ready`);
		confirming.value = false;
		load();
	} catch (e) {
		dialogError.value = errorText(e);
	} finally {
		busy.value = "";
	}
}
async function send() {
	busy.value = "send";
	dialogError.value = "";
	try {
		const got = await api("rx_pharmily.ui_api.send_quotation", { name: target.value.doc.name });
		toast.success(got?.replaced ? "Quote replaced on RxPharmily" : "Quote sent to RxPharmily");
		confirming.value = false;
		load();
	} catch (e) {
		dialogError.value = errorText(e);
	} finally {
		busy.value = "";
	}
}
</script>
