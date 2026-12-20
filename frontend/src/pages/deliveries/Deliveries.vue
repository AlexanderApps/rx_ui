<!-- /deliveries: rx_delivery's dispatch made simple (rx_ui.api.deliveries), for the person's
     branches. Waiting (by zone: pack, check controlled ones, tick, pick a courier, Send out),
     Out (by trip: record each stop delivered / not delivered), Not delivered (try again /
     returned), Delivered today, and what couriers hold (each opens their cash-up). The
     dispatch board and trips in full stay in the desk. -->
<template>
	<PageTop title="Deliveries" :subtitle="subtitle" back="/">
		<template #actions>
			<RouterLink v-if="canCouriers" to="/couriers"><Button variant="ghost" size="sm" icon-left="lucide-bike">Couriers and zones</Button></RouterLink>
			<a href="/app/rx-dispatch" class="hidden sm:block"><Button variant="ghost" size="sm" icon-left="lucide-external-link">Dispatch board</Button></a>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<div class="mb-3 flex overflow-x-auto rounded-4 bg-surface-gray-2 p-0.5 text-sm" role="tablist" aria-label="Deliveries">
			<button
				v-for="t in tabs"
				:key="t.k"
				role="tab"
				:aria-selected="tab === t.k"
				class="flex shrink-0 items-center rounded-3 px-2.5 py-1"
				:class="tab === t.k ? 'bg-surface-base text-ink-gray-9 shadow-sm' : 'text-ink-gray-6'"
				@click="tab = t.k"
			>
				{{ t.l }}<span v-if="t.n" class="ms-1.5 rounded-full px-1.5 text-xs tabular-nums" :class="t.tone || 'bg-surface-gray-3 text-ink-gray-7'">{{ t.n }}</span>
			</button>
		</div>

		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<RxLoader v-if="!b && !error" />
		<div v-else-if="b" class="relative">
			<RxLoader cover :show="loading" compact />

			<!-- the cash couriers hold -->
			<div v-if="b.held.length && tab !== 'waiting'" class="mb-3 flex flex-wrap gap-2">
				<RouterLink v-for="h in b.held" :key="h.courier" :to="`/deliveries/cash-up/${encodeURIComponent(h.courier)}`" class="inline-flex items-center gap-1.5 rounded-full border border-outline-gray-2 bg-surface-base px-3 py-1 text-xs text-ink-gray-7 hover:border-outline-gray-3">
					<span class="lucide-wallet size-3.5" />{{ h.amount ? `${h.courier_name} holds ${m(h.amount)}` : `${h.courier_name}: ${h.count} to settle` }} · cash up
				</RouterLink>
			</div>

			<!-- WAITING -->
			<template v-if="tab === 'waiting'">
				<section v-for="t in b.drafts" :key="t.name" class="mb-3 flex flex-wrap items-center gap-2 rounded-6 border border-dashed border-outline-gray-3 bg-surface-base px-4 py-2.5">
					<span class="lucide-route size-4 text-ink-gray-5" />
					<span class="min-w-0 flex-1 text-sm text-ink-gray-8">Draft trip {{ t.name }} with {{ t.courier_name || "a courier" }}: {{ t.stops.length }} {{ t.stops.length === 1 ? "stop" : "stops" }}</span>
					<a :href="`/app/delivery-trip/${encodeURIComponent(t.name)}`"><Button variant="ghost" size="sm">Open</Button></a>
					<Button v-if="b.can_send" variant="solid" size="sm" icon-left="lucide-send" :loading="busy === t.name" @click="sendTrip(t)">Send out</Button>
				</section>

				<Empty v-if="!b.waiting.length" icon="lucide-check" text="Nothing waiting for a courier" />
				<div v-else class="grid items-start gap-4 @3xl:grid-cols-2">
					<section v-for="z in zones" :key="z.zone" class="min-w-0">
						<div class="mb-1.5 flex items-center gap-2">
							<Checkbox :model-value="zoneAll(z)" size="sm" :disabled="!z.rows.some(sendable)" :aria-label="`All in ${z.zone} that can go`" @update:model-value="(v) => z.rows.forEach((d) => pick(d, v))" />
							<h3 class="text-xs font-medium uppercase tracking-wide text-ink-gray-5">{{ z.zone }} · {{ z.rows.length }}</h3>
						</div>
						<ul class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
							<li v-for="d in z.rows" :key="d.name" class="flex gap-3 px-3 py-2.5" :class="picked.has(d.name) ? 'bg-surface-gray-1' : ''">
								<Checkbox :model-value="picked.has(d.name)" size="sm" class="mt-0.5" :aria-label="`Pick ${d.customer_name}`" :disabled="!sendable(d)" @update:model-value="(v) => pick(d, v)" />
								<div class="min-w-0 flex-1">
									<Who :d="d" />
									<div class="mt-1.5 flex flex-wrap items-center gap-1.5">
										<Badge v-if="d.status === 'Packed'" theme="green" label="Packed" />
										<Button v-else-if="b.can_write" variant="subtle" size="sm" icon-left="lucide-package-check" :loading="busy === `pack:${d.name}`" @click="act(`pack:${d.name}`, PACK, { name: d.name }, 'Packed')">Mark packed</Button>
										<template v-if="d.controlled">
											<Badge v-if="d.checked_by" theme="green" label="Checked by a pharmacist" />
											<Button v-else-if="b.pharmacist" variant="subtle" theme="red" size="sm" icon-left="lucide-shield-check" :loading="busy === `check:${d.name}`" @click="act(`check:${d.name}`, CHECK, { name: d.name }, 'Checked')">Check controlled</Button>
											<Badge v-else theme="red" label="Needs a pharmacist's check" />
										</template>
										<Badge v-if="d.cold_chain" theme="blue" label="Cold chain" />
										<template v-if="!d.address">
											<Badge theme="amber" label="No address" />
											<a :href="`/app/rx-delivery/${encodeURIComponent(d.name)}`" target="_blank" rel="noopener" class="text-xs font-medium text-ink-gray-6 underline-offset-2 hover:text-ink-gray-9 hover:underline">Add one in the desk to send it</a>
										</template>
									</div>
								</div>
							</li>
						</ul>
					</section>
				</div>
			</template>

			<!-- OUT -->
			<template v-else-if="tab === 'out'">
				<Empty v-if="!b.out.length" icon="lucide-truck" text="No one is out delivering" />
				<section v-for="t in b.out" :key="t.name" class="mb-4 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
					<header class="flex flex-wrap items-center gap-2 border-b border-outline-gray-1 px-4 py-2.5">
						<span class="lucide-bike size-4 text-ink-gray-5" />
						<span class="min-w-0 flex-1 text-sm font-medium text-ink-gray-9">{{ t.courier_name || "Courier" }}<span class="font-normal text-ink-gray-5"> · {{ t.stops.length }} {{ t.stops.length === 1 ? "stop" : "stops" }}{{ t.departure ? ` · left ${time(t.departure)}` : "" }}</span></span>
						<span v-if="t.records === 'Driver page'" class="text-xs text-ink-gray-5">records on their phone</span>
						<a v-if="t.phone" :href="`tel:${t.phone}`"><Button variant="ghost" size="sm" icon="lucide-phone" :label="`Call ${t.courier_name}`" /></a>
						<a :href="`/app/delivery-trip/${encodeURIComponent(t.name)}`"><Button variant="ghost" size="sm" icon="lucide-external-link" :label="`Open ${t.name}`" /></a>
					</header>
					<ul class="divide-y divide-outline-gray-1">
						<li v-for="d in t.stops" :key="d.name" class="px-4 py-2.5">
							<Who :d="d" />
							<div v-if="b.can_write" class="mt-2 flex flex-wrap gap-1.5">
								<Button variant="solid" size="sm" icon-left="lucide-check" @click="openDelivered(d)">Delivered</Button>
								<Button variant="subtle" size="sm" icon-left="lucide-x" @click="openFailed(d)">Not delivered</Button>
								<Button v-if="d.whatsapp || d.phone" variant="ghost" size="sm" icon-left="lucide-message-circle" :loading="busy === `wa:${d.name}`" @click="whatsapp(d)">Message</Button>
							</div>
						</li>
					</ul>
				</section>
			</template>

			<!-- NOT DELIVERED -->
			<template v-else-if="tab === 'failed'">
				<Empty v-if="!b.failed.length" icon="lucide-check" text="Nothing came back" />
				<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
					<li v-for="d in b.failed" :key="d.name" class="px-4 py-2.5">
						<Who :d="d" />
						<div class="mt-1 text-xs text-ink-red-7">{{ d.failure_reason }}{{ d.failure_note ? `: ${d.failure_note}` : "" }}</div>
						<div v-if="b.can_write" class="mt-2 flex flex-wrap gap-1.5">
							<Button variant="solid" size="sm" icon-left="lucide-rotate-ccw" :loading="busy === `again:${d.name}`" @click="act(`again:${d.name}`, AGAIN, { name: d.name }, 'Back to waiting')">Try again</Button>
							<Button variant="subtle" size="sm" icon-left="lucide-undo-2" :loading="busy === `ret:${d.name}`" @click="cameBack(d)">Returned to the shop</Button>
							<Button v-if="d.whatsapp || d.phone" variant="ghost" size="sm" icon-left="lucide-message-circle" :loading="busy === `wa:${d.name}`" @click="whatsapp(d)">Message</Button>
						</div>
					</li>
				</ul>
			</template>

			<!-- DELIVERED TODAY -->
			<template v-else>
				<Empty v-if="!b.done.length" icon="lucide-package" text="Nothing delivered yet today" />
				<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
					<li v-for="d in b.done" :key="d.name" class="flex items-center gap-3 px-4 py-2.5">
						<span class="w-11 shrink-0 text-xs tabular-nums text-ink-gray-5">{{ time(d.delivered_at) }}</span>
						<span class="min-w-0 flex-1">
							<span class="block truncate text-sm text-ink-gray-9">{{ d.customer_name }}</span>
							<span class="block truncate text-xs text-ink-gray-5">{{ [d.courier_name, d.received_by ? `to ${d.received_by}` : null, d.name].filter(Boolean).join(" · ") }}</span>
						</span>
						<span v-if="d.collected_method" class="text-right text-xs tabular-nums text-ink-gray-6">{{ d.collected_method === "Not collected" ? "not collected" : `${m(d.collected_amount)} ${d.collected_method}` }}</span>
					</li>
				</ul>
			</template>
		</div>
	</div>

	<!-- send out: picked deliveries + a courier -->
	<div v-if="tab === 'waiting' && picked.size && b?.can_trip" :class="isMobile ? '' : 'sticky bottom-0 mx-auto w-full max-w-[1000px] px-4 pb-4 sm:px-5'">
		<component :is="isMobile ? ActionBar : 'div'">
			<div class="flex items-center gap-2" :class="isMobile ? '' : 'rounded-6 border border-outline-gray-2 bg-surface-base px-3 py-2.5 shadow-lg'">
				<span class="hidden shrink-0 text-sm text-ink-gray-7 sm:inline">{{ picked.size }} picked</span>
				<div class="min-w-0 flex-1 sm:w-64 sm:flex-none">
					<Choice v-model="courier" :options="b.couriers.map((c) => ({ value: c.name, label: c.label, description: c.kind }))" placeholder="Courier…" label="Courier" />
				</div>
				<Button class="shrink-0" variant="solid" size="md" icon-left="lucide-send" :disabled="!courier" :loading="busy === 'send'" @click="sendOut">
					{{ b.can_send ? "Send out" : "Make the trip" }} ({{ picked.size }})
				</Button>
			</div>
			<p v-if="!b.couriers.length" class="mt-1.5 text-xs text-ink-gray-5">No couriers yet: add one in the desk (Rx Courier).</p>
		</component>
	</div>

	<!-- record: delivered -->
	<Dialog v-model:open="dlg.delivered" :title="`Delivered: ${cur?.customer_name || ''}`" size="md">
		<div v-if="cur" class="space-y-3">
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Received by{{ cur.controlled ? "" : " (optional)" }}</span>
				<input v-model="form.received_by" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" />
			</label>
			<Checkbox v-if="cur.controlled" v-model="form.id_checked" size="md" label="Checked their ID (controlled drugs)" />
			<template v-if="cur.payment === 'Collect on delivery' && cur.amount_to_collect">
				<div class="text-sm text-ink-gray-7">To collect: <span class="font-medium tabular-nums">{{ m(cur.amount_to_collect) }}</span></div>
				<div class="flex gap-1.5" role="radiogroup" aria-label="How it was paid">
					<button v-for="x in ['Cash', 'MoMo', 'Not collected']" :key="x" role="radio" :aria-checked="form.method === x" class="rounded-4 border px-3 py-1.5 text-sm" :class="form.method === x ? 'border-outline-gray-5 bg-surface-gray-3 text-ink-gray-9' : 'border-outline-gray-2 text-ink-gray-6'" @click="form.method = x">{{ x }}</button>
				</div>
				<label v-if="form.method && form.method !== 'Not collected'" class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Amount collected</span>
					<input v-model="form.amount" type="number" inputmode="decimal" min="0" step="0.01" class="h-9 w-40 rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm tabular-nums" />
				</label>
			</template>
			<ErrorNote v-if="dlgError" :text="dlgError" />
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="dlg.delivered = false">Cancel</Button>
				<Button variant="solid" icon-left="lucide-check" :loading="busy === 'rec'" @click="saveDelivered">Delivered</Button>
			</div>
		</template>
	</Dialog>

	<!-- record: not delivered -->
	<Dialog v-model:open="dlg.failed" :title="`Not delivered: ${cur?.customer_name || ''}`" size="md">
		<div v-if="cur" class="space-y-3">
			<div class="flex flex-wrap gap-1.5" role="radiogroup" aria-label="Why">
				<button v-for="r in b?.reasons || []" :key="r" role="radio" :aria-checked="form.reason === r" class="rounded-4 border px-3 py-1.5 text-sm" :class="form.reason === r ? 'border-outline-gray-5 bg-surface-gray-3 text-ink-gray-9' : 'border-outline-gray-2 text-ink-gray-6'" @click="form.reason = r">{{ r }}</button>
			</div>
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">What happened{{ form.reason === "Other" ? "" : " (optional)" }}</span>
				<textarea v-model="form.note" rows="2" class="w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 py-2 text-sm" />
			</label>
			<ErrorNote v-if="dlgError" :text="dlgError" />
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="dlg.failed = false">Cancel</Button>
				<Button variant="solid" theme="red" icon-left="lucide-x" :disabled="!form.reason" :loading="busy === 'rec'" @click="saveFailed">Not delivered</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { bootNow } from "@/boot";
