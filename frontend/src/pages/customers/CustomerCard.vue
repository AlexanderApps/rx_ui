<!-- A customer's card: contact, what they owe or have in credit, medication and the last
     health check (Rx Care), and recent sales with a return to the account from each. -->
<template>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" />
		<DetailSkeleton v-else-if="!c" :fields="0" :figures="3" :lines="3" />
		<template v-else>
			<!-- the buttons go under the name and badges when they'd squeeze them (a phone) -->
			<section class="flex flex-wrap items-start gap-x-3 gap-y-2">
				<div class="min-w-[min(100%,15rem)] flex-1">
					<h2 v-if="!isMobile" class="text-lg font-semibold text-ink-gray-9">{{ c.customer_name }}</h2>
					<div class="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-ink-gray-6">
						<a v-if="c.mobile_no" :href="`tel:${c.mobile_no}`" class="inline-flex items-center gap-1 hover:text-ink-gray-9"><span class="lucide-phone size-3.5" />{{ c.mobile_no }}</a>
						<span>{{ c.customer_group }}</span>
						<span v-if="c.name !== c.customer_name" class="text-ink-gray-5">{{ c.name }}</span>
					</div>
					<div class="mt-2 flex flex-wrap items-center gap-1.5">
						<Badge v-if="c.walk_in" theme="gray" label="Walk-in: pays at the till" />
						<Badge v-if="c.insurer" theme="blue" :label="`Insurer: ${c.insurer}`" class="max-w-full truncate" />
						<Badge v-if="c.approved === false" theme="amber" label="Not approved for credit" />
						<button v-if="c.can_credit && !c.walk_in && !c.insurer" type="button" class="text-xs font-medium text-ink-gray-6 underline-offset-2 hover:text-ink-gray-9 hover:underline" @click="creditOpen = true">{{ c.approved === false ? "Approve for credit" : "Credit terms" }}</button>
					</div>
				</div>
				<div class="ms-auto flex shrink-0 flex-wrap justify-end gap-1">
					<RouterLink v-if="c.can_pay && c.owing > 0 && !c.insurer && !c.walk_in" :to="`/pay-in/${encodeURIComponent(c.name)}`">
						<Button variant="solid" size="sm" icon-left="lucide-hand-coins">Take payment</Button>
					</RouterLink>
					<a v-if="c.till && !c.walk_in" :href="`/pos?customer=${encodeURIComponent(c.name)}`" target="_blank" rel="noopener" title="Opens the till with this customer chosen">
						<Button variant="subtle" size="sm" icon-left="lucide-shopping-cart">Sell</Button>
					</a>
					<RouterLink v-if="c.statement && statementHere" :to="{ path: '/report/customer-statement', query: { customer: c.name } }"><Button variant="subtle" size="sm" icon-left="lucide-file-text">Statement</Button></RouterLink>
					<a v-else-if="c.statement" :href="statementUrl"><Button variant="subtle" size="sm" icon-left="lucide-file-text">Statement</Button></a>
					<a :href="`/app/customer/${encodeURIComponent(c.name)}`" title="Open in the desk"><Button variant="ghost" size="sm" icon="lucide-external-link" label="Open in the desk" /></a>
				</div>
			</section>

			<section v-if="!c.walk_in" class="mt-4 grid grid-cols-3 gap-2">
				<div class="rounded-6 border border-outline-gray-1 bg-surface-base px-3 py-2.5">
					<div class="text-xs text-ink-gray-5">Owes</div>
					<div class="mt-0.5 text-sm font-semibold tabular-nums sm:text-base" :class="c.owing > 0 ? 'text-ink-amber-7' : 'text-ink-gray-9'">{{ money(c.owing) }}</div>
				</div>
				<div class="rounded-6 border border-outline-gray-1 bg-surface-base px-3 py-2.5">
					<div class="text-xs text-ink-gray-5">In credit</div>
					<div class="mt-0.5 text-sm font-semibold tabular-nums sm:text-base" :class="c.credit > 0 ? 'text-ink-green-7' : 'text-ink-gray-9'">{{ money(c.credit) }}</div>
				</div>
				<div class="rounded-6 border border-outline-gray-1 bg-surface-base px-3 py-2.5">
					<div class="text-xs text-ink-gray-5">Credit limit</div>
					<div class="mt-0.5 text-sm font-semibold tabular-nums sm:text-base text-ink-gray-9">{{ c.credit_limit ? money(c.credit_limit) : "None" }}</div>
					<div v-if="c.credit_limit" class="text-xs text-ink-gray-5">{{ money(Math.max(c.credit_limit - c.owing, 0)) }} left</div>
				</div>
			</section>

			<div class="mt-5 grid items-start gap-5" :class="hasCare ? '@3xl:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]' : ''">
			<div v-if="!hasCare && c.vitals && !c.walk_in" class="@3xl:col-span-2 -mb-2">
				<RouterLink :to="`/vitals/${encodeURIComponent(c.name)}`"><Button variant="subtle" size="sm" icon-left="lucide-activity">Record vitals</Button></RouterLink>
			</div>
			<section v-if="hasCare">
				<div class="mb-2.5">
					<h3 class="text-xs font-medium uppercase tracking-wide text-ink-gray-5">Medication</h3>
					<div class="mt-2 flex flex-wrap items-center gap-1.5">
						<RouterLink v-if="c.can_medication" :to="{ path: '/medication/new', query: { patient: c.name } }"><Button variant="subtle" size="sm" icon-left="lucide-plus">Medicine</Button></RouterLink>
						<RouterLink v-if="c.vitals" :to="`/vitals/${encodeURIComponent(c.name)}`"><Button variant="subtle" size="sm" icon-left="lucide-activity">Record vitals</Button></RouterLink>
						<RouterLink v-if="c.can_refer" :to="{ path: '/referrals', query: { patient: c.name } }"><Button variant="subtle" size="sm" icon-left="lucide-send">Refer</Button></RouterLink>
						<a v-if="c.record_url" :href="c.record_url" target="_blank" rel="noopener"><Button variant="subtle" size="sm" icon-left="lucide-printer">Health record</Button></a>
					</div>
				</div>
				<ul v-if="c.care.medications.length" class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
					<li v-for="m in c.care.medications" :key="m.name" class="relative flex items-center gap-3 px-4 py-2.5" :class="c.can_medication ? 'hover:bg-surface-gray-1' : ''">
						<RouterLink v-if="c.can_medication" :to="`/medication/${encodeURIComponent(m.name)}`" class="absolute inset-0" :aria-label="`Open ${m.medicine}`" />
						<div class="min-w-0 flex-1">
							<div class="truncate text-sm text-ink-gray-9">{{ m.medicine }}</div>
							<div class="truncate text-xs text-ink-gray-5">{{ [m.dose, m.condition].filter(Boolean).join(" · ") }}</div>
						</div>
						<Badge v-if="m.days != null" :theme="m.days < 0 ? 'red' : m.days <= 7 ? 'amber' : 'gray'" :label="due(m.days)" />
					</li>
				</ul>
				<div v-if="c.care.check" class="mt-2 rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-2.5 text-sm">
					<div class="flex items-center justify-between gap-2">
						<span class="text-ink-gray-9">Last health check</span>
						<span class="text-xs text-ink-gray-5">{{ date(c.care.check.date) }}</span>
					</div>
					<div class="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-xs text-ink-gray-6">
						<span v-if="c.care.check.bp">BP {{ c.care.check.bp }}<span v-if="flagged(c.care.check.bp_flag)" class="text-ink-red-7"> · {{ c.care.check.bp_flag }}</span></span>
						<span v-for="t in c.care.check.tests" :key="t.test">{{ t.test }} {{ t.result }}<span v-if="flagged(t.flag)" class="text-ink-red-7"> · {{ t.flag }}</span></span>
					</div>
				</div>
			</section>

			<section v-if="c.wecare && !c.walk_in">
				<h3 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">WeCare</h3>
				<div class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3">
					<div v-if="c.wecare.name" class="flex flex-wrap items-center gap-2 text-sm">
						<RouterLink :to="`/wecare/${encodeURIComponent(c.wecare.name)}`" class="font-medium text-ink-gray-9 hover:underline">Their WeCare</RouterLink>
						<Badge :theme="{ Active: 'green', Paused: 'amber', Ended: 'gray' }[c.wecare.status]" :label="c.wecare.status" />
						<span v-if="c.wecare.days !== null" class="text-xs" :class="c.wecare.days < 0 ? 'text-ink-red-7' : 'text-ink-gray-5'">next follow-up {{ c.wecare.days < 0 ? `overdue ${-c.wecare.days}d` : c.wecare.days === 0 ? "today" : date(c.wecare.next_follow_up) }}</span>
					</div>
					<div v-else class="text-sm text-ink-gray-6">Not in WeCare.</div>
					<ul v-if="c.wecare.courses?.length" class="mt-2 space-y-1">
						<li v-for="k in c.wecare.courses" :key="k.name" class="flex items-center gap-2 text-xs text-ink-gray-6">
							<span class="lucide-pill size-3.5 text-ink-blue-7" />
							<RouterLink :to="`/wecare/course/${encodeURIComponent(k.name)}`" class="text-ink-gray-8 hover:underline">{{ k.condition }} course</RouterLink>
							<span>· last dose {{ date(k.end_date) }}<span v-if="k.next_check"> · check {{ date(k.next_check) }}</span></span>
						</li>
					</ul>
					<div class="mt-3 flex flex-wrap gap-1.5">
						<RouterLink v-if="!c.wecare.name" :to="{ path: '/wecare/new', query: { patient: c.name } }"><Button variant="subtle" size="sm" icon-left="lucide-user-plus">Enrol in WeCare</Button></RouterLink>
						<RouterLink v-else-if="c.wecare.status === 'Active'" :to="{ path: '/wecare/follow-up/new', query: { enrolment: c.wecare.name } }"><Button variant="subtle" size="sm" icon-left="lucide-clipboard-plus">Follow up</Button></RouterLink>
						<Button variant="subtle" size="sm" icon-left="lucide-pill" :loading="starting" @click="startCourse">Start a course</Button>
					</div>
				</div>
			</section>

			<section>
				<h3 class="mb-1.5 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Recent sales</h3>
				<div v-if="c.walk_in && c.can_return" class="mb-2 text-xs text-ink-gray-5">Walk-in sales are refunded in cash at the till.</div>
				<div v-if="!c.sales.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-6 text-center text-sm text-ink-gray-5">No sales yet.</div>
				<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
					<li v-for="s in c.sales" :key="s.name" class="flex items-center gap-3 px-4 py-2.5">
						<div class="min-w-0 flex-1">
							<div class="truncate text-sm" :class="s.is_return ? 'text-ink-gray-6' : 'text-ink-gray-9'">
								{{ s.is_return ? `Return on ${s.return_against}` : `${s.items} ${s.items === 1 ? "item" : "items"}` }}
							</div>
							<div class="truncate text-xs text-ink-gray-5">{{ date(s.posting_date) }} · {{ s.name }}</div>
						</div>
						<div class="shrink-0 text-right">
							<div class="text-sm tabular-nums" :class="s.is_return ? 'text-ink-green-7' : 'text-ink-gray-9'">{{ money(s.total) }}</div>
							<div v-if="!s.is_return && s.outstanding_amount > 0" class="text-xs tabular-nums text-ink-amber-7">owes {{ money(s.outstanding_amount) }}</div>
							<div v-else-if="s.all_back" class="text-xs text-ink-gray-5">All returned</div>
							<div v-else-if="s.returned > 0" class="text-xs tabular-nums text-ink-gray-5">{{ money(s.returned) }} returned</div>
						</div>
						<RouterLink v-if="canReturn(s)" :to="`/return/${encodeURIComponent(s.name)}`" :aria-label="`Return items from ${s.name}`">
							<Button v-if="isMobile" variant="subtle" size="md" icon="lucide-undo-2" label="Return" />
							<Button v-else variant="subtle" size="sm" icon-left="lucide-undo-2">Return</Button>
						</RouterLink>
						<RouterLink v-else :to="`/doc/sales-invoice/${encodeURIComponent(s.name)}`" class="size-8 grid shrink-0 place-items-center rounded-4 text-ink-gray-5 hover:text-ink-gray-9" :aria-label="`View ${s.name}`">
							<span class="lucide-chevron-right size-4" />
						</RouterLink>
					</li>
				</ul>
			</section>
			</div>
		</template>
		<CreditDialog v-if="c?.can_credit" v-model:open="creditOpen" :customer="c.name" :label="c.customer_name" @saved="onCredit" />
	</div>
