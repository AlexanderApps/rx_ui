<!-- /invoice-imports/<name>: a supplier's invoice, read and matched (Rx Stock's invoice
     import), to review: the supplier, invoice no. and date, then each line, their wording
     beside our item (or the items it could be, or a new one), quantity, unit, price, batch and
     expiry, and the checks (red ones stop approving). Check again works the checks out afresh.
     Approve makes what the purchasing flow needs: the order (one of theirs, or made from the
     invoice), then a draft delivery that opens in Receive purchase to check and receive.
     While a PDF or photo is being read, the page waits for it. -->
<template>
	<PageTop :desk="d?.desk_url || ''" desk-title="The whole import, and teaching the columns of an unusual layout" :title="title" :subtitle="subtitle" :crumbs="[{ label: 'Import supplier invoice', to: '/invoice-imports' }]">
		<template v-if="d?.file" #actions>
			<a :href="d.file" target="_blank" rel="noopener"><Button variant="subtle" size="sm" icon-left="lucide-paperclip">Their invoice</Button></a>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1100px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<DetailSkeleton v-if="!d && !error" :heading="false" :fields="3" :lines="5" />

		<section v-else-if="d && (d.status === 'Reading' || d.status === 'Draft')" class="mx-auto max-w-md pt-8 text-center">
			<RxLoader v-if="d.status === 'Reading'" compact />
			<h2 class="mt-3 text-base font-medium text-ink-gray-9">{{ d.status === "Reading" ? "Reading the invoice…" : "Not read yet" }}</h2>
			<p class="mt-1 text-sm text-ink-gray-6">{{ d.status === "Reading" ? "A PDF or photo takes a minute. You can leave: it carries on." : d.warnings.join(" ") || "Open it in the desk to read it again." }}</p>
		</section>

		<template v-else-if="d">
			<!-- what approving made: the delivery to check and receive first -->
			<section v-if="d.docs.length" class="mb-4 rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3">
				<div class="flex flex-wrap items-center gap-3">
					<span class="size-5" :class="d.status === 'Approved' ? 'lucide-circle-check text-ink-green-7' : 'lucide-clock text-ink-amber-7'" />
					<div class="min-w-0 flex-1 text-sm text-ink-gray-8">
						<template v-if="d.status === 'Waiting for Order Approval'">Order {{ d.purchase_order }} waits for approval: once it's approved the delivery is made.</template>
						<template v-else-if="toReceive">Delivery <span class="font-medium">{{ toReceive.name }}</span> is ready: check the quantities and batches, then receive it.</template>
						<template v-else>Made from this invoice.</template>
					</div>
					<Button v-if="d.status === 'Waiting for Order Approval' && d.can_approve_order" variant="solid" size="sm" icon-left="lucide-check" :loading="busy === 'order'" @click="approveOrder">Approve the order</Button>
					<RouterLink v-if="toReceive" :to="toReceive.to"><Button variant="solid" size="sm" icon-left="lucide-package-check">Check and receive</Button></RouterLink>
				</div>
				<div class="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs">
					<RouterLink v-for="x in d.docs" :key="x.name" :to="x.to" class="text-ink-gray-6 hover:text-ink-gray-9 hover:underline">
						{{ x.label }} {{ x.name }} <span class="text-ink-gray-4">· {{ x.docstatus === 0 ? "draft" : (x.state || "").toLowerCase() }}</span>
					</RouterLink>
				</div>
			</section>
			<section v-else-if="d.status === 'Rejected'" class="mb-4 rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3 text-sm text-ink-gray-6">Rejected: nothing made from it.</section>

			<!-- the invoice's header -->
			<section class="mb-4 grid gap-3 rounded-6 border border-outline-gray-1 bg-surface-base p-4 @2xl:grid-cols-4">
				<div class="@2xl:col-span-2">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Supplier <span v-if="d.editable" class="text-ink-red-6">*</span></span>
					<LinkInput v-if="d.editable" v-model="head.supplier" :display="d.supplier_name" :search="findSupplier" label="Supplier" placeholder="Choose the supplier" />
					<div v-else class="text-sm text-ink-gray-9">{{ d.supplier_name || d.supplier || "—" }}</div>
					<div v-if="d.editable && !head.supplier && d.supplier_text" class="mt-1 text-xs text-ink-gray-6">Read as “{{ d.supplier_text }}”.</div>
				</div>
				<div v-if="d.purchase_order && !d.docs.length" class="text-xs text-ink-gray-6 @2xl:col-span-4 @2xl:-mt-1 @2xl:order-last">For order <RouterLink :to="`/f/purchase_order/${encodeURIComponent(d.purchase_order)}`" class="font-medium text-ink-gray-8 hover:underline">{{ d.purchase_order }}</RouterLink></div>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Invoice no.</span>
					<input v-if="d.editable" v-model="head.invoice_no" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" />
					<div v-else class="text-sm text-ink-gray-9">{{ d.invoice_no || "—" }}</div>
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Invoice date</span>
					<DateField v-if="d.editable" v-model="head.invoice_date" height="9" />
					<div v-else class="text-sm text-ink-gray-9">{{ d.invoice_date ? date(d.invoice_date) : "—" }}</div>
				</label>
			</section>
			<div v-if="d.warnings.length" class="mb-4 space-y-1 rounded-6 bg-surface-amber-1 px-4 py-2.5 text-sm text-ink-amber-8">
				<div v-for="w in d.warnings" :key="w" class="flex gap-2"><span class="lucide-triangle-alert mt-0.5 size-4 shrink-0" />{{ w }}</div>
			</div>

			<!-- where it stands, at a glance: its status, then what's fine and what needs you -->
			<div class="mb-2 flex flex-wrap items-center gap-2 text-xs">
				<Badge :theme="statusTheme(STATUS[d.status] || d.status)" :label="STATUS_LABEL[d.status] || d.status" />
				<template v-if="d.editable && lines.length">
					<span class="text-ink-gray-5">{{ lines.length }} {{ lines.length === 1 ? "line" : "lines" }}:</span>
					<Badge v-if="tally.known" theme="green" :label="`${tally.known} known`" />
					<Badge v-if="tally.check" theme="amber" :label="`${tally.check} to check`" />
					<Badge v-if="tally.noItem" theme="red" :label="`${tally.noItem} ${tally.noItem === 1 ? 'needs an item' : 'need an item'}`" />
					<Badge v-if="tally.other" theme="red" :label="`${tally.other} with a problem`" />
				</template>
				<ItemCount :lines="lines" class="ms-auto" />
			</div>
			<!-- the lines -->
			<ul class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<li v-for="l in lines" :key="l.name" class="px-4 py-3" :class="edge(l)" :data-rx-problem="bad(l) ? '' : undefined">
					<div class="flex items-start gap-2">
						<div class="min-w-0 flex-1 text-xs text-ink-gray-5">
							{{ l.idx }}. Their line <span class="text-ink-gray-8">“{{ l.description }}”</span>{{ l.supplier_code ? ` (their code ${l.supplier_code})` : "" }}{{ l.line_total ? ` · ${money(l.line_total, d.currency)} on the invoice` : "" }}
							<span v-if="l.read_item && l.item_code === l.read_item" class="ms-1 inline-flex items-center gap-1 font-medium" :class="weak(l) ? 'text-ink-amber-7' : HOW[l.matched_by] ? 'text-ink-green-7' : 'text-ink-gray-5'">
								<span :class="weak(l) ? 'lucide-circle-alert' : 'lucide-check'" class="size-3.5" aria-hidden="true" />{{ matchedHow(l) }}{{ weak(l) ? ": check it's the right item" : "" }}
							</span>
						</div>
						<button v-if="d.editable" type="button" class="-me-1 -mt-1 grid size-7 shrink-0 place-items-center rounded-4 text-ink-gray-5 hover:bg-surface-gray-2 hover:text-ink-red-7" :aria-label="`Leave line ${l.idx} out`" @click="dropLine(l)">
							<span class="lucide-trash-2 size-4" />
						</button>
					</div>

					<template v-if="d.editable">
						<div class="mt-2 grid grid-cols-3 gap-2 @2xl:grid-cols-[minmax(0,1fr)_5.5rem_7rem_7rem]">
							<LinkInput class="col-span-3 @2xl:col-span-1" v-model="l.item_code" :display="l.item_name" :search="findItem" :label="`Item for line ${l.idx}`" placeholder="Choose our item" @update:model-value="(v, label) => (l.item_name = label || v)" />
							<input v-model.number="l.qty" type="number" inputmode="decimal" min="0" step="any" class="h-9 rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-right text-sm tabular-nums" :aria-label="`Quantity, line ${l.idx}`" />
							<Choice v-if="l.uoms.length > 1" v-model="l.uom" :options="l.uoms" :label="`Unit, line ${l.idx}`" placeholder="Unit" />
							<div v-else class="flex h-9 items-center px-1 text-sm text-ink-gray-6">{{ l.uom || l.uoms[0] || "" }}</div>
							<div class="relative">
								<input v-model.number="l.rate" type="number" inputmode="decimal" min="0" step="any" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base pe-2.5 ps-8 text-right text-sm tabular-nums" :aria-label="`Price, line ${l.idx}`" />
								<span class="pointer-events-none absolute inset-y-0 start-2.5 flex items-center text-xs text-ink-gray-5">@</span>
							</div>
						</div>
						<!-- no item yet: the ones it could be, or a new item -->
						<div v-if="!l.item_code && (l.candidates.length || d.can_create_item)" class="mt-2 flex flex-wrap items-center gap-1.5 text-xs">
							<span v-if="l.candidates.length" class="text-ink-gray-5">Could be</span>
							<button v-for="c in l.candidates" :key="c.value" type="button" class="rounded-full border border-outline-gray-2 px-2 py-0.5 text-ink-gray-7 hover:border-outline-gray-3 hover:text-ink-gray-9" :title="c.description" @click="(l.item_code = c.value), (l.item_name = c.label)">{{ c.label }}<span v-if="c.score" class="ms-1 tabular-nums text-ink-gray-5">{{ c.score }}</span></button>
							<button v-if="d.can_create_item" type="button" class="font-medium text-ink-gray-7 underline underline-offset-2 hover:text-ink-gray-9" @click="newItem(l)">New item from this line</button>
						</div>
						<div class="mt-2 grid grid-cols-2 gap-2 @2xl:max-w-md">
							<input v-model="l.batch_no" class="h-9 rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm uppercase placeholder:normal-case" placeholder="Batch no." :aria-label="`Batch, line ${l.idx}`" autocapitalize="characters" />
							<DateField v-model="l.expiry_date" height="9" placeholder="Expiry" />
						</div>
					</template>
					<div v-else class="mt-1 text-sm text-ink-gray-9">
						{{ l.item_name || "No item" }} · {{ qty(l.qty) }} {{ l.uom }} × {{ money(l.rate, d.currency) }}
						<span v-if="l.batch_no" class="text-xs text-ink-gray-5"> · batch {{ l.batch_no }}{{ l.expiry_date ? `, exp ${date(l.expiry_date)}` : "" }}</span>
					</div>

					<div class="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs">
						<span v-if="l.qty && l.rate" class="tabular-nums text-ink-gray-6">{{ money(l.qty * l.rate, d.currency) }}</span>
						<Badge v-for="c in l.checks" :key="c.text" size="sm" :theme="c.blocking ? 'red' : 'amber'" :label="c.text" />
					</div>
				</li>
			</ul>
			<div v-if="!lines.length" class="rounded-6 border border-dashed border-outline-gray-3 px-4 py-6 text-center text-sm text-ink-gray-5">No lines left.</div>

			<div v-if="d.editable" class="sticky bottom-0 mt-4 flex flex-wrap items-center gap-2 border-t border-outline-gray-1 bg-surface-base px-1 py-3">
				<div class="me-auto text-sm text-ink-gray-7">
					{{ lines.length }} {{ lines.length === 1 ? "line" : "lines" }} · <span class="text-base font-semibold tabular-nums text-ink-gray-9">{{ money(total, d.currency) }}</span>
					<span v-if="dirty" class="text-ink-gray-5"> (before checking again)</span>
				</div>
				<FixBadge :count="toFix" :title="why" />
				<Button variant="ghost" theme="red" size="md" icon-left="lucide-x" :loading="busy === 'reject'" :disabled="!!busy" @click="reject">Reject</Button>
				<Button variant="subtle" size="md" icon-left="lucide-refresh-cw" :loading="busy === 'save'" :disabled="!!busy" @click="save">Check again</Button>
				<span :title="why" class="inline-flex"><Button variant="solid" size="md" icon-left="lucide-check" :loading="busy === 'approve'" :disabled="!!busy || !head.supplier || !lines.length" @click="startApprove">Approve</Button></span>
			</div>
		</template>
	</div>

	<!-- approving: the order it goes against, when the purchasing flow needs one -->
	<Dialog v-model:open="choosing" title="Which order is it for?" size="md">
		<div v-if="d?.flow" class="space-y-3">
			<p class="text-sm text-ink-gray-6">{{ d.flow.steps }}</p>
			<div v-if="d.flow.orders.length" class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1">
				<label v-for="o in d.flow.orders" :key="o.name" class="flex cursor-pointer items-start gap-3 px-3 py-2.5 hover:bg-surface-gray-1">
					<input v-model="pick" type="radio" name="rx-ii-order" :value="o.name" class="mt-1" />
					<span class="min-w-0 flex-1 text-sm">
						<span class="font-medium text-ink-gray-9">{{ o.name }}</span>
						<span class="text-ink-gray-6"> · {{ date(o.date) }} · {{ money(o.grand_total, d.currency) }}</span>
						<span class="block text-xs text-ink-gray-5">{{ o.matched ? `${o.matched} of the invoice's items on it` : "The order it was started from" }} · {{ o.state }}</span>
					</span>
				</label>
			</div>
			<p v-else class="text-sm text-ink-gray-7">{{ d.supplier_name || head.supplier }} has no open order with these items.</p>
			<label class="flex cursor-pointer items-center gap-3 rounded-6 border border-outline-gray-1 px-3 py-2.5 text-sm hover:bg-surface-gray-1">
				<input v-model="pick" type="radio" name="rx-ii-order" value="__new" />
				<span class="text-ink-gray-9">Make an order from this invoice</span>
			</label>
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="choosing = false">Cancel</Button>
				<Button variant="solid" icon-left="lucide-check" :loading="busy === 'approve'" :disabled="!pick" @click="approve">Approve</Button>
			</div>
		</template>
	</Dialog>

	<!-- a new item from a line nothing matched -->
	<Dialog v-model:open="making" title="New item from the line" size="sm">
		<div class="space-y-3">
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Name</span>
				<input v-model="item.name" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" />
			</label>
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Item group</span>
				<Choice v-model="item.group" :options="opts.groups" label="Item group" placeholder="Choose the group" />
			</label>
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Stock unit</span>
				<Choice v-model="item.uom" :options="opts.uoms" label="Stock unit" placeholder="Choose the unit" />
			</label>
			<p class="text-xs text-ink-gray-5">Bought and stocked, with batches and expiry. The rest of it (prices, barcodes) in Items.</p>
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="making = false">Cancel</Button>
				<Button variant="solid" icon-left="lucide-plus" :loading="busy === 'item'" :disabled="!item.name.trim() || !item.group || !item.uom" @click="makeItem">Create item</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, onBeforeUnmount, reactive, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { Badge, Button, Dialog, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import DateField from "@/components/DateField.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import FixBadge from "@/components/FixBadge.vue";
import ItemCount from "@/components/ItemCount.vue";
import { statusTheme } from "@/status";
import LinkInput from "@/components/form/LinkInput.vue";
import PageTop from "@/components/PageTop.vue";
import RxLoader from "@/components/RxLoader.vue";
import DetailSkeleton from "@/components/skeletons/DetailSkeleton.vue";
import { api, errorText } from "@/api";
import { date, money, qty } from "@/format";
import { confirmAction, useLeaveGuard } from "@/leave";

const M = "rx_ui.api.invoice_imports.";
const props = defineProps({ name: String });
const router = useRouter();
const d = ref(null);
const lines = ref([]);
const dropped = ref([]); // row names left out, sent with the next save
const head = reactive({ supplier: null, invoice_no: "", invoice_date: null });
const error = ref("");
const busy = ref("");
const saved = ref("");
const choosing = ref(false);
const pick = ref(null);
const making = ref(false);
const target = ref(null);
const item = reactive({ name: "", group: null, uom: null });
const opts = reactive({ groups: [], uoms: [] });
let timer = null;

const STATUS = { "Needs Review": "to review", "Waiting for Order Approval": "order to approve" };
const title = computed(() => (d.value ? d.value.supplier_name || d.value.supplier_text || "Supplier invoice" : "Supplier invoice"));
const subtitle = computed(() => (d.value ? [d.value.invoice_no ? `Invoice ${d.value.invoice_no}` : null, d.value.name, STATUS[d.value.status] || d.value.status.toLowerCase()].filter(Boolean).join(" · ") : ""));
const total = computed(() => lines.value.reduce((a, l) => a + (Number(l.qty) || 0) * (Number(l.rate) || 0), 0));
const bad = (l) => !l.item_code || l.checks.some((c) => c.blocking);
const blocked = computed(() => lines.value.filter(bad).length);
// a line's left edge: red to fix, amber a loose match to check
const edge = (l) => (bad(l) ? "rx-edge-red rx-tint-red" : weak(l) ? "rx-edge-amber" : "");
const tally = computed(() => {
	const t = { known: 0, check: 0, noItem: 0, other: 0 };
	for (const l of lines.value) {
		if (!l.item_code) t.noItem++;
		else if (l.checks.some((c) => c.blocking)) t.other++;
		else if (weak(l)) t.check++;
		else t.known++;
	}
	return t;
});
const toFix = computed(() => blocked.value + (head.supplier ? 0 : 1));
// why Approve waits, in a line (its tooltip and the "to fix" badge's)
const why = computed(() => {
	const bits = [];
	if (!head.supplier) bits.push("choose the supplier");
	const first = lines.value.find(bad);
	if (first) bits.push(first.item_code ? `fix line ${first.idx} (${first.checks.find((c) => c.blocking)?.text})` : `choose an item for line ${first.idx}`);
	if (!bits.length) return undefined;
	const s = bits.join(", and ");
	return s[0].toUpperCase() + s.slice(1);
});
const STATUS_LABEL = { "Needs Review": "To review", "Waiting for Order Approval": "Order to approve" };
const toReceive = computed(() => (d.value?.docs || []).find((x) => x.receive));
const picks = () => JSON.stringify([head, dropped.value, lines.value.map((l) => [l.name, l.item_code, l.qty, l.uom, l.rate, l.batch_no, l.expiry_date])]);
const dirty = computed(() => !!d.value?.editable && picks() !== saved.value);

// how a line found its item, in words: their code (the supplier's, or the item's supplier part
// number), their wording chosen before (for this supplier, or for another and one item only),
// else how alike their wording and the item's name are
const HOW = { "supplier code": "by their code", code: "by their code", alias: "as last time", alias_shared: "as approved before" };
function matchedHow(l) {
	if (HOW[l.matched_by]) return HOW[l.matched_by];
	return l.confidence && l.confidence < 100 ? `${Math.round(l.confidence)}% match` : "matched";
}
// a loose match (by wording, under 95%): said in amber, to be checked
const weak = (l) => !HOW[l.matched_by] && !!l.confidence && l.confidence < 95;
const findSupplier = (txt) => api(M + "suppliers", { txt });
const findItem = (txt) => api(M + "items", { txt });

function load(v) {
	d.value = v;
	lines.value = v.lines.map((l) => ({ ...l, read_item: l.item_code, uom: l.uom || l.uoms[0] || null }));
	dropped.value = [];
	Object.assign(head, { supplier: v.supplier || null, invoice_no: v.invoice_no || "", invoice_date: v.invoice_date || null });
	saved.value = picks();
	clearTimeout(timer);
	if (v.status === "Reading") timer = setTimeout(refresh, 3000);
}

const payload = () => ({
	name: d.value.name,
	header: { supplier: head.supplier || null, invoice_no: head.invoice_no || null, invoice_date: head.invoice_date || null },
	lines: [
		...lines.value.map((l) => ({ name: l.name, item_code: l.item_code || null, qty: Number(l.qty) || 0, uom: l.uom || null, rate: Number(l.rate) || 0, batch_no: (l.batch_no || "").trim().toUpperCase() || null, expiry_date: l.expiry_date || null })),
		...dropped.value.map((n) => ({ name: n, remove: 1 })),
	],
});

async function run(kind, method, args, ok) {
	busy.value = kind;
	error.value = "";
	try {
		const v = await api(method, args);
		load(v);
		if (ok) toast.success(ok);
		return v;
	} catch (e) {
		error.value = errorText(e);
		window.scrollTo({ top: 0 });
		return null;
	} finally {
		busy.value = "";
	}
}

const save = () => run("save", M + "save", payload(), "Checked again");

function dropLine(l) {
	lines.value = lines.value.filter((x) => x !== l);
	dropped.value.push(l.name);
}

// Approve: straight away when the flow needs no order; else choose the order first
function startApprove() {
	if (d.value.flow?.order) {
		const first = d.value.flow.orders.find((o) => o.name === d.value.purchase_order) || d.value.flow.orders[0];
		pick.value = first ? first.name : "__new";
		choosing.value = true;
		return;
	}
	approve();
}

async function approve() {
	const args = { ...payload() };
	if (d.value.flow?.order) {
		if (pick.value === "__new") args.create_order = 1;
		else args.purchase_order = pick.value;
	}
	const v = await run("approve", M + "approve", args);
	choosing.value = false;
	if (!v) return;
	if (v.status === "Waiting for Order Approval") toast.info("Order sent for approval: the delivery is made once it's approved");
	else if (v.made?.receive) {
		toast.success(`Delivery ${v.made.name} made: check it and receive`);
		router.push(v.made.to);
	} else if (v.made) toast.success(`${v.made.doctype} ${v.made.name} made`);
}

const approveOrder = () => run("order", M + "approve_order", { name: d.value.name }, "Order approved");

async function reject() {
	if (await confirmAction("Reject this invoice?", "Nothing is made from it. It stays in the list.", "Reject")) run("reject", M + "reject", { name: d.value.name }, "Rejected");
}

async function newItem(l) {
	target.value = l;
	item.name = l.description || "";
	if (!opts.groups.length) {
		try {
			const o = await api(M + "item_options");
			Object.assign(opts, { groups: o.groups, uoms: o.uoms });
			item.group = item.group || o.group;
			item.uom = item.uom || o.uom;
		} catch (e) {
			error.value = errorText(e);
			return;
		}
	}
	making.value = true;
}

async function makeItem() {
	const v = await run("item", M + "create_item", { ...payload(), row: target.value.name, item_name: item.name, item_group: item.group, stock_uom: item.uom }, "Item created");
	if (v) making.value = false;
}

async function refresh() {
	try {
		load(await api(M + "get", { name: props.name }));
	} catch (e) {
		error.value = errorText(e);
	}
}

useLeaveGuard(() => dirty.value && !busy.value);
onBeforeUnmount(() => clearTimeout(timer));
watch(() => props.name, refresh, { immediate: true });
</script>
