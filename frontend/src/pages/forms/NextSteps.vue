<!-- A placed order's Next step. A purchase order's steps (rx_ui.forms.purchase_order.steps)
     each open their own screen (action.to: Receive goods, Record supplier invoice, Pay
     supplier). A quotation's (rx_ui.forms.quotation.steps): Make sales order (action.run:
     its own call, then the screen of what it made). A confirmed Sales Order's (rx_setup.sell_steps, by the selling flow): how far
     it is (ordered, picked, delivered, invoiced), what's still missing for the stock and the
     accounts, the step to do (and the others), and what was made from it. A step that moves
     stock or bills is confirmed first, with its lines and total, then made and submitted.
     With a pick list waiting, the step that moves the stock asks to confirm it was picked
     and makes its document from it (the pick list then closes). -->
<template>
	<div class="mt-4 rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3" data-testid="next-steps">
		<div class="flex flex-wrap items-center justify-between gap-2">
			<div class="text-sm font-semibold text-ink-gray-9">{{ steps.finished ? "Done" : "Next step" }}</div>
			<div class="text-xs text-ink-gray-5">{{ steps.flow_label }}</div>
		</div>

		<!-- progress -->
		<ol class="mt-3 flex items-center gap-1 text-xs">
			<template v-for="(p, i) in steps.progress" :key="p.key">
				<li class="flex min-w-0 items-center gap-1.5" :class="p.done ? 'text-ink-gray-8' : 'text-ink-gray-5'">
					<span
						class="flex size-5 shrink-0 items-center justify-center rounded-full"
						:class="p.done ? 'bg-surface-green-2 text-ink-green-7' : p.bad ? 'bg-surface-red-2 text-ink-red-7' : partly(p) || p.status ? 'bg-surface-amber-2 text-ink-amber-7' : 'bg-surface-gray-2 text-ink-gray-5'"
					>
						<span v-if="p.done" class="lucide-check size-3" />
						<span v-else class="text-[10px] font-medium">{{ i + 1 }}</span>
					</span>
					<span class="truncate">{{ p.label }}<span v-if="partly(p)" class="text-ink-amber-7"> {{ Math.round(p.pct) }}%</span><span v-if="p.status" :class="p.bad ? 'text-ink-red-7' : 'text-ink-amber-7'"> · {{ p.status }}</span></span>
				</li>
				<li v-if="i < steps.progress.length - 1" class="h-px min-w-3 flex-1" :class="p.done ? 'bg-outline-gray-4' : 'bg-outline-gray-2'" aria-hidden="true" />
			</template>
		</ol>

		<p v-if="steps.note" class="mt-3 text-sm" :class="steps.finished ? 'text-ink-green-7' : NOTE_TONE[steps.note_tone] || 'text-ink-gray-6'">{{ steps.note }}</p>

		<div v-if="steps.actions.length" class="mt-3 flex flex-wrap gap-2">
			<Button
				v-for="(a, i) in steps.actions"
				:key="a.key"
				:variant="(i === 0 && !steps.finished) || a.primary ? 'solid' : 'subtle'"
				size="md"
				:icon-left="ICONS[a.icon]"
				:title="a.hint"
				:loading="busy === a.key"
				@click="start(a)"
			>{{ a.label }}</Button>
		</div>

		<ul v-if="steps.docs.length" class="mt-3 divide-y divide-outline-gray-1 border-t border-outline-gray-1 text-sm">
			<li v-for="d in steps.docs" :key="d.name" class="flex items-center gap-3 py-2">
				<span class="w-24 shrink-0 text-ink-gray-5">{{ d.label }}</span>
				<RouterLink v-if="d.to" :to="d.to" class="min-w-0 flex-1 truncate font-medium text-ink-gray-8 hover:underline">{{ d.name }}</RouterLink>
				<a v-else :href="d.href" target="_blank" rel="noopener" class="min-w-0 flex-1 truncate font-medium text-ink-gray-8 hover:underline">{{ d.name }}</a>
				<span v-if="d.rider" class="hidden text-xs text-ink-gray-5 sm:inline">rider: {{ d.rider.status.toLowerCase() }}</span>
				<Badge :theme="tone(d)" size="sm" :label="d.docstatus === 0 ? 'Draft' : d.status" />
			</li>
		</ul>
	</div>

	<Dialog v-model:open="open" :title="act?.label || ''" size="lg">
		<p class="mb-3 text-sm text-ink-gray-6">{{ act?.hint }}</p>
		<RxLoader v-if="!pv && !error" compact />
		<template v-if="pv">
			<table class="w-full text-sm">
				<thead class="text-xs text-ink-gray-5">
					<tr>
						<th class="py-1 text-left font-normal">Item</th>
						<th class="py-1 text-right font-normal">Qty</th>
						<th v-if="pv.total != null" class="py-1 text-right font-normal">Amount</th>
					</tr>
				</thead>
				<tbody class="divide-y divide-outline-gray-1">
					<tr v-for="(l, i) in pv.lines" :key="i">
						<td class="py-1.5 pr-2">
							<div class="text-ink-gray-8">{{ l.item_name }}</div>
							<div v-if="l.short" class="text-xs text-ink-red-7">Only {{ qty(l.on_shelf) }} on the shelf in {{ l.warehouse }}</div>
						</td>
						<td class="py-1.5 text-right tabular-nums">{{ qty(l.qty) }} <span class="text-xs text-ink-gray-5">{{ l.uom }}</span></td>
						<td v-if="pv.total != null" class="py-1.5 text-right tabular-nums">{{ money(l.amount, pv.currency) }}</td>
					</tr>
				</tbody>
			</table>
			<div v-if="pv.total != null" class="mt-2 flex justify-between border-t border-outline-gray-1 pt-2 text-sm font-medium text-ink-gray-9">
				<span>Total (with tax)</span><span class="tabular-nums">{{ money(pv.total, pv.currency) }}</span>
			</div>
			<!-- the order's pick list: confirmed by this step, so none is left open -->
			<label v-if="pv.pick_list?.draft" class="mt-3 flex items-start gap-2 rounded-6 border border-outline-amber-2 bg-surface-amber-1 px-3 py-2.5 text-sm text-ink-amber-8">
				<input v-model="picked" type="checkbox" class="mt-0.5 rounded-2" data-testid="picked" />
				<span>Everything on pick list <b>{{ pv.pick_list.name }}</b> was picked. It's confirmed now, and these lines come from it. If a pick was short or another batch was taken, <RouterLink :to="`/pick-lists/${encodeURIComponent(pv.pick_list.name)}`" class="font-medium underline">change the pick list</RouterLink> first.</span>
			</label>
			<p v-else-if="pv.pick_list" class="mt-3 text-sm text-ink-gray-6">From pick list {{ pv.pick_list.name }}.</p>
			<p v-if="pv.short" class="mt-3 text-sm text-ink-red-7">
				Not enough on the shelf for all of it. Issue part of it from the desk, or move stock in first.
				<a :href="deskUrl" class="font-medium underline">Open the order in the desk</a>
			</p>
		</template>
		<ErrorNote v-if="error" :text="error" class="mt-3" />
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="open = false">Cancel</Button>
				<Button variant="solid" :icon-left="act ? ICONS[act.icon] : undefined" :loading="!!busy" :disabled="!pv || pv.short || (pv.pick_list?.draft && !picked)" @click="go()">{{ confirmLabel }}</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, ref } from "vue";
