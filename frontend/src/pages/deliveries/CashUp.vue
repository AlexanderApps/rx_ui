<!-- /deliveries/cash-up/<courier>: a courier's cash-up (rx_delivery's Rx Courier Cash-up).
     What they delivered since the last one and what they collected (cash, MoMo), what they
     earned (kept out of the cash when they're paid at cash-up), what they should hand in,
     and what they hand in: short or over shows as it's typed. Cash up books it all
     (their pay, the money, any shortfall, Pay on Delivery sales). -->
<template>
	<PageTop desk="/app/rx-courier-cash-up" :title="d ? `Cash up ${d.courier_name}` : 'Cash-up'" :subtitle="d ? `${d.lines.length} ${d.lines.length === 1 ? 'delivery' : 'deliveries'} since the last cash-up` : ''" :crumbs="[{ label: 'Deliveries', to: '/deliveries' }]" />
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<DetailSkeleton v-if="!d && !error" :heading="false" :fields="0" :figures="3" :lines="4" />

		<section v-else-if="done" class="mx-auto max-w-md pt-4 text-center">
			<div class="mx-auto mb-4 size-14 grid place-items-center rounded-full bg-surface-green-2"><span class="lucide-wallet size-6 text-ink-green-7" /></div>
			<h2 class="text-lg font-semibold text-ink-gray-9">Cashed up</h2>
			<p class="mt-1 text-sm text-ink-gray-6">{{ done.name }}{{ done.earned ? ` · ${d.courier_name} earned ${m(done.earned)}` : "" }}</p>
			<p v-if="Math.abs(done.shortfall) >= 0.005" class="mt-2 text-sm" :class="done.shortfall > 0 ? 'text-ink-red-7' : 'text-ink-amber-7'">{{ done.shortfall > 0 ? `Short ${m(done.shortfall)}` : `Over ${m(-done.shortfall)}` }}: booked to Courier Shortfalls.</p>
			<div class="mt-6 flex flex-col gap-2">
				<RouterLink to="/deliveries"><Button variant="solid" size="md" class="w-full" icon-left="lucide-truck">Back to deliveries</Button></RouterLink>
				<a :href="done.desk_url" class="inline-flex items-center justify-center gap-1.5 py-2 text-sm text-ink-gray-6 hover:text-ink-gray-9"><span class="lucide-external-link size-4" />Open {{ done.name }} in the desk</a>
			</div>
		</section>

		<template v-else-if="d">
			<div v-if="!d.lines.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-10 text-center text-sm text-ink-gray-6">{{ d.courier_name }} has nothing to cash up.</div>
			<div v-else class="grid items-start gap-5 @3xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
				<section>
					<h3 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Delivered</h3>
					<ul class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
						<li v-for="l in d.lines" :key="l.delivery" class="flex items-center gap-3 px-4 py-2.5">
							<div class="min-w-0 flex-1">
								<div class="truncate text-sm text-ink-gray-9">{{ l.customer_name }}</div>
								<div class="truncate text-xs text-ink-gray-5">{{ [l.delivery, dateTime(l.delivered_at), l.pay_on_delivery ? `pay on delivery ${m(l.pay_on_delivery)}` : null].filter(Boolean).join(" · ") }}</div>
							</div>
							<div class="shrink-0 text-end">
								<div class="text-sm tabular-nums" :class="l.collected ? 'text-ink-gray-9' : 'text-ink-gray-5'">{{ l.collected ? m(l.collected) : "Nothing" }}</div>
								<div class="text-xs text-ink-gray-5">{{ l.method || "not collected" }}</div>
							</div>
						</li>
					</ul>
					<p v-if="uncollected" class="mt-2 text-xs text-ink-amber-7">{{ uncollected }} pay-on-delivery {{ uncollected === 1 ? "sale wasn't" : "sales weren't" }} collected in full: the customer will owe it.</p>
				</section>

				<section class="space-y-3">
					<div class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3 text-sm">
						<div class="flex justify-between py-0.5"><span class="text-ink-gray-6">Cash collected</span><span class="tabular-nums">{{ m(d.cash_collected) }}</span></div>
						<div class="flex justify-between py-0.5"><span class="text-ink-gray-6">MoMo collected</span><span class="tabular-nums">{{ m(d.momo_collected) }}</span></div>
						<div v-if="d.earned" class="flex justify-between py-0.5"><span class="text-ink-gray-6">Earned <span class="text-xs text-ink-gray-5">({{ d.pay_note }})</span></span><span class="tabular-nums">{{ d.net_at_cashup ? "−" : "" }}{{ m(d.earned) }}</span></div>
						<div class="mt-1 flex justify-between border-t border-outline-gray-1 pt-1.5 font-medium"><span>To hand in</span><span class="tabular-nums">{{ m(d.expected) }}</span></div>
						<p v-if="d.earned && !d.net_at_cashup" class="mt-1 text-xs text-ink-gray-5">Their pay is paid separately (a supplier invoice), not out of the cash.</p>
					</div>
					<div class="grid grid-cols-2 gap-3">
						<label class="block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">Cash handed in</span>
							<input v-model="cash" type="number" inputmode="decimal" min="0" step="0.01" class="h-10 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-3 text-end text-base tabular-nums" />
						</label>
						<label class="block">
							<span class="mb-1 block text-xs font-medium text-ink-gray-6">MoMo handed in</span>
							<input v-model="momo" type="number" inputmode="decimal" min="0" step="0.01" class="h-10 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-3 text-end text-base tabular-nums" />
						</label>
					</div>
					<div class="text-sm font-medium" :class="Math.abs(short) < 0.005 ? 'text-ink-green-7' : short > 0 ? 'text-ink-red-7' : 'text-ink-amber-7'">
						{{ Math.abs(short) < 0.005 ? "Balanced" : short > 0 ? `Short ${m(short)}` : `Over ${m(-short)}` }}
					</div>
					<Button variant="solid" size="md" class="w-full" icon-left="lucide-wallet" :loading="busy" :disabled="!ready" @click="submit">Cash up</Button>
				</section>
			</div>

			<template v-if="d.history.length">
				<h3 class="mb-2 mt-6 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Earlier cash-ups</h3>
				<ul class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
					<li v-for="h in d.history" :key="h.name" class="flex items-center gap-3 px-4 py-2 text-sm">
						<span class="flex-1 text-ink-gray-8">{{ date(h.posting_date) }} · {{ h.lines }} {{ h.lines === 1 ? "delivery" : "deliveries" }}</span>
						<span class="tabular-nums text-ink-gray-7">{{ m(h.handed_cash + h.handed_momo) }}</span>
						<Badge v-if="Math.abs(h.shortfall) >= 0.005" :theme="h.shortfall > 0 ? 'red' : 'amber'" :label="h.shortfall > 0 ? `Short ${m(h.shortfall)}` : `Over ${m(-h.shortfall)}`" />
						<a :href="`/app/rx-courier-cash-up/${encodeURIComponent(h.name)}`" class="text-ink-gray-5 hover:text-ink-gray-9" :aria-label="`Open ${h.name} in the desk`"><span class="lucide-external-link size-4" /></a>
					</li>
				</ul>
			</template>
		</template>
	</div>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { Badge, Button, toast } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import DetailSkeleton from "@/components/skeletons/DetailSkeleton.vue";
import { api, errorText } from "@/api";
import { date, dateTime, money } from "@/format";

const props = defineProps({ courier: String });
const d = ref(null);
const error = ref("");
const busy = ref(false);
const done = ref(null);
const cash = ref("");
const momo = ref("");

const m = (v) => money(v, d.value?.currency);
const short = computed(() => (d.value ? Math.round((d.value.expected - (Number(cash.value) || 0) - (Number(momo.value) || 0)) * 100) / 100 : 0));
const uncollected = computed(() => (d.value?.lines || []).filter((l) => l.pay_on_delivery && l.collected < l.pay_on_delivery).length);
const ready = computed(() => d.value?.lines.length && cash.value !== "" && momo.value !== "" && Number(cash.value) >= 0 && Number(momo.value) >= 0 && !busy.value);

async function submit() {
	busy.value = true;
	error.value = "";
	try {
		done.value = await api("rx_ui.api.cashup.submit", { courier: props.courier, handed_cash: Number(cash.value) || 0, handed_momo: Number(momo.value) || 0, expected_lines: d.value.lines.length });
		toast.success(`${d.value.courier_name} cashed up`);
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}

watch(
	() => props.courier,
	async (c) => {
		d.value = null;
		done.value = null;
		error.value = "";
		try {
			d.value = await api("rx_ui.api.cashup.context", { courier: c });
			cash.value = String(d.value.handed_cash);
			momo.value = String(d.value.handed_momo);
		} catch (e) {
			error.value = errorText(e);
		}
	},
	{ immediate: true },
);
</script>
