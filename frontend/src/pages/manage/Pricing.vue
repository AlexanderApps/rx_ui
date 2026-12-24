<!-- /pricing: prices from cost (rx_setup.pricing, through rx_ui.api.pricing for the rules and
     lists). Prices: items with cost, current price, the rule's price and margin, by what needs
     doing (to raise, no price, above the rule, no cost…); tick and set them. Markups: the
     default, by item group, how a price is updated. Rules: Rx Setup's price rules. Price
     lists: ERPNext's. Setup: Settings' Pricing sections. Each tab loads when opened. -->
<template>
	<PageTop desk="/app/item-price" title="Pricing" :subtitle="o ? (o.enabled ? 'Prices are set from cost when stock comes in' : 'Prices from cost are off (Setup)') : 'Markups, price rules, price lists'" back="/" />
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<StickyBar class="mb-4">
			<Tabs :model-value="tab" @update:model-value="go">
				<TabList class="overflow-x-auto [scrollbar-width:none]">
					<TabTrigger v-for="t in TABS" :key="t.k" :value="t.k" :label="t.l" :icon-left="t.icon" />
				</TabList>
			</Tabs>
		</StickyBar>
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<TableSkeleton v-if="!o && !error" :cols="6" />

		<!-- PRICES -->
		<template v-else-if="o && tab === 'prices'">
			<StickyBar>
				<div class="mb-3 flex flex-wrap items-center gap-2">
					<div v-if="o.rules.length > 1 || rulesInfo?.rules?.length > 1" class="w-56"><Choice v-model="rule" :options="(rulesInfo?.rules || []).map((r) => ({ value: r.key, label: r.label }))" label="Rule" @change="loadPrices(0)" /></div>
					<div class="w-48"><Choice v-model="group" :options="[{ value: '', label: 'All item groups' }, ...(rulesInfo?.item_groups || [])]" label="Item group" @change="loadPrices(0)" /></div>
					<label class="flex h-9 min-w-[12rem] flex-1 items-center gap-2 rounded-4 border border-outline-gray-2 bg-surface-base px-3">
						<span class="lucide-search size-4 shrink-0 text-ink-gray-5" />
						<input v-model="search" type="search" class="min-w-0 flex-1 border-0 bg-transparent p-0 text-sm shadow-none focus:ring-0" placeholder="Item" aria-label="Find an item" @input="later" />
					</label>
				</div>
				<div v-if="p" class="mb-3 rx-chips flex flex-wrap gap-1.5">
					<button v-for="s in STATUSES" :key="s.k" type="button" :data-empty="s.k !== 'all' && !p.counts[s.k]" class="inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs" :class="show === s.k ? 'border-transparent bg-surface-gray-9 text-ink-gray-1' : 'border-outline-gray-2 text-ink-gray-7'" @click="show = s.k; loadPrices(0)">
						{{ s.l }}<span v-if="s.k !== 'all'" class="tabular-nums opacity-70">{{ p.counts[s.k] || 0 }}</span>
					</button>
				</div>
			</StickyBar>
			<TableSkeleton v-if="!p" :cols="6" />
			<template v-else>
				<div v-if="!p.rows.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">Nothing here.</div>
				<div v-else class="relative overflow-x-auto rounded-6 border border-outline-gray-1 bg-surface-base">
					<RxLoader cover :show="loading" compact />
					<table class="w-full text-sm">
						<thead class="border-b border-outline-gray-1 text-xs text-ink-gray-5">
							<tr>
								<th class="w-8 px-3 py-2"><Checkbox :model-value="changeable.length > 0 && changeable.every((r) => picked.has(r.item_code))" size="sm" aria-label="Pick all that change" @update:model-value="(v) => changeable.forEach((r) => (v ? picked.add(r.item_code) : picked.delete(r.item_code)))" /></th>
								<th class="px-2 py-2 text-start font-normal">Item</th>
								<th class="px-2 py-2 text-end font-normal">Cost</th>
								<th class="px-2 py-2 text-end font-normal">Markup</th>
								<th class="px-2 py-2 text-end font-normal">Now</th>
								<th class="px-2 py-2 text-end font-normal">By the rule</th>
								<th class="px-3 py-2 text-end font-normal">Margin</th>
							</tr>
						</thead>
						<tbody class="divide-y divide-outline-gray-1">
							<tr v-for="r in p.rows" :key="r.item_code">
								<td class="px-3 py-2"><Checkbox v-if="r.changes" :model-value="picked.has(r.item_code)" size="sm" :aria-label="`Pick ${r.item_name}`" @update:model-value="(v) => (v ? picked.add(r.item_code) : picked.delete(r.item_code))" /></td>
								<td class="max-w-[16rem] px-2 py-2">
									<RouterLink :to="{ path: '/lookup', query: { item: r.item_code } }" class="block truncate text-ink-gray-9 hover:underline">{{ r.item_name }}</RouterLink>
									<div class="truncate text-xs text-ink-gray-5">{{ [r.item_group, STATUS[r.status]].filter(Boolean).join(" · ") }}</div>
								</td>
								<td class="px-2 py-2 text-end tabular-nums text-ink-gray-7" :title="r.cost_from || ''">{{ r.cost ? m(r.cost) : "—" }}</td>
								<td class="px-2 py-2 text-end tabular-nums text-ink-gray-6" :title="r.markup_from || ''">×{{ r.markup }}</td>
								<td class="px-2 py-2 text-end tabular-nums text-ink-gray-9">{{ r.current ? m(r.current) : "—" }}</td>
								<td class="px-2 py-2 text-end tabular-nums">
									<div :class="r.changes && Math.abs(r.final - r.computed) < 0.005 ? 'font-medium text-ink-amber-7' : 'text-ink-gray-6'">{{ r.computed ? m(r.computed) : "—" }}</div>
									<div v-if="r.computed && Math.abs(r.final - r.computed) >= 0.005" class="text-xs" :class="r.changes ? 'text-ink-amber-7' : 'text-ink-gray-5'">{{ r.changes ? `sets ${m(r.final)}` : r.status === "fixed" ? "kept fixed" : `keeps ${m(r.final)}` }}</div>
								</td>
								<td class="px-3 py-2 text-end tabular-nums" :class="r.margin !== null && r.margin < 15 ? 'text-ink-red-7' : 'text-ink-gray-6'">{{ r.margin !== null ? `${r.margin}%` : "—" }}</td>
							</tr>
						</tbody>
					</table>
				</div>
				<div class="mt-3 flex flex-wrap items-center gap-2">
					<span class="me-auto text-xs text-ink-gray-5">{{ p.rows.length }} of {{ p.total }}{{ p.rule?.price_list ? ` · ${p.rule.price_list}` : "" }}</span>
					<Button v-if="p.rows.length < p.total" variant="ghost" size="sm" @click="loadPrices(p.rows.length, true)">Show more</Button>
					<Button variant="solid" size="sm" icon-left="lucide-check" :loading="busy === 'apply'" :disabled="!picked.size" @click="apply">Set {{ picked.size || "" }} {{ picked.size === 1 ? "price" : "prices" }}</Button>
				</div>
			</template>
		</template>

		<!-- MARKUPS -->
		<template v-else-if="o && tab === 'markups'">
			<TableSkeleton v-if="!mkInfo" :cols="4" :rows="5" />
			<div v-else class="space-y-4">
				<section class="flex flex-wrap items-end gap-x-6 gap-y-3 rounded-6 border border-outline-gray-1 bg-surface-base p-4">
					<label class="block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">Default markup (× cost)</span>
						<span class="flex items-center gap-2">
							<input v-model.number="mk.markup" type="number" min="1" max="10" step="0.01" placeholder="1.40" class="h-9 w-28 rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-end text-sm tabular-nums" />
							<span class="text-xs tabular-nums text-ink-gray-5">{{ gp(mk.markup) }}% gross profit</span>
						</span>
					</label>
					<label class="block w-56">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">When an item already has a price</span>
						<Choice v-model="mk.update" :options="UPDATES" label="Update" />
					</label>
					<p class="basis-full text-xs text-ink-gray-5">Prices round up to {{ m(mkInfo.round_to) }}. An item's own markup wins over its group's, a group's over the default.</p>
				</section>
				<section class="rounded-6 border border-outline-gray-1 bg-surface-base">
					<div class="border-b border-outline-gray-1 px-4 py-3">
						<h3 class="text-sm font-medium text-ink-gray-8">Markup by item group</h3>
						<p class="mt-0.5 text-xs text-ink-gray-5">"Every price list" applies to all of them; a row for one price list wins over it for the same group.</p>
					</div>
					<div class="hidden grid-cols-[minmax(0,1fr)_minmax(0,1fr)_7rem_5.5rem_2.5rem] gap-2 border-b border-outline-gray-1 px-4 py-2 text-xs font-medium text-ink-gray-5 @2xl:grid">
						<span>Item group</span><span>Price list</span><span class="text-end">Markup (× cost)</span><span class="text-end">Gross profit</span><span />
					</div>
					<ul class="divide-y divide-outline-gray-1">
						<li v-for="(g, i) in mk.rows" :key="g._k" class="grid grid-cols-[minmax(0,1fr)_auto_auto] items-center gap-2 px-4 py-2 @2xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_7rem_5.5rem_2.5rem]" :class="dupes.has(i) ? 'bg-surface-red-2' : ''">
							<div class="col-span-3 @2xl:col-span-1"><Choice v-model="g.item_group" :options="mkInfo.item_groups" label="Item group" placeholder="Item group" :searchable="true" /></div>
							<div class="col-span-3 @2xl:col-span-1"><Choice v-model="g.price_list" :options="[{ value: '', label: 'Every price list' }, ...mkInfo.price_lists]" label="Price list" :searchable="true" /></div>
							<div class="flex items-center gap-2 @2xl:justify-end">
								<span class="text-xs text-ink-gray-5 @2xl:hidden">Markup ×</span>
								<input v-model.number="g.markup" type="number" min="1" max="10" step="0.01" class="h-8 w-24 rounded-4 border border-outline-gray-2 bg-surface-base px-2 text-end text-sm tabular-nums" :aria-label="`Markup for ${g.item_group || 'row ' + (i + 1)}`" />
							</div>
							<span class="text-end text-sm tabular-nums text-ink-gray-6">{{ gp(g.markup) }}%<span class="text-xs text-ink-gray-5 @2xl:hidden"> GP</span></span>
							<Button variant="ghost" size="sm" icon="lucide-x" :label="`Remove ${g.item_group || 'row'}`" @click="mk.rows.splice(i, 1)" />
						</li>
						<li v-if="!mk.rows.length" class="px-4 py-6 text-center text-sm text-ink-gray-5">No markups by group: every item uses the default.</li>
					</ul>
					<div class="flex items-center justify-between gap-3 border-t border-outline-gray-1 px-4 py-3">
						<Button variant="subtle" size="sm" icon-left="lucide-plus" @click="addMarkupRow">Add row</Button>
						<span v-if="dupes.size" class="text-xs text-ink-red-6">A group is listed twice for the same price list.</span>
					</div>
				</section>
				<div class="flex justify-end gap-2">
					<Button v-if="mkDirty" variant="ghost" size="md" @click="resetMarkups">Undo</Button>
					<Button variant="solid" size="md" icon-left="lucide-check" :loading="busy === 'markups'" :disabled="!mkDirty || dupes.size > 0 || mk.rows.some((r) => !r.item_group || !(r.markup >= 1 && r.markup <= 10))" @click="saveMarkups">Save markups</Button>
				</div>
			</div>
		</template>

		<!-- RULES -->
		<template v-else-if="o && tab === 'rules'">
			<div class="mb-3 flex items-center">
				<p class="me-auto text-sm text-ink-gray-6">{{ o.rules.length ? "Which lists are priced, from what." : "No rules: purchases price the Setup's price list from cost." }}</p>
				<Button v-if="o.can_rules" variant="solid" size="sm" icon-left="lucide-plus" @click="editRule(null)">New rule</Button>
			</div>
			<ul v-if="o.rules.length" class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<li v-for="r in o.rules" :key="r.idx" class="flex items-center gap-3 px-4 py-2.5" :class="r.disabled ? 'opacity-60' : ''">
					<span class="lucide-tag size-4 shrink-0 text-ink-gray-5" />
					<div class="min-w-0 flex-1">
						<div class="flex items-center gap-2 text-sm text-ink-gray-9">{{ r.price_list }}<Badge v-if="r.disabled" theme="gray" label="Off" /></div>
						<div class="truncate text-xs text-ink-gray-5">{{ describe(r) }}</div>
					</div>
					<template v-if="o.can_rules">
						<Button variant="ghost" size="sm" icon="lucide-pencil" :label="`Change ${r.price_list}`" @click="editRule(r)" />
						<Button variant="ghost" size="sm" icon="lucide-trash-2" :label="`Remove ${r.price_list}`" @click="removeRule(r)" />
					</template>
				</li>
			</ul>
			<PriceRuleDialog v-model:open="ruleOpen" :rule="ruleEdit" :price-lists="o.price_lists" :kinds="o.warehouse_kinds" @saved="(x) => (o = { ...o, ...x }, (rulesInfo = null))" />
		</template>

		<!-- PRICE LISTS -->
		<template v-else-if="o && tab === 'lists'">
			<section v-if="o.can_lists" class="mb-4 flex flex-wrap items-end gap-2 rounded-6 border border-outline-gray-1 bg-surface-base p-3">
				<label class="block min-w-[12rem] flex-1">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">New price list</span>
					<input v-model="nl.name" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="e.g. Wholesale, NHIS" />
				</label>
				<Checkbox v-model="nl.selling" size="sm" label="Selling" class="mb-2" />
				<Checkbox v-model="nl.buying" size="sm" label="Buying" class="mb-2" />
				<Button variant="solid" size="md" icon-left="lucide-plus" :loading="busy === 'list'" :disabled="!nl.name.trim() || !(nl.selling || nl.buying)" @click="addList">Add</Button>
			</section>
			<ul class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<li v-for="l in o.price_lists" :key="l.name" class="flex items-center gap-3 px-4 py-2.5" :class="l.enabled ? '' : 'opacity-60'">
					<div class="min-w-0 flex-1">
						<div class="truncate text-sm text-ink-gray-9">{{ l.name }}</div>
						<div class="truncate text-xs text-ink-gray-5">{{ [l.selling && "Selling", l.buying && "Buying", l.currency, `${l.prices} ${l.prices === 1 ? "price" : "prices"}`].filter(Boolean).join(" · ") }}</div>
					</div>
					<Button variant="subtle" size="sm" :loading="busy === l.name" @click="toggleList(l)">{{ l.enabled ? "Turn off" : "Turn on" }}</Button>
				</li>
			</ul>
		</template>

		<!-- SETUP -->
		<template v-else-if="o && tab === 'setup'">
			<LinesSkeleton v-if="!setup" look="cards" :rows="3" />
			<p v-else-if="!setup.length" class="text-sm text-ink-gray-5">Only the owner sets this up.</p>
			<div v-else class="space-y-2">
				<SettingsSection v-for="s in setup" :key="s.key" :meta="s" :start-open="true" />
			</div>
		</template>
	</div>
