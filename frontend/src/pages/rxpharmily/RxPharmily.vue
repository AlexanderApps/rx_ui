<!-- /rxpharmily: RxPharmily, the pharmacy marketplace (rx_pharmily.ui_api), when it's switched
     on in Rx Setup and connected. MediScope: other facilities asking "does anyone have
     this?", each with your matching item, stock by branch and price; Respond sends
     availability, where and cost (never quantities). Connecting and price sharing stay on
     the desk (RxPharmily Settings). -->
<template>
	<PageTop title="RxPharmily" :subtitle="st?.facility ? `Connected as ${st.facility}` : 'The pharmacy marketplace'">
		<template #actions>
			<Button variant="ghost" size="sm" icon-left="lucide-refresh-cw" :loading="loading" @click="load">Refresh</Button>
			<a href="/app/mediscope"><Button variant="ghost" size="sm" icon-left="lucide-external-link">In the desk</Button></a>
		</template>
		<template #mobile>
			<Button variant="ghost" size="md" icon="lucide-refresh-cw" label="Refresh" :loading="loading" @click="load" />
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<PageTabs v-if="tabs.length > 1" v-model="tab" :tabs="tabs" label="RxPharmily" />
		<ErrorNote v-if="error" :text="error" class="mb-3" />

		<div v-if="st && !st.connected" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-6">
			RxPharmily isn't connected.
			<div class="mt-2"><a href="/app/rxpharmily-settings" class="font-medium text-ink-gray-8 underline">Connect in RxPharmily Settings</a></div>
		</div>

		<!-- MEDISCOPE: answer other facilities -->
		<template v-else-if="tab === 'answer'">
			<div class="mb-3 flex flex-wrap items-center gap-2">
				<label class="flex h-9 min-w-[12rem] flex-1 items-center gap-2 rounded-4 border border-outline-gray-2 bg-surface-base px-3">
					<span class="lucide-search size-4 shrink-0 text-ink-gray-5" />
					<input v-model="txt" type="search" class="min-w-0 flex-1 border-0 bg-transparent p-0 text-sm shadow-none focus:ring-0" placeholder="Product or facility" aria-label="Find a request" />
				</label>
				<div class="flex flex-wrap gap-1.5">
					<button v-for="f in filters" :key="f.k" type="button" class="inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs" :class="show === f.k ? 'border-transparent bg-surface-gray-9 text-ink-gray-1' : 'border-outline-gray-2 text-ink-gray-7'" @click="show = f.k">
						{{ f.l }}<span v-if="f.n != null" class="tabular-nums opacity-70">{{ f.n }}</span>
					</button>
				</div>
			</div>
			<ListSkeleton v-if="rows === null && !error" avatar end="badge" :rows="5" />
			<div v-else-if="rows && !shown.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">
				{{ rows.length ? "Nothing matches." : "No open MediScope requests for your facility right now." }}
			</div>
			<ul v-else-if="rows" class="space-y-3">
				<li v-for="r in shown" :key="r.id" class="flex gap-3 rounded-6 border border-outline-gray-1 bg-surface-base p-3 sm:p-4">
					<a v-if="r.image_url" :href="r.image_url" target="_blank" rel="noopener" class="shrink-0" :aria-label="`Photo of ${r.product}`">
						<img :src="r.image_url" alt="" class="size-14 rounded-4 border border-outline-gray-1 object-cover sm:size-16" loading="lazy" />
					</a>
					<div v-else class="grid size-14 shrink-0 place-items-center rounded-4 bg-surface-gray-2 text-lg font-semibold text-ink-gray-6 sm:size-16">{{ (r.product || "?").slice(0, 1).toUpperCase() }}</div>
					<div class="min-w-0 flex-1">
						<div class="flex flex-wrap items-start gap-x-3 gap-y-2">
							<div class="min-w-0 flex-1 basis-48">
								<div class="text-sm font-semibold text-ink-gray-9">{{ r.product }}</div>
								<div class="text-xs text-ink-gray-5">{{ [r.code, r.requester?.name, r.requester?.region, left(r.deadline), r.response_count ? `${r.response_count} ${r.response_count === 1 ? "answer" : "answers"}` : ""].filter(Boolean).join(" · ") }}</div>
							</div>
							<Button :variant="r.my_response ? 'subtle' : 'solid'" size="sm" :icon-left="r.my_response ? 'lucide-pencil' : 'lucide-send'" @click="openRespond(r)">{{ r.my_response ? "Update" : "Respond" }}</Button>
						</div>
						<p v-if="r.comment" class="mt-1.5 whitespace-pre-line text-sm text-ink-gray-7">{{ r.comment }}</p>
						<!-- yours -->
						<div class="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1.5 text-sm">
							<template v-if="!r.match">
								<Badge theme="gray" label="Not stocked" />
								<span class="text-xs text-ink-gray-5">No matching item</span>
							</template>
							<template v-else>
								<Badge :theme="r.match.in_stock ? 'green' : 'amber'" :label="r.match.in_stock ? 'In stock' : 'Out of stock'" />
								<span class="text-ink-gray-8">{{ r.match.item_name || r.match.item_code }}</span>
								<span v-if="r.match.confidence && r.match.confidence < 99" class="text-xs text-ink-gray-5" title="How sure the match is">{{ r.match.confidence }}% match</span>
								<span v-if="r.match.price" class="text-xs tabular-nums text-ink-gray-6">{{ money(r.match.price, currency) }} / {{ r.match.uom }}</span>
							</template>
						</div>
						<div v-if="r.match?.stock?.length" class="mt-1.5 flex flex-wrap gap-1.5">
							<span v-for="s in r.match.stock" :key="s.place" class="rounded-full bg-surface-gray-2 px-2 py-0.5 text-xs text-ink-gray-7">{{ s.place }} <b class="tabular-nums">{{ qty(s.qty) }}</b></span>
						</div>
						<div v-if="r.my_response" class="mt-2 rounded-4 bg-surface-green-1 px-2.5 py-1.5 text-xs text-ink-green-8">
							You answered: {{ r.my_response.availability === "full" ? "Full" : "Partial" }} · {{ r.my_response.facility_where_available }} · {{ money(r.my_response.cost, r.my_response.currency) }}
						</div>
					</div>
				</li>
			</ul>
		</template>
	</div>

	<!-- respond -->
	<Dialog v-model:open="responding" :title="target ? `Respond to ${target.code}` : 'Respond'" size="md">
		<div v-if="target" class="space-y-3">
			<div class="rounded-6 bg-surface-gray-1 px-3 py-2">
				<div class="text-sm font-medium text-ink-gray-9">{{ target.product }}</div>
				<div class="text-xs text-ink-gray-5">{{ [target.requester?.name, target.comment].filter(Boolean).join(" · ") }}</div>
			</div>
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Your item</span>
				<LinkInput v-model="v.item_code" :display="v.item_name" :search="findItem" label="Your item" placeholder="Search your items" @update:model-value="itemChanged" />
				<span class="mt-1 block text-xs text-ink-gray-5">Kept for the next time this product is asked for. Not sent.</span>
			</label>
			<div v-if="stockNow.length" class="flex flex-wrap gap-1.5">
				<span v-for="s in stockNow" :key="s.place" class="rounded-full bg-surface-gray-2 px-2 py-0.5 text-xs text-ink-gray-7">{{ s.place }} <b class="tabular-nums">{{ qty(s.qty) }}</b></span>
			</div>
			<div>
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Availability</span>
				<div class="grid grid-cols-2 gap-1 rounded-6 bg-surface-gray-2 p-1" role="radiogroup" aria-label="Availability">
					<button v-for="a in AVAIL" :key="a.v" type="button" role="radio" :aria-checked="v.availability === a.v" class="rounded-4 py-1.5 text-sm" :class="v.availability === a.v ? 'bg-surface-base text-ink-gray-9 shadow-sm' : 'text-ink-gray-6'" @click="v.availability = a.v">{{ a.l }}</button>
				</div>
			</div>
			<div class="grid grid-cols-[minmax(0,1fr)_9rem] gap-3">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Where <span class="text-ink-red-6">*</span></span>
					<input v-model="v.where" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="Branches they can get it from" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Cost ({{ currency }}) <span class="text-ink-red-6">*</span></span>
					<input v-model="v.cost" type="text" inputmode="decimal" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-end text-sm tabular-nums" />
				</label>
			</div>
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Comment</span>
				<textarea v-model="v.comment" rows="2" class="w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 py-1.5 text-sm" />
			</label>
			<p class="text-xs text-ink-gray-5">Only what's here is sent. Quantities never leave the pharmacy.</p>
			<ErrorNote v-if="dialogError" :text="dialogError" />
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="responding = false">Cancel</Button>
				<Button variant="solid" icon-left="lucide-send" :loading="busy" :disabled="!v.where.trim() || !(Number(v.cost) > 0)" @click="send">{{ target?.my_response ? "Update response" : "Send response" }}</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, reactive, ref } from "vue";