import Choice from "@/components/Choice.vue";
import { computed, h, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Badge, Button, Checkbox, Dialog, toast } from "frappe-ui";
import ActionBar from "@/components/ActionBar.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import RxLoader from "@/components/RxLoader.vue";
import { api, errorText } from "@/api";
import { refreshCounts } from "@/boot";
import { money } from "@/format";
import { confirmAction } from "@/leave";
import { isMobile } from "@/screen";

const PACK = "rx_delivery.rx_delivery.doctype.rx_delivery.rx_delivery.mark_packed";
const CHECK = "rx_delivery.rx_delivery.doctype.rx_delivery.rx_delivery.mark_checked";
const AGAIN = "rx_delivery.driver.try_again";

// who and where, the same on every list
const Who = (p) => {
	const d = p.d;
	const where = [d.address_display ? d.address_display.replace(/<br\s*\/?>/gi, ", ").replace(/<[^>]+>/g, "").replace(/(Phone|Email|Fax)\s*:[^,]*/gi, "").replace(/(,\s*)+/g, ", ").replace(/^, |, $/g, "") : null, d.landmark, d.gps_code ? `GPS ${d.gps_code}` : null].filter(Boolean).join(" · ");
	const money_ = d.payment === "Collect on delivery" && d.amount_to_collect ? `collect ${m(d.amount_to_collect)}` : d.payment === "On account" ? "on account" : d.source_type === "Stock Entry" ? "branch transfer" : "paid";
	return h("div", { class: "min-w-0" }, [
		h("div", { class: "flex items-center gap-2" }, [
			h("span", { class: "min-w-0 flex-1 truncate text-sm font-medium text-ink-gray-9" }, d.customer_name),
			h("span", { class: ["shrink-0 text-xs tabular-nums", d.payment === "Collect on delivery" ? "text-ink-amber-7" : "text-ink-gray-5"] }, money_),
		]),
		where ? h("div", { class: "truncate text-xs text-ink-gray-6" }, where) : null,
		h("div", { class: "truncate text-xs text-ink-gray-5" }, [d.phone, d.items_summary ? d.items_summary.replace(/\n/g, "; ") : null, d.name].filter(Boolean).join(" · ")),
	]);
};
Who.props = ["d"];
const Empty = (p) =>
	h("div", { class: "rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-10 text-center" }, [
		h("div", { class: "mx-auto mb-3 size-12 grid place-items-center rounded-full bg-surface-gray-2" }, [h("span", { class: [p.icon, "size-6 text-ink-gray-6"] })]),
		h("div", { class: "text-base font-medium text-ink-gray-9" }, p.text),
	]);