</template>

<script setup>
import DetailSkeleton from "@/components/skeletons/DetailSkeleton.vue";
import { computed, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import { Badge, Button } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import CreditDialog from "@/components/CreditDialog.vue";
import { api, errorText } from "@/api";
import { bootNow } from "@/boot";
import { date, money } from "@/format";
import { isMobile } from "@/screen";

const props = defineProps({ name: String });
const emit = defineEmits(["loaded"]);
const router = useRouter();
const starting = ref(false);
// a course: on their WeCare (filled in from their latest sale of a course medicine), or enrol first
async function startCourse() {
	starting.value = true;
	try {
		const r = await api("rx_ui.api.wecare.start", { patient: c.value.name });
		const inv = r.invoice ? { invoice: r.invoice } : {};
		router.push(r.enrolment ? { path: "/wecare/course/new", query: { enrolment: r.enrolment, ...inv } } : { path: "/wecare/new", query: { patient: c.value.name, course: 1, ...inv } });
	} catch (e) {
		error.value = errorText(e);
	} finally {
		starting.value = false;
	}
}
const c = ref(null);
const error = ref("");
const creditOpen = ref(false);

function onCredit(r) {
	c.value.approved = c.value.approved === null ? null : r.allow;
	if (r.credit_limit) c.value.credit_limit = r.credit_limit;
}

onMounted(async () => {
	try {
		c.value = await api("rx_ui.api.customers.card", { customer: props.name });
		emit("loaded", c.value);
	} catch (e) {
		error.value = errorText(e);
	}
});

// the statement opens in RxPharm Plus's Reports when the person has it there, else in the desk
const statementHere = (bootNow()?.actions || []).some((a) => a.key === "report/customer-statement");
const statementUrl = computed(() => `/app/query-report/Customer Statement?customer=${encodeURIComponent(props.name)}`);
const canReturn = (s) => c.value.can_return && !c.value.walk_in && !c.value.insurer && !s.is_return && !s.all_back;
const hasCare = computed(() => !!(c.value?.care && !c.value.walk_in && (c.value.care.medications.length || c.value.care.check || c.value.can_medication)));
const flagged = (f) => f && !/^(normal|ok)$/i.test(f);

function due(days) {
	if (days < 0) return `Overdue ${-days} ${-days === 1 ? "day" : "days"}`;
	if (days === 0) return "Due today";
	return `Due in ${days} ${days === 1 ? "day" : "days"}`;
}
</script>