import { Badge, Button, Dialog, toast } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import LinkInput from "@/components/form/LinkInput.vue";
import PageTabs from "@/components/PageTabs.vue";
import PageTop from "@/components/PageTop.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { api, errorText } from "@/api";
import { money, qty } from "@/format";

const AVAIL = [
	{ v: "full", l: "Full" },
	{ v: "partial", l: "Partial" },
];

const st = ref(null);
const rows = ref(null);
const currency = ref("");
const error = ref("");
const loading = ref(false);
const tab = ref("answer");
const show = ref("all");
const txt = ref("");
const responding = ref(false);
const target = ref(null);
const busy = ref(false);
const dialogError = ref("");
const stockNow = ref([]);
const v = reactive({ item_code: null, item_name: "", availability: "full", where: "", cost: "", comment: "" });

const tabs = computed(() => (st.value?.answer ? [{ k: "answer", l: "MediScope requests", n: st.value.fillable || null, tone: "bg-surface-blue-2 text-ink-blue-7" }] : []));
const filters = computed(() => {
	const rs = rows.value || [];
	return [
		{ k: "all", l: "All", n: rows.value ? rs.length : null },
		{ k: "have", l: "I have it", n: rows.value ? rs.filter(canFill).length : null },
		{ k: "answered", l: "Answered", n: rows.value ? rs.filter((r) => r.my_response).length : null },
	];
});
const canFill = (r) => !r.my_response && r.match?.in_stock;
const shown = computed(() => {
	const q = txt.value.trim().toLowerCase();
	return (rows.value || []).filter((r) => {
		if (show.value === "have" && !canFill(r)) return false;
		if (show.value === "answered" && !r.my_response) return false;
		return !q || [r.product, r.code, r.requester?.name, r.requester?.region, r.match?.item_name].some((s) => s && String(s).toLowerCase().includes(q));
	});
});