Empty.props = ["icon", "text"];

const route = useRoute();
const router = useRouter();
const b = ref(null);
const loading = ref(false);
const error = ref("");
const busy = ref("");
const tab = ref(["waiting", "out", "failed", "done"].includes(route.query.tab) ? route.query.tab : "waiting");
watch(tab, (t) => router.replace({ query: { tab: t } }));
const picked = ref(new Set());
const courier = ref("");

const m = (v) => money(v, b.value?.currency);
const time = (s) => (s ? new Date(String(s).replace(" ", "T")).toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" }) : "");
const sendable = (d) => !!d.address && (!d.controlled || !!d.checked_by);
// a zone is "all picked" when every delivery in it that can go is (one without an address
// or a controlled one not yet checked can't be put on a trip: rx_delivery refuses it)
const zoneAll = (z) => z.rows.some(sendable) && z.rows.filter(sendable).every((d) => picked.value.has(d.name));

const tabs = computed(() => [
	{ k: "waiting", l: "Waiting", n: b.value?.waiting.length, tone: "bg-surface-amber-2 text-ink-amber-7" },
	{ k: "out", l: "Out", n: b.value?.out.reduce((s, t) => s + t.stops.length, 0) },
	{ k: "failed", l: "Not delivered", n: b.value?.failed.length, tone: "bg-surface-red-2 text-ink-red-7" },
	{ k: "done", l: "Delivered today", n: b.value?.done.length },
]);
const subtitle = computed(() => {
	if (!b.value) return "Waiting, out and delivered";
	const n = b.value.waiting.length;
	return n ? `${n} waiting for a courier` : "Nothing waiting";
});
const zones = computed(() => {
	const by = {};
	for (const d of b.value?.waiting || []) (by[d.zone || "No zone"] ||= []).push(d);
	return Object.entries(by)
		.sort(([a], [z]) => (a === "No zone") - (z === "No zone") || a.localeCompare(z))
		.map(([zone, rows]) => ({ zone, rows }));
});

function pick(d, on) {
	const s = new Set(picked.value);
	if (on && sendable(d)) s.add(d.name);
	else s.delete(d.name);
	picked.value = s;
}

let seq = 0;
async function load() {
	const me = ++seq;
	loading.value = !!b.value;
	error.value = "";
	try {
		const r = await api("rx_ui.api.deliveries.board");
		if (me !== seq) return;
		b.value = r;
		const still = new Set(r.waiting.filter(sendable).map((d) => d.name));
		picked.value = new Set([...picked.value].filter((n) => still.has(n)));
		if (!courier.value && r.couriers.length === 1) courier.value = r.couriers[0].name;
	} catch (e) {
		if (me === seq) error.value = errorText(e);
	} finally {
		if (me === seq) loading.value = false;
	}
}

async function act(key, method, args, done) {
	busy.value = key;
	error.value = "";
	try {
		await api(method, args);
		if (done) toast.success(done);
		await load();
		refreshCounts();
		return true;
	} catch (e) {
		error.value = errorText(e);
		window.scrollTo({ top: 0 });
		return false;
	} finally {
		busy.value = "";
	}
}

async function sendOut() {
	busy.value = "send";
	error.value = "";
	try {
		const r = await api("rx_ui.api.deliveries.send", { deliveries: [...picked.value], courier: courier.value });
		toast.success(r.sent ? `Out for delivery: ${r.trip}` : `Draft trip ${r.trip}: a manager sends it out`);
		picked.value = new Set();
		await load();
		refreshCounts();
		if (r.sent) tab.value = "out";
	} catch (e) {
		error.value = errorText(e);
		window.scrollTo({ top: 0 });
	} finally {
		busy.value = "";
	}
}

async function sendTrip(t) {
	if (await act(t.name, "rx_ui.api.deliveries.send_trip", { trip: t.name }, `Out for delivery: ${t.name}`)) tab.value = "out";
}

async function cameBack(d) {
	const ok = await confirmAction(`Returned: ${d.customer_name}?`, d.source_type === "Sales Invoice" || d.source_type === "Delivery Note" ? "A draft return of the sale is made, to check and submit, so the stock goes back." : "It's marked as returned.", "Returned", "red");
	if (ok) await act(`ret:${d.name}`, "rx_delivery.driver.returned", { name: d.name }, "Marked as returned");
}

async function whatsapp(d) {
	busy.value = `wa:${d.name}`;
	try {
		const [msg] = await api("rx_delivery.messages.for_delivery", { name: d.name });
		if (!msg?.url) throw new Error("No WhatsApp number for this customer.");
		window.open(msg.url, "_blank", "noopener");
		api("rx_delivery.messages.opened", { name: d.name, kind: msg.kind }).catch(() => {});
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = "";
	}
}

// recording a stop
const cur = ref(null);
const dlg = reactive({ delivered: false, failed: false });
const dlgError = ref("");
const form = reactive({ received_by: "", id_checked: false, method: "", amount: "", reason: "", note: "" });
function reset(d) {
	cur.value = d;
	dlgError.value = "";
	Object.assign(form, { received_by: "", id_checked: false, method: "", amount: d.amount_to_collect || "", reason: "", note: "" });
}
function openDelivered(d) {
	reset(d);
	dlg.delivered = true;
}
function openFailed(d) {
	reset(d);
	dlg.failed = true;
}
async function record(method, args, which, done) {
	busy.value = "rec";
	dlgError.value = "";
	try {
		await api(method, args);
		dlg[which] = false;
		toast.success(done);
		await load();
		refreshCounts();
	} catch (e) {
		dlgError.value = errorText(e);
	} finally {
		busy.value = "";
	}
}
const saveDelivered = () =>
	record(
		"rx_delivery.driver.delivered",
		{ name: cur.value.name, received_by: form.received_by || null, id_checked: form.id_checked ? 1 : 0, collected_method: form.method || null, collected_amount: form.method && form.method !== "Not collected" ? form.amount : null },
		"delivered",
		`Delivered: ${cur.value.customer_name}`,
	);
const saveFailed = () => record("rx_delivery.driver.failed", { name: cur.value.name, reason: form.reason, note: form.note || null }, "failed", `Not delivered: ${cur.value.customer_name}`);

load();
const canCouriers = (bootNow()?.actions || []).some((a) => a.key === "couriers");
</script>