</template>

<script setup>
import StickyBar from "@/components/StickyBar.vue";
import { computed, reactive, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Badge, Button, Checkbox, TabList, Tabs, TabTrigger, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import PriceRuleDialog from "@/components/PriceRuleDialog.vue";
import RxLoader from "@/components/RxLoader.vue";
import TableSkeleton from "@/components/skeletons/TableSkeleton.vue";
import LinesSkeleton from "@/components/skeletons/LinesSkeleton.vue";
import SettingsSection from "@/components/settings/SettingsSection.vue";
import { api, errorText } from "@/api";
import { bootNow } from "@/boot";
import { money } from "@/format";
import { confirmAction } from "@/leave";

const TABS = [
	{ k: "prices", l: "Prices", icon: "lucide-tag" },
	{ k: "markups", l: "Markups", icon: "lucide-percent" },
	{ k: "rules", l: "Rules", icon: "lucide-list-checks" },
	{ k: "lists", l: "Price lists", icon: "lucide-list" },
	{ k: "setup", l: "Setup", icon: "lucide-settings" },
];
const STATUSES = [
	{ k: "all", l: "All" },
	{ k: "raise", l: "To raise" },
	{ k: "no_price", l: "No price" },
	{ k: "above_rule", l: "Above the rule" },
	{ k: "no_cost", l: "No cost yet" },
	{ k: "ok", l: "As the rule" },
	{ k: "fixed", l: "Kept fixed" },
];
const STATUS = Object.fromEntries(STATUSES.map((s) => [s.k, s.l]));
const UPDATES = [
	{ value: "max", label: "The higher of the two (never goes down by itself)" },
	{ value: "min", label: "The lower of the two" },
	{ value: "avg", label: "Half way" },
	{ value: "new", label: "The new one" },
];

const route = useRoute();
const router = useRouter();
const tab = ref(TABS.some((t) => t.k === route.query.tab) ? route.query.tab : "prices");
const o = ref(null);
const error = ref("");
const busy = ref("");
const rulesInfo = ref(null);
const p = ref(null);
const loading = ref(false);
const rule = ref(null);
const group = ref("");
const search = ref("");
const show = ref("raise");
const picked = reactive(new Set());
const mkInfo = ref(null);
const mk = reactive({ markup: null, update: "max", rows: [] });
let mkKey = 0;
const mkSnap = (x) => JSON.stringify([x.markup || null, x.update, x.rows.map((r) => [r.item_group, r.price_list || "", +r.markup || 0])]);
const mkDirty = computed(() => !!mkInfo.value && mkSnap(mk) !== mkSnap(mkInfo.value));
const dupes = computed(() => {
	const seen = new Map();
	const out = new Set();
	mk.rows.forEach((r, i) => {
		if (!r.item_group) return;
		const k = `${r.item_group}\u0000${r.price_list || ""}`;
		if (seen.has(k)) out.add(i).add(seen.get(k));
		else seen.set(k, i);
	});
	return out;
});
const ruleOpen = ref(false);
const ruleEdit = ref(null);
const nl = reactive({ name: "", selling: true, buying: false });
const setup = ref(null);

const m = (v) => money(v, bootNow()?.currency);
const gp = (x) => (x >= 1 ? Math.round((1 - 1 / x) * 1000) / 10 : "—");
const changeable = computed(() => (p.value?.rows || []).filter((r) => r.changes));

function go(k) {
	tab.value = k;
	router.replace({ query: k === "prices" ? {} : { tab: k } });
	enter();
}

function resetMarkups() {
	const x = mkInfo.value;
	Object.assign(mk, { markup: x.markup, update: x.update, rows: x.rows.map((r) => ({ ...r, _k: ++mkKey })) });
}

async function getMarkups() {
	if (mkInfo.value) return;
	mkInfo.value = await api("rx_ui.api.pricing.markups");
	resetMarkups();
}

function addMarkupRow() {
	mk.rows.push({ item_group: "", price_list: "", markup: mk.markup || 1.4, _k: ++mkKey });
}

async function getRules() {
	if (rulesInfo.value) return;
	rulesInfo.value = await api("rx_setup.ui_api.pricing.get_rules");
	rule.value = rule.value || rulesInfo.value.rules?.[0]?.key || null;
}

async function loadPrices(start = 0, more = false) {
	loading.value = true;
	error.value = "";
	try {
		const r = await api("rx_setup.ui_api.pricing.preview", { item_group: group.value || null, search: search.value || null, show: show.value, start, limit: 50, rule: rule.value });
		if (more && p.value) p.value = { ...r, rows: [...p.value.rows, ...r.rows] };
		else {
			p.value = r;
			picked.clear();
		}
	} catch (e) {
		error.value = errorText(e);
	} finally {
		loading.value = false;
	}
}
let timer = null;
function later() {
	clearTimeout(timer);
	timer = setTimeout(() => loadPrices(0), 350);
}

async function apply() {
	busy.value = "apply";
	try {
		const r = await api("rx_setup.ui_api.pricing.apply", { items: [...picked], rule: rule.value });
		toast.success(`${r.changed} ${r.changed === 1 ? "price" : "prices"} set`);
		await loadPrices(0);
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = "";
	}
}

async function saveMarkups() {
	busy.value = "markups";
	error.value = "";
	try {
		mkInfo.value = await api("rx_ui.api.pricing.save_markups", { markup: mk.markup || null, rows: mk.rows.map(({ _k, ...r }) => r), update: mk.update });
		resetMarkups();
		toast.success("Markups saved");
		p.value = null;
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = "";
	}
}

function describe(r) {
	const from = r.based_on === "Price List" ? `from ${r.base_price_list}` : `from cost on ${[r.on_purchase && "purchase", r.on_transfer && "transfer in", r.on_material_receipt && "material receipt", r.on_landed_cost && "landed cost"].filter(Boolean).join(", ") || "nothing"}`;
	const where = r.based_on !== "Price List" && r.inbound_to && r.inbound_to !== "Anywhere" ? ` into ${[r.warehouse_kind, r.warehouse, r.branch].filter(Boolean).join(" ") || r.inbound_to}` : "";
	return [from + where, r.markup ? `×${r.markup}` : "default markup", r.exclude_vat ? "without VAT" : null, r.update || null].filter(Boolean).join(" · ");
}
function editRule(r) {
	ruleEdit.value = r;
	ruleOpen.value = true;
}
async function removeRule(r) {
	if (!(await confirmAction(`Remove the rule for ${r.price_list}?`, "Prices already set stay as they are.", "Remove"))) return;
	try {
		o.value = { ...o.value, ...(await api("rx_ui.api.pricing.remove_rule", { idx: r.idx })) };
		rulesInfo.value = null;
		toast.success("Rule removed");
	} catch (e) {
		error.value = errorText(e);
	}
}

async function addList() {
	busy.value = "list";
	error.value = "";
	try {
		const r = await api("rx_ui.api.pricing.new_price_list", { name: nl.name, selling: nl.selling ? 1 : 0, buying: nl.buying ? 1 : 0 });
		o.value = { ...o.value, price_lists: r.price_lists };
		toast.success(`${nl.name} added`);
		nl.name = "";
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = "";
	}
}
async function toggleList(l) {
	busy.value = l.name;
	error.value = "";
	try {
		o.value = { ...o.value, price_lists: (await api("rx_ui.api.pricing.set_price_list_enabled", { name: l.name, enabled: l.enabled ? 0 : 1 })).price_lists };
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = "";
	}
}

async function enter() {
	error.value = "";
	try {
		if (tab.value === "prices") {
			await getRules();
			if (!p.value) await loadPrices(0);
		} else if (tab.value === "markups") await getMarkups();
		else if (tab.value === "setup" && !setup.value) {
			const can = (bootNow()?.actions || []).some((a) => a.key === "settings");
			setup.value = can ? ((await api("rx_ui.api.settings.index")).groups.find((g) => g.sections.some((s) => s.key === "sb_pricing"))?.sections || []) : [];
		}
	} catch (e) {
		error.value = errorText(e);
	}
}

(async () => {
	try {
		o.value = await api("rx_ui.api.pricing.overview");
		await enter();
	} catch (e) {
		error.value = errorText(e);
	}
})();
</script>