function left(deadline) {
	if (!deadline) return "";
	const ms = new Date(deadline) - new Date();
	if (Number.isNaN(ms)) return "";
	if (ms <= 0) return "closed";
	const h = Math.round(ms / 36e5);
	if (h < 1) return "closes within the hour";
	if (h < 48) return `closes in ${h} h`;
	return `closes in ${Math.round(h / 24)} days`;
}

async function load() {
	loading.value = true;
	error.value = "";
	try {
		st.value = await api("rx_pharmily.ui_api.state");
		if (st.value.connected && st.value.answer) {
			const r = await api("rx_pharmily.ui_api.mediscope_requests");
			rows.value = r.requests;
			currency.value = r.currency;
			st.value.fillable = r.fillable;
		}
	} catch (e) {
		error.value = errorText(e);
		if (rows.value === null) rows.value = [];
	} finally {
		loading.value = false;
	}
}
load();

const places = (o) => (o?.stock || []).map((s) => s.place).join(", ");
const note = (o) => (o?.uom ? `Price per ${o.uom}` : "");

function openRespond(r) {
	const m = r.match || {};
	const mine = r.my_response;
	target.value = r;
	dialogError.value = "";
	stockNow.value = m.stock || [];
	Object.assign(v, {
		item_code: m.item_code || null,
		item_name: m.item_name || "",
		availability: mine ? mine.availability : m.in_stock === false ? "partial" : "full",
		where: mine ? mine.facility_where_available : places(m),
		cost: mine ? mine.cost : m.price || "",
		comment: mine ? (mine.comment || "").replace(/\n?Sent from ERPNext.*$/s, "") : note(m),
	});
	responding.value = true;
}

const findItem = (q) => api("rx_ui.api.items.search", { kind: "stock_item", txt: q });
async function itemChanged(code) {
	if (!code) return;
	try {
		const o = await api("rx_pharmily.ui_api.mediscope_offer", { item_code: code });
		v.item_name = o.item_name || code;
		v.availability = o.in_stock ? "full" : "partial";
		v.where = places(o);
		if (o.price) v.cost = o.price;
		v.comment = note(o);
		stockNow.value = o.stock || [];
	} catch (e) {
		dialogError.value = errorText(e);
	}
}

async function send() {
	const r = target.value;
	busy.value = true;
	dialogError.value = "";
	try {
		const got = await api("rx_pharmily.ui_api.mediscope_respond", {
			request_id: r.id,
			availability: v.availability,
			where: v.where,
			cost: Number(v.cost),
			comment: v.comment,
			item_code: v.item_code,
			code: r.code,
			product: r.product,
			requester: r.requester?.name,
			deadline: r.deadline,
		});
		responding.value = false;
		toast.success(got.replaced ? "Response updated" : "Response sent");
		load();
	} catch (e) {
		dialogError.value = errorText(e);
	} finally {
		busy.value = false;
	}
}
</script>
