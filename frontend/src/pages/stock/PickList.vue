<!-- /pick-lists/<name> (rx_ui.api.pick_lists): one pick list. Each line: the item, where it
     is (warehouse, areas), the batch and how much was asked. A draft is changed as the picker
     found the shelf: the quantity picked (0 takes the line off: delivered short) and the
     batch taken; then Save, Print, Confirm picked (a sales order's), Confirm picked & send (a
     transfer's: sends exactly what was picked) or Discard. Either is also confirmed by the
     next step on its order or transfer. -->
<template>
	<PageTop :title="d ? d.source.who || d.name : 'Pick list'" :subtitle="d ? `${d.name} · ${d.source.kind}${d.source.names.length ? ` ${d.source.names.join(', ')}` : ''}` : ''" :crumbs="[{ label: 'Pick lists', to: '/pick-lists' }]">
		<template v-if="d" #actions>
			<a :href="d.print_url" target="_blank" rel="noopener"><Button variant="ghost" size="sm" icon-left="lucide-printer">Print</Button></a>
			<a :href="d.desk_url"><Button variant="ghost" size="sm" icon-left="lucide-external-link">In the desk</Button></a>
		</template>
		<template v-if="d" #mobile>
			<a :href="d.print_url" target="_blank" rel="noopener"><Button variant="ghost" size="md" icon="lucide-printer" label="Print" /></a>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<DetailSkeleton v-if="!d && !error" :heading="false" :fields="0" :lines="6" />
		<template v-else-if="d">
			<section class="mb-3 flex flex-wrap items-center gap-2 rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3 text-sm">
				<Badge :theme="d.state === 'Draft' ? 'amber' : d.state === 'Completed' ? 'green' : 'blue'" :label="d.state === 'Draft' ? 'To pick' : d.state === 'Open' ? 'Picked' : d.state" />
				<span class="min-w-0 flex-1 text-ink-gray-6">
					<template v-if="d.state === 'Draft'">Change what was picked, then save. {{ d.purpose === "Delivery" ? "It's confirmed here or by the order's next step." : "Then confirm and send: exactly what's picked is sent." }}</template>
					<template v-else-if="d.state === 'Open'">Picked: waiting to be delivered.</template>
					<template v-else>{{ d.state }}.</template>
				</span>
				<RouterLink v-if="d.source.to" :to="d.source.to" class="font-medium text-ink-gray-8 underline underline-offset-2">{{ d.purpose === "Delivery" ? "The order" : "The request" }}</RouterLink>
			</section>

			<ul class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<li v-for="l in lines" :key="l.name" class="flex flex-wrap items-center gap-x-3 gap-y-2 px-4 py-3" :class="{ 'opacity-60': d.can_edit && !Number(l.picked) }">
					<div class="min-w-0 flex-1 basis-56">
						<div class="truncate text-sm font-medium text-ink-gray-9">{{ l.item_name }}</div>
						<div class="truncate text-xs text-ink-gray-5">{{ [l.item_code, l.warehouse, l.areas].filter(Boolean).join(" · ") }}</div>
						<div v-if="d.can_edit && !Number(l.picked)" class="text-xs text-ink-amber-8">Not picked: comes off the list on save</div>
					</div>
					<template v-if="d.can_edit">
						<select v-if="l.has_batch" v-model="l.batch_no" class="h-8 max-w-[14rem] rounded-4 border border-outline-gray-2 bg-surface-base px-2 text-sm" :aria-label="`Batch of ${l.item_name}`" @change="dirty = true">
							<option v-for="b in batchOptions(l)" :key="b.batch_no" :value="b.batch_no">{{ b.batch_no }}{{ b.expiry ? ` · exp ${date(b.expiry)}` : "" }} · {{ qty(b.qty) }}</option>
						</select>
						<div class="flex items-center gap-1">
							<button class="grid size-8 place-items-center rounded-4 border border-outline-gray-2 text-ink-gray-7 hover:bg-surface-gray-2" aria-label="Less" @click="step(l, -1)"><span class="lucide-minus size-4" /></button>
							<input v-model.number="l.picked" type="number" inputmode="decimal" min="0" :max="l.qty" class="h-8 w-16 rounded-4 border border-outline-gray-2 bg-surface-base text-center text-sm tabular-nums" :aria-label="`Picked of ${l.item_name}`" @input="dirty = true" />
							<button class="grid size-8 place-items-center rounded-4 border border-outline-gray-2 text-ink-gray-7 hover:bg-surface-gray-2" aria-label="More" @click="step(l, 1)"><span class="lucide-plus size-4" /></button>
						</div>
						<span class="w-24 text-right text-xs text-ink-gray-5">of {{ qty(l.qty) }} {{ l.uom }}</span>
					</template>
					<template v-else>
						<span v-if="l.batch_no" class="text-xs text-ink-gray-6">batch {{ l.batch_no }}</span>
						<span class="text-sm tabular-nums text-ink-gray-8">{{ qty(l.picked) }} <span class="text-xs text-ink-gray-5">of {{ qty(l.qty) }} {{ l.uom }}</span></span>
					</template>
				</li>
			</ul>

			<div v-if="d.can_edit || d.can_confirm || d.can_send || d.can_discard" class="mt-4 flex flex-wrap items-center gap-2">
				<Button v-if="d.can_edit" variant="solid" size="md" icon-left="lucide-save" :loading="busy === 'save'" :disabled="!dirty || !!busy" @click="save">Save picks</Button>
				<Button v-if="d.can_confirm" :variant="dirty ? 'subtle' : 'solid'" size="md" icon-left="lucide-check" :loading="busy === 'confirm'" :disabled="dirty || !!busy" :title="dirty ? 'Save the picks first' : ''" @click="confirm">Confirm picked</Button>
				<Button v-if="d.can_send" :variant="dirty ? 'subtle' : 'solid'" size="md" icon-left="lucide-send" :loading="busy === 'send'" :disabled="dirty || !!busy" :title="dirty ? 'Save the picks first' : 'Sends exactly what was picked'" @click="send">Confirm picked &amp; send</Button>
				<Button v-if="d.can_discard" variant="ghost" size="md" icon-left="lucide-trash-2" class="ms-auto text-ink-red-7" :loading="busy === 'discard'" :disabled="!!busy" @click="discard">Discard</Button>
			</div>
		</template>
	</div>
</template>

<script setup>
import { ref } from "vue";
import { useRouter } from "vue-router";
import { Badge, Button, toast } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import DetailSkeleton from "@/components/skeletons/DetailSkeleton.vue";
import { api, errorText } from "@/api";
import { refreshCounts } from "@/boot";
import { useLeaveGuard } from "@/leave";
import { date, qty } from "@/format";

const props = defineProps({ name: String });
const router = useRouter();
const name = decodeURIComponent(props.name);
const d = ref(null);
const lines = ref([]);
const error = ref("");
const busy = ref("");
const dirty = ref(false);
useLeaveGuard(() => dirty.value);

function show(v) {
	d.value = v;
	lines.value = v.lines.map((l) => ({ ...l }));
	dirty.value = false;
}
// the line's own batch stays in the list even when it no longer shows stock
const batchOptions = (l) => (l.batches.some((b) => b.batch_no === l.batch_no) || !l.batch_no ? l.batches : [{ batch_no: l.batch_no, qty: 0, expiry: null }, ...l.batches]);
function step(l, n) {
	l.picked = Math.min(l.qty, Math.max(0, (Number(l.picked) || 0) + n));
	dirty.value = true;
}

async function load() {
	try {
		show(await api("rx_ui.api.pick_lists.get", { name }));
	} catch (e) {
		error.value = errorText(e);
	}
}
async function act(kind, fn) {
	busy.value = kind;
	error.value = "";
	try {
		await fn();
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = "";
	}
}
const save = () =>
	act("save", async () => {
		show(await api("rx_ui.api.pick_lists.save", { name, lines: lines.value.map((l) => ({ name: l.name, picked: Number(l.picked) || 0, batch_no: l.batch_no })), modified: d.value.modified }));
		toast.success("Picks saved");
	});
const confirm = () =>
	act("confirm", async () => {
		show(await api("rx_ui.api.pick_lists.confirm", { name, modified: d.value.modified }));
		toast.success(`${name} confirmed`);
	});
const send = () =>
	act("send", async () => {
		const r = await api("rx_ui.api.transfers.send_picked", { pick_list: name });
		dirty.value = false;
		toast.success(`${r.name} sent`);
		refreshCounts();
		router.replace(`/transfers/arrive/${encodeURIComponent(r.name)}?from=sent`);
	});
const discard = () =>
	act("discard", async () => {
		if (!window.confirm(`Discard pick list ${name}? A new one can be made from its order.`)) return;
		const r = await api("rx_ui.api.pick_lists.discard", { name });
		dirty.value = false;
		toast.success(`${name} discarded`);
		router.replace(r.back || "/pick-lists");
	});
load();
</script>
