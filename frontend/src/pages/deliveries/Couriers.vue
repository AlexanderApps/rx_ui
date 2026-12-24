<!-- /couriers: couriers, delivery zones and delivery settings (rx_delivery, through
     rx_ui.api.couriers). Couriers: who, phone, how they record runs, vehicle, pay; the last
     30 days, out now, cash not yet cashed up. Zones: fee, fee per km, neighbourhoods. Setup:
     the till button, city, unbilled orders, what couriers see, run links, delivery codes,
     customer messages. Each tab loads when opened. -->
<template>
	<PageTop desk="/app/rx-courier" title="Couriers and zones" subtitle="Who delivers, where, for how much" back="/deliveries" :crumbs="[{ label: 'Deliveries', to: '/deliveries' }]">
		<template #actions>
			<Button v-if="o && tab === 'couriers'" variant="solid" size="sm" icon-left="lucide-plus" @click="editC(null)">Add courier</Button>
			<Button v-if="o?.can_zones && tab === 'zones'" variant="solid" size="sm" icon-left="lucide-plus" @click="editZ(null)">Add zone</Button>
		</template>
		<template #mobile>
			<Button v-if="o && tab === 'couriers'" variant="ghost" size="md" icon="lucide-plus" label="Add courier" @click="editC(null)" />
			<Button v-if="o?.can_zones && tab === 'zones'" variant="ghost" size="md" icon="lucide-plus" label="Add zone" @click="editZ(null)" />
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<StickyBar class="mb-4">
			<Tabs :model-value="tab" @update:model-value="go">
				<TabList class="overflow-x-auto [scrollbar-width:none]">
					<TabTrigger value="couriers" label="Couriers" icon-left="lucide-bike" />
					<TabTrigger value="zones" label="Zones" icon-left="lucide-map-pin" />
					<TabTrigger value="setup" label="Setup" icon-left="lucide-settings" />
				</TabList>
			</Tabs>
		</StickyBar>
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<ListSkeleton v-if="!o && !error" class="mt-2" />

		<template v-else-if="o && tab === 'couriers'">
			<div v-if="!o.couriers.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">No couriers yet. Add your riders, staff who deliver, or a service like Bolt.</div>
			<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<li v-for="c in o.couriers" :key="c.name">
					<button type="button" class="block w-full px-4 py-2.5 text-start hover:bg-surface-gray-1" :class="c.disabled ? 'opacity-60' : ''" @click="editC(c)">
						<div class="flex flex-wrap items-center gap-2">
							<span class="text-sm text-ink-gray-9">{{ c.courier_name }}</span>
							<Badge theme="gray" :label="c.company_name ? `${c.kind} · ${c.company_name}` : c.kind" />
							<Badge v-if="c.disabled" theme="gray" label="Off" />
							<Badge v-else-if="c.out_now" theme="blue" :label="`Out now · ${c.out_now}`" />
							<span v-if="c.held" class="ms-auto text-sm tabular-nums text-ink-amber-7">{{ m(c.held) }} to cash up</span>
						</div>
						<div class="mt-0.5 flex flex-wrap justify-between gap-x-3 text-xs text-ink-gray-5">
							<span>{{ [c.phone, c.records, [c.vehicle_type, c.plate].filter(Boolean).join(" "), pay(c)].filter(Boolean).join(" · ") }}</span>
							<span class="tabular-nums">last 30 days: {{ c.delivered }} delivered<template v-if="c.failed">, {{ c.failed }} failed</template></span>
						</div>
					</button>
				</li>
			</ul>
		</template>

		<template v-else-if="o && tab === 'zones'">
			<div v-if="!o.zones.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">No zones yet. A zone is an area you deliver to with its fee, e.g. "East Legon, GHS 20".</div>
			<ul v-else class="grid gap-3 @2xl:grid-cols-2">
				<li v-for="z in o.zones" :key="z.name">
					<button type="button" class="block h-full w-full rounded-6 border border-outline-gray-1 bg-surface-base p-4 text-start hover:bg-surface-gray-1" :class="z.disabled ? 'opacity-60' : ''" :disabled="!o.can_zones" @click="editZ(z)">
						<div class="flex items-baseline gap-2">
							<span class="text-sm font-medium text-ink-gray-9">{{ z.zone_name }}</span>
							<Badge v-if="z.disabled" theme="gray" label="Off" />
							<span class="ms-auto text-sm tabular-nums text-ink-gray-8">{{ z.fee ? m(z.fee) : "No fee" }}</span>
						</div>
						<div class="text-xs text-ink-gray-5">{{ [z.fee_per_km ? `${m(z.fee_per_km)} per km` : null, z.company, `${z.deliveries} deliveries in 30 days`].filter(Boolean).join(" · ") }}</div>
						<p v-if="z.areas" class="mt-1.5 line-clamp-2 text-xs text-ink-gray-6">{{ z.areas.split("\n").join(", ") }}</p>
					</button>
				</li>
			</ul>
		</template>

		<template v-else-if="o && tab === 'setup'">
			<LinesSkeleton v-if="!st" look="form" :rows="5" />
			<div v-else class="space-y-4">
				<fieldset :disabled="!st.can_settings" class="grid items-start gap-4 @3xl:grid-cols-2">
					<section class="space-y-3 rounded-6 border border-outline-gray-1 bg-surface-base p-4">
						<h3 class="text-sm font-medium text-ink-gray-8">At the till and on orders</h3>
						<Checkbox v-model="sv.at_till" size="sm" label="A Deliver button at the till (address, zone and fee; the sale becomes a delivery)" />
						<div class="grid grid-cols-2 gap-3">
							<label class="block">
								<span class="mb-1 block text-xs font-medium text-ink-gray-6">City</span>
								<input v-model="sv.city" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" />
							</label>
							<label class="block">
								<span class="mb-1 block text-xs font-medium text-ink-gray-6">Country code</span>
								<input v-model="sv.country_code" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="233" />
							</label>
						</div>
						<label class="block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">An order not yet billed</span>
							<Choice v-model="sv.so_payment" :options="st.so_payments" label="Unbilled orders" />
						</label>
					</section>
					<section class="space-y-3 rounded-6 border border-outline-gray-1 bg-surface-base p-4">
						<h3 class="text-sm font-medium text-ink-gray-8">The courier</h3>
						<Checkbox v-model="sv.driver_items" size="sm" label="Show the courier what's in each delivery (off: only its number)" />
						<div class="flex items-center gap-2 text-sm text-ink-gray-7">
							A run link works for
							<input v-model.number="sv.run_link_hours" type="number" min="1" step="1" class="h-8 w-16 rounded-4 border border-outline-gray-2 bg-surface-base px-2 text-end text-sm tabular-nums" aria-label="Run link hours" />
							hours
						</div>
						<Checkbox v-model="sv.run_link_one_phone" size="sm" label="Only on the first phone that opens it" />
						<Checkbox v-model="sv.ask_code" size="sm" label="Ask the customer's 4-digit code at the door" />
					</section>
				</fieldset>
				<section class="space-y-3 rounded-6 border border-outline-gray-1 bg-surface-base p-4">
					<h3 class="text-sm font-medium text-ink-gray-8">Messages to customers</h3>
					<p class="text-xs text-ink-gray-5">Fill-ins: {customer} {pharmacy} {courier} {courier_phone} {amount} {reason} {name}</p>
					<fieldset :disabled="!st.can_settings" class="grid gap-3 @3xl:grid-cols-2">
						<label v-for="msg in MSGS" :key="msg.f" class="block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">{{ msg.l }}</span>
							<textarea v-model="sv[msg.f]" rows="3" class="w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 py-2 text-sm" />
						</label>
					</fieldset>
				</section>
				<div class="flex flex-wrap items-center gap-3">
					<p class="flex-1 text-xs text-ink-gray-5">Fee item {{ st.links.fee_item || "—" }} · pay on delivery {{ st.links.pay_on_delivery || "—" }} · cash {{ st.links.cash_mode || "—" }} · MoMo {{ st.links.momo_mode || "—" }} <a href="/app/rx-delivery-settings" class="ms-1 underline">in the desk</a></p>
					<template v-if="st.can_settings">
						<Button v-if="sDirty" variant="ghost" size="md" @click="resetS">Undo</Button>
						<Button variant="solid" size="md" icon-left="lucide-check" :loading="busy" :disabled="!sDirty" @click="saveS">Save</Button>
					</template>
				</div>
			</div>
		</template>
	</div>
	<CourierDialog v-model:open="cOpen" :row="cRow" :kinds="o?.kinds || []" :vehicles="o?.vehicles || []" :pay-bases="o?.pay_bases || []" :currency="o?.currency" @saved="load" />
	<Dialog v-model:open="zOpen" :title="zRow ? zRow.zone_name : 'New zone'" size="md">
		<div class="space-y-3">
			<label v-if="!zRow" class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Name <span class="text-ink-red-6">*</span></span>
				<input v-model="zv.zone_name" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="e.g. East Legon" />
			</label>
			<div class="grid grid-cols-2 gap-3">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Fee ({{ o?.currency }})</span>
					<input v-model.number="zv.fee" type="number" min="0" step="0.5" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-end text-sm tabular-nums" placeholder="None" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Per km, as a guide</span>
					<input v-model.number="zv.fee_per_km" type="number" min="0" step="0.1" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-end text-sm tabular-nums" placeholder="None" />
				</label>
			</div>
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Neighbourhoods and landmarks, one per line</span>
				<textarea v-model="zv.areas" rows="4" class="w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 py-2 text-sm" placeholder="Shown when the cashier picks a zone" />
			</label>
			<Checkbox v-if="zRow" v-model="zv.disabled" size="sm" label="Turned off" />
			<ErrorNote v-if="zError" :text="zError" />
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="zOpen = false">Cancel</Button>
				<Button variant="solid" icon-left="lucide-check" :loading="busy" :disabled="!zRow && !(zv.zone_name || '').trim()" @click="saveZ">Save</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import StickyBar from "@/components/StickyBar.vue";
