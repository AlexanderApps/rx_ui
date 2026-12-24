<!-- /credit: who buys on account (rx_setup's Rx Credit Customer, through rx_ui.api.credit).
     Customers: search, allowed / stopped / turned off, what each owes and how much is overdue,
     their limit and days; add or change one (Rx Setup makes or updates the customer).
     Groups: the credit groups (everyone in one may buy on account, its limit and days).
     Setup: Settings' credit section. Each tab loads when opened. -->
<template>
	<PageTop title="Credit customers" :subtitle="o ? (o.approved_only ? 'Only approved customers buy on account' : 'Anyone may buy on account (Setup)') : 'Who buys on account'" back="/">
		<template #actions>
			<a href="/app/rx-credit-customer" title="In the desk"><Button variant="ghost" size="sm" icon-left="lucide-external-link">In the desk</Button></a>
			<Button v-if="tab === 'customers'" variant="solid" size="sm" icon-left="lucide-plus" @click="edit(null)">Add</Button>
		</template>
		<template #mobile>
			<a href="/app/rx-credit-customer"><Button variant="ghost" size="md" icon="lucide-external-link" label="In the desk" /></a>
			<Button v-if="tab === 'customers'" variant="ghost" size="md" icon="lucide-plus" label="Add a credit customer" @click="edit(null)" />
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<StickyBar class="mb-4">
			<Tabs :key="tabs.map((t) => t.k).join()" :model-value="tab" @update:model-value="go">
				<TabList class="overflow-x-auto [scrollbar-width:none]">
					<TabTrigger v-for="t in tabs" :key="t.k" :value="t.k" :label="t.l" :icon-left="t.icon" />
				</TabList>
			</Tabs>
		</StickyBar>
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<ListSkeleton v-if="!o && !error" class="mt-2" end="amount" />

		<!-- CUSTOMERS -->
		<template v-else-if="o && tab === 'customers'">
			<StickyBar>
				<label class="mb-3 flex h-9 items-center gap-2 rounded-4 border border-outline-gray-2 bg-surface-base px-3">
					<span class="lucide-search size-4 shrink-0 text-ink-gray-5" />
					<input v-model="txt" type="search" class="min-w-0 flex-1 border-0 bg-transparent p-0 text-sm shadow-none focus:ring-0" placeholder="Name or TIN" aria-label="Find a credit customer" @input="later" />
				</label>
				<div class="mb-3 rx-chips flex flex-wrap gap-1.5">
					<button v-for="s in SHOW" :key="s.k" type="button" :data-empty="!!s.k && !o.counts[s.k]" class="inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs" :class="show === s.k ? 'border-transparent bg-surface-gray-9 text-ink-gray-1' : 'border-outline-gray-2 text-ink-gray-7'" @click="show = s.k; load()">
						{{ s.l }}<span v-if="s.k" class="tabular-nums opacity-70">{{ o.counts[s.k] || 0 }}</span>
					</button>
				</div>
			</StickyBar>
			<div v-if="!o.rows.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">{{ txt || show ? "Nobody here." : "No credit customers yet. Add the organizations and people who buy on account." }}</div>
			<ul v-else class="relative divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<RxLoader cover :show="loading" compact />
				<li v-for="r in o.rows" :key="r.name">
					<button type="button" class="block w-full px-4 py-2.5 text-start hover:bg-surface-gray-1" @click="edit(r)">
						<div class="flex items-center gap-2">
							<span class="min-w-0 truncate text-sm text-ink-gray-9">{{ r.customer_name }}</span>
							<Badge v-if="!r.enabled" theme="gray" label="Off" />
							<Badge v-else-if="!r.allow_credit" theme="red" label="Stopped" />
							<Badge v-if="!r.customer" theme="blue" label="Setting up" />
							<span class="ms-auto shrink-0 text-sm tabular-nums" :class="r.overdue ? 'text-ink-red-7' : 'text-ink-gray-8'">{{ r.outstanding ? m(r.outstanding) : "—" }}</span>
						</div>
						<div class="mt-0.5 flex flex-wrap justify-between gap-x-3 text-xs text-ink-gray-5">
							<span>{{ [r.customer_type === "Individual" ? "Person" : "Organization", r.customer_group, r.tax_id].filter(Boolean).join(" · ") }}</span>
							<span class="tabular-nums"><span v-if="r.overdue" class="text-ink-red-7">{{ m(r.overdue) }} overdue · </span>{{ r.credit_limit ? `limit ${m(r.credit_limit)}` : "group's limit" }} · {{ r.payment_days ? `${r.payment_days} days` : "group's days" }}</span>
						</div>
					</button>
				</li>
			</ul>
			<div v-if="o.more" class="mt-3 flex justify-end">
				<Button variant="subtle" size="sm" :loading="loading" @click="load(true)">Show more</Button>
			</div>
		</template>

		<!-- GROUPS -->
		<template v-else-if="o && tab === 'groups'">
			<section class="rounded-6 border border-outline-gray-1 bg-surface-base">
				<div class="border-b border-outline-gray-1 px-4 py-3">
					<h3 class="text-sm font-medium text-ink-gray-8">Credit groups</h3>
					<p class="mt-0.5 text-xs text-ink-gray-5">A customer's own limit and days win over their group's. "Everyone may buy on account" counts when credit is for approved customers only. A new name becomes a customer group.</p>
				</div>
				<div class="hidden grid-cols-[minmax(0,1fr)_8rem_8rem_6rem_2.5rem] gap-2 border-b border-outline-gray-1 px-4 py-2 text-xs font-medium text-ink-gray-5 @2xl:grid">
					<span>Group</span><span>On account</span><span class="text-end">Limit ({{ o.currency }})</span><span class="text-end">Days to pay</span><span />
				</div>
				<datalist id="rx-credit-groups"><option v-for="g in allGroups" :key="g" :value="g" /></datalist>
				<ul class="divide-y divide-outline-gray-1">
					<li v-for="(g, i) in gr.rows" :key="g._k" class="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-2 px-4 py-2 @2xl:grid-cols-[minmax(0,1fr)_8rem_8rem_6rem_2.5rem]" :class="dupGroups.has(i) ? 'bg-surface-red-2' : ''">
						<input v-model="g.group_name" list="rx-credit-groups" :disabled="!o.can_groups" class="col-span-2 h-8 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2 text-sm @2xl:col-span-1" placeholder="Group" :aria-label="`Group ${i + 1}`" />
						<Checkbox v-model="g.allow_credit" size="sm" :disabled="!o.can_groups" label="Everyone" />
						<input v-model.number="g.credit_limit" type="number" min="0" step="0.01" placeholder="No limit" :disabled="!o.can_groups" class="h-8 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2 text-end text-sm tabular-nums" :aria-label="`Limit for ${g.group_name || 'group'}`" />
						<input v-model.number="g.payment_days" type="number" min="0" max="365" step="1" placeholder="None" :disabled="!o.can_groups" class="h-8 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2 text-end text-sm tabular-nums" :aria-label="`Days to pay for ${g.group_name || 'group'}`" />
						<Button v-if="o.can_groups" variant="ghost" size="sm" icon="lucide-x" :label="`Remove ${g.group_name || 'group'}`" @click="gr.rows.splice(i, 1)" />
					</li>
					<li v-if="!gr.rows.length" class="px-4 py-6 text-center text-sm text-ink-gray-5">No credit groups.</li>
				</ul>
				<div v-if="o.can_groups" class="flex items-center justify-between gap-3 border-t border-outline-gray-1 px-4 py-3">
					<Button variant="subtle" size="sm" icon-left="lucide-plus" @click="gr.rows.push({ group_name: '', allow_credit: true, credit_limit: null, payment_days: 30, _k: ++key })">Add group</Button>
					<span v-if="dupGroups.size" class="text-xs text-ink-red-6">A group is listed twice.</span>
				</div>
				<p v-else class="border-t border-outline-gray-1 px-4 py-3 text-xs text-ink-gray-5">Only the owner changes the credit groups.</p>
			</section>
			<div v-if="o.can_groups" class="mt-4 flex justify-end gap-2">
				<Button v-if="groupsDirty" variant="ghost" size="md" @click="resetGroups">Undo</Button>
				<Button variant="solid" size="md" icon-left="lucide-check" :loading="busy" :disabled="!groupsDirty || dupGroups.size > 0" @click="saveGroups">Save groups</Button>
			</div>
		</template>

		<!-- SETUP -->
		<template v-else-if="o && tab === 'setup'">
			<LinesSkeleton v-if="!setup" look="cards" :rows="3" />
			<div v-else class="space-y-3">
				<SettingsSection v-for="s in setup" :key="s.key" :meta="s" :start-open="true" @saved="refresh" />
			</div>
		</template>
	</div>
	<CreditCustomerDialog v-model:open="dlg" :row="editing" :groups="allGroups" :currency="o?.currency" @saved="refresh" />
</template>

<script setup>
import StickyBar from "@/components/StickyBar.vue";
import { computed, reactive, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Badge, Button, Checkbox, TabList, Tabs, TabTrigger, toast } from "frappe-ui";
import CreditCustomerDialog from "@/components/CreditCustomerDialog.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import RxLoader from "@/components/RxLoader.vue";
import LinesSkeleton from "@/components/skeletons/LinesSkeleton.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import SettingsSection from "@/components/settings/SettingsSection.vue";
import { api, errorText } from "@/api";
import { bootNow } from "@/boot";
import { money } from "@/format";

const route = useRoute();
const router = useRouter();
const SHOW = [
	{ k: "", l: "All" },
	{ k: "allowed", l: "Allowed" },
	{ k: "stopped", l: "Stopped" },
	{ k: "off", l: "Off" },
];
const canSettings = computed(() => (bootNow()?.actions || []).some((a) => a.key === "settings"));
const tabs = computed(() => [
	{ k: "customers", l: "Customers", icon: "lucide-users" },
	{ k: "groups", l: "Groups", icon: "lucide-layers" },
	...(canSettings.value ? [{ k: "setup", l: "Setup", icon: "lucide-settings" }] : []),
]);
const tab = ref(["groups", "setup"].includes(route.query.tab) ? route.query.tab : "customers");
const o = ref(null);
const error = ref("");
const loading = ref(false);
const busy = ref(false);
const txt = ref("");
const show = ref("");
const dlg = ref(false);
const editing = ref(null);
const groupNames = ref([]);
const setup = ref(null);
let key = 0;
let timer = null;

const m = (v) => money(v, o.value?.currency);
const allGroups = computed(() => [...new Set([...(o.value?.groups || []).map((g) => g.group_name), ...groupNames.value])]);

const gr = reactive({ rows: [] });
const snap = (rows) => JSON.stringify(rows.map((g) => [(g.group_name || "").trim(), !!g.allow_credit, +g.credit_limit || 0, +g.payment_days || 0]));
const groupsDirty = computed(() => !!o.value && snap(gr.rows) !== snap(o.value.groups));
const dupGroups = computed(() => {
	const seen = new Map();
	const out = new Set();
	gr.rows.forEach((g, i) => {
		const k = (g.group_name || "").trim().toLowerCase();
		if (!k) return;
		if (seen.has(k)) out.add(i).add(seen.get(k));
		else seen.set(k, i);
	});
	return out;
});
function resetGroups() {
	gr.rows = (o.value?.groups || []).map((g) => ({ ...g, allow_credit: !!g.allow_credit, credit_limit: g.credit_limit || null, payment_days: g.payment_days || null, _k: ++key }));
}

function go(k) {
	tab.value = k;
	router.replace({ query: k === "customers" ? {} : { tab: k } });
	enter();
}

function later() {
	clearTimeout(timer);
	timer = setTimeout(() => load(), 300);
}

async function load(more = false) {
	loading.value = true;
	error.value = "";
	try {
		const r = await api("rx_ui.api.credit.overview", { txt: txt.value || null, show: show.value || null, start: more ? o.value.rows.length : 0 });
		if (more) o.value = { ...r, rows: [...o.value.rows, ...r.rows] };
		else o.value = r;
		if (!more && !groupsDirty.value) resetGroups();
	} catch (e) {
		error.value = errorText(e);
	} finally {
		loading.value = false;
	}
}

function refresh() {
	load();
}

async function edit(r) {
	editing.value = r;
	dlg.value = true;
	if (!groupNames.value.length) {
		try {
			groupNames.value = await api("rx_ui.api.credit.customer_groups");
		} catch {
			/* the credit groups are enough to pick from */
		}
	}
}

async function saveGroups() {
	busy.value = true;
	error.value = "";
	try {
		const r = await api("rx_ui.api.credit.save_groups", { rows: gr.rows.map(({ _k, ...g }) => ({ ...g, allow_credit: g.allow_credit ? 1 : 0 })) });
		o.value = { ...o.value, groups: r.groups };
		resetGroups();
		toast.success("Credit groups saved");
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}

async function enter() {
	try {
		if (tab.value === "groups" && !groupNames.value.length) groupNames.value = await api("rx_ui.api.credit.customer_groups");
		if (tab.value === "setup" && !setup.value) {
			setup.value = (await api("rx_ui.api.settings.index")).groups.flatMap((g) => g.sections).filter((s) => s.key === "sb_credit_customers");
		}
	} catch (e) {
		error.value = errorText(e);
	}
}

load();
enter();
</script>