import { Badge, Button, Dialog, toast } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import RxLoader from "@/components/RxLoader.vue";
import { api, errorText } from "@/api";
import { useRouter } from "vue-router";
import { money, qty } from "@/format";
// a note that needs an eye: amber (soon: act), red (wrong)
const NOTE_TONE = { amber: "font-medium text-ink-amber-7", red: "font-medium text-ink-red-7" };

const props = defineProps({ order: { type: String, required: true }, steps: { type: Object, required: true }, deskUrl: String });
const emit = defineEmits(["updated"]);
const router = useRouter();
const open = ref(false);
const act = ref(null);
const pv = ref(null);
const error = ref("");
const busy = ref("");
const picked = ref(false); // the step's pick list was picked (confirmed with the step)

// written out whole so the icon plugin finds them
const ICONS = {
	receipt: "lucide-receipt",
	truck: "lucide-truck",
	"package-check": "lucide-package-check",
	bike: "lucide-bike",
	"list-checks": "lucide-list-checks",
	"package-open": "lucide-package-open",
	"file-text": "lucide-file-text",
	banknote: "lucide-banknote",
	"hand-coins": "lucide-hand-coins",
	"clipboard-list": "lucide-clipboard-list",
};
// waiting on money or billing: amber; overdue: red; done: green
const tone = (d) => (d.docstatus === 0 || d.status === "Closed" ? "gray" : /overdue/i.test(d.status) ? "red" : /unpaid|partly|to bill|return/i.test(d.status) ? "amber" : "green");
const partly = (p) => !p.done && p.pct > 0;
const confirmLabel = computed(() => ({ invoice: "Invoice and issue", deliver: "Issue goods", bill: "Invoice", pick: "Make pick list" })[act.value?.key] || "Confirm");

async function start(a) {
	if (a.to) return router.push(a.to); // a step done on its own screen (a purchase order's Receive, Pay…)
	if (a.run) return runOwn(a); // a step with its own call that opens what it made (a quotation's Make sales order)
	if (a.key === "rider" || (a.key === "pick" && a.label.startsWith("Print"))) return go(a); // nothing to check first
	act.value = a;
	pv.value = null;
	picked.value = false;
	error.value = "";
	open.value = true;
	try {
		pv.value = await api("rx_ui.api.sell_steps.preview", { order: props.order, step: a.key });
	} catch (e) {
		error.value = errorText(e);
	}
}

async function runOwn(a) {
	busy.value = a.key;
	try {
		const r = await api(a.run, a.args || {});
		toast.success(`${r.name} made: check it, then confirm`);
		router.push(r.to);
	} catch (e) {
		toast.error(errorText(e));
	} finally {
		busy.value = "";
	}
}

async function go(a = act.value) {
	busy.value = a.key;
	error.value = "";
	// the print view opens in a tab of its own: opened now, while the click still counts
	const tab = a.key === "pick" ? window.open("about:blank", "_blank") : null;
	try {
		const r = await api("rx_ui.api.sell_steps.run", { order: props.order, step: a.key, picked: picked.value ? 1 : 0 });
		const m = r.made;
		if (tab && m.print_url) tab.location = m.print_url;
		toast.success(a.key === "rider" ? `Delivery ${m.name} made for ${m.source}` : m.pick_list ? `${m.name} done, pick list ${m.pick_list} closed` : `${m.name} done`);
		open.value = false;
		emit("updated", r.view);
	} catch (e) {
		tab?.close();
		if (open.value) error.value = errorText(e);
		else toast.error(errorText(e));
	} finally {
		busy.value = "";
	}
}
</script>