import { computed, reactive, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Badge, Button, Checkbox, Dialog, TabList, Tabs, TabTrigger, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import CourierDialog from "@/components/CourierDialog.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import LinesSkeleton from "@/components/skeletons/LinesSkeleton.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { api, errorText } from "@/api";
import { money } from "@/format";

const MSGS = [
	{ f: "msg_out", l: "Out for delivery" },
	{ f: "msg_on_way", l: "On my way (from the courier)" },
	{ f: "msg_delivered", l: "Delivered" },
	{ f: "msg_failed", l: "Couldn't deliver" },
];
const route = useRoute();
const router = useRouter();
const tab = ref(["zones", "setup"].includes(route.query.tab) ? route.query.tab : "couriers");
const o = ref(null);
const st = ref(null);
const sv = reactive({});
const error = ref("");
const busy = ref(false);
const cOpen = ref(false);
const cRow = ref(null);
const zOpen = ref(false);
const zRow = ref(null);
const zv = reactive({});
const zError = ref("");

const m = (x) => money(x, o.value?.currency);
const pay = (c) => (!c.pay_basis ? null : c.pay_basis === "Share of fee" ? `${c.pay_rate}% of the fee` : `${m(c.pay_rate)} ${c.pay_basis.toLowerCase()}`);
const CHECKS = ["at_till", "driver_items", "run_link_one_phone", "ask_code"];
const norm = (vals) => JSON.stringify(Object.keys(st.value.values).map((k) => (CHECKS.includes(k) ? !!vals[k] : vals[k] ?? null)));
const sDirty = computed(() => !!st.value && norm(sv) !== norm(st.value.values));

function go(k) {
	tab.value = k;
	router.replace({ query: k === "couriers" ? {} : { tab: k } });
	if (k === "setup" && !st.value) loadS();
}

async function load() {
	error.value = "";
	try {
		o.value = await api("rx_ui.api.couriers.overview");
	} catch (e) {
		error.value = errorText(e);
	}
}

function resetS() {
	for (const [k, x] of Object.entries(st.value.values)) sv[k] = CHECKS.includes(k) ? !!x : x;
}
async function loadS() {
	try {
		st.value = await api("rx_ui.api.couriers.settings");
		resetS();
	} catch (e) {
		error.value = errorText(e);
	}
}
async function saveS() {
	busy.value = true;
	error.value = "";
	try {
		const values = Object.fromEntries(Object.keys(st.value.values).map((k) => [k, typeof sv[k] === "boolean" ? (sv[k] ? 1 : 0) : sv[k]]));
		st.value = await api("rx_ui.api.couriers.save_settings", { values });
		resetS();
		toast.success("Delivery settings saved");
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}

function editC(c) {
	cRow.value = c;
	cOpen.value = true;
}
function editZ(z) {
	zRow.value = z;
	zError.value = "";
	Object.assign(zv, { zone_name: "", fee: z?.fee || null, fee_per_km: z?.fee_per_km || null, areas: z?.areas || "", disabled: !!z?.disabled });
	zOpen.value = true;
}
async function saveZ() {
	busy.value = true;
	zError.value = "";
	try {
		const values = { fee: zv.fee || 0, fee_per_km: zv.fee_per_km || 0, areas: zv.areas, disabled: zv.disabled ? 1 : 0 };
		if (!zRow.value) values.zone_name = zv.zone_name.trim();
		const r = await api("rx_ui.api.couriers.save_zone", { values, name: zRow.value?.name || null });
		toast.success(zRow.value ? "Saved" : `${r.name} added`);
		zOpen.value = false;
		load();
	} catch (e) {
		zError.value = errorText(e);
	} finally {
		busy.value = false;
	}
}

load();
if (tab.value === "setup") loadS();
</script>
