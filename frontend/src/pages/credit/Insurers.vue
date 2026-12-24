<!-- /insurers: NHIS and private insurers (rx_setup's Rx Insurer, through rx_ui.api.insurers):
     each with its price list and how many items it covers, co-pay, members, what it owes;
     add or change one (Rx Setup makes its customer, account and POS price list); its members
     (Rx Insured Patient, recorded by the POS), searchable. -->
<template>
	<PageTop title="Insurers" subtitle="Who pays for patients' medicines" back="/">
		<template #actions>
			<a href="/app/rx-insurer" title="In the desk"><Button variant="ghost" size="sm" icon-left="lucide-external-link">In the desk</Button></a>
			<Button variant="solid" size="sm" icon-left="lucide-plus" @click="edit(null)">Add insurer</Button>
		</template>
		<template #mobile>
			<a href="/app/rx-insurer"><Button variant="ghost" size="md" icon="lucide-external-link" label="In the desk" /></a>
			<Button variant="ghost" size="md" icon="lucide-plus" label="Add an insurer" @click="edit(null)" />
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<ListSkeleton v-if="!o && !error" class="mt-2" end="amount" />
		<template v-else-if="o">
			<div v-if="!o.rows.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">No insurers yet. Add NHIS or a private insurer to sell on its account at the Manager POS.</div>
			<ul v-else class="space-y-3">
				<li v-for="r in o.rows" :key="r.name" class="overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
					<div class="flex items-start gap-3 px-4 py-3">
						<div class="min-w-0 flex-1">
							<div class="flex flex-wrap items-center gap-2">
								<span class="text-sm font-medium text-ink-gray-9">{{ r.insurer_name }}</span>
								<Badge v-if="!r.enabled" theme="gray" label="Off" />
								<Badge v-else-if="!r.ready" theme="blue" label="Setting up" />
							</div>
							<div class="mt-0.5 text-xs text-ink-gray-5">
								{{ [r.price_list, `${r.covered_items} item${r.covered_items === 1 ? "" : "s"} covered`, r.copay ? `co-pay ${m(r.copay)}` : "no co-pay"].join(" · ") }}
							</div>
							<div class="mt-0.5 text-xs text-ink-gray-5">
								Asks for {{ [r.member_label, r.claim_code_label + (r.require_claim_code ? " (required)" : ""), r.require_prescriber ? "the prescriber" : null].filter(Boolean).join(", ") }}
							</div>
						</div>
						<div class="shrink-0 text-end">
							<div class="text-sm tabular-nums text-ink-gray-8">{{ r.outstanding ? m(r.outstanding) : "—" }}</div>
							<div class="text-xs text-ink-gray-5">owed</div>
						</div>
					</div>
					<div class="flex items-center gap-1 border-t border-outline-gray-1 px-2 py-1.5">
						<Button variant="ghost" size="sm" icon-left="lucide-pencil" @click="edit(r)">Change</Button>
						<Button variant="ghost" size="sm" :icon-left="open[r.name] ? 'lucide-chevron-up' : 'lucide-users'" @click="toggle(r)">Members · {{ r.members }}</Button>
						<RouterLink v-if="r.customer" :to="`/customers/${encodeURIComponent(r.customer)}`" class="ms-auto inline-flex items-center gap-1 rounded-4 px-2 py-1 text-sm text-ink-gray-6 hover:text-ink-gray-9">Account<span class="lucide-chevron-right size-4" /></RouterLink>
					</div>
					<div v-if="open[r.name]" class="border-t border-outline-gray-1 bg-surface-gray-1 px-4 py-3">
						<label class="mb-2 flex h-8 items-center gap-2 rounded-4 border border-outline-gray-2 bg-surface-base px-2.5">
							<span class="lucide-search size-4 shrink-0 text-ink-gray-5" />
							<input v-model="open[r.name].txt" type="search" class="min-w-0 flex-1 border-0 bg-transparent p-0 text-sm shadow-none focus:ring-0" :placeholder="`${r.member_label || 'Member number'}, name or phone`" :aria-label="`Find a member of ${r.insurer_name}`" @input="later(r)" />
						</label>
						<RxLoader v-if="!open[r.name].rows" compact />
						<p v-else-if="!open[r.name].rows.length" class="py-3 text-center text-sm text-ink-gray-5">{{ open[r.name].txt ? "Nobody found." : "No members yet: the POS records them at each sale." }}</p>
						<ul v-else class="divide-y divide-outline-gray-1">
							<li v-for="p in open[r.name].rows" :key="p.name" class="flex items-center gap-3 py-2">
								<div class="min-w-0 flex-1">
									<RouterLink v-if="p.patient" :to="`/customers/${encodeURIComponent(p.patient)}`" class="truncate text-sm text-ink-gray-9 hover:underline">{{ p.patient_name || p.patient }}</RouterLink>
									<span v-else class="truncate text-sm text-ink-gray-9">{{ p.patient_name || "—" }}</span>
									<div class="truncate text-xs text-ink-gray-5">{{ [p.member_no, p.phone].filter(Boolean).join(" · ") }}</div>
								</div>
								<div class="shrink-0 text-end text-xs text-ink-gray-5">
									<div :class="p.expired ? 'text-ink-red-7' : ''">{{ p.membership_expiry ? (p.expired ? "Expired " : "Until ") + date(p.membership_expiry) : "No expiry" }}</div>
									<div>{{ p.visits }} visit{{ p.visits === 1 ? "" : "s" }}<template v-if="p.last_visit">, last {{ date(p.last_visit) }}</template></div>
								</div>
							</li>
						</ul>
						<Button v-if="open[r.name].more" variant="subtle" size="sm" class="mt-2" @click="members(r, true)">Show more</Button>
					</div>
				</li>
			</ul>
					</template>
	</div>
	<InsurerDialog v-model:open="dlg" :row="editing" :price-lists="o?.price_lists || []" :currency="o?.currency" @saved="load" />
</template>

<script setup>
import { reactive, ref } from "vue";
import { Badge, Button } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import InsurerDialog from "@/components/InsurerDialog.vue";
import PageTop from "@/components/PageTop.vue";
import RxLoader from "@/components/RxLoader.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { api, errorText } from "@/api";
import { date, money } from "@/format";

const o = ref(null);
const error = ref("");
const dlg = ref(false);
const editing = ref(null);
const open = reactive({});
const timers = {};

const m = (v) => money(v, o.value?.currency);

function edit(r) {
	editing.value = r;
	dlg.value = true;
}

function toggle(r) {
	if (open[r.name]) {
		delete open[r.name];
		return;
	}
	open[r.name] = { txt: "", rows: null, more: false };
	members(r);
}

function later(r) {
	clearTimeout(timers[r.name]);
	timers[r.name] = setTimeout(() => members(r), 300);
}

async function members(r, more = false) {
	const s = open[r.name];
	if (!s) return;
	try {
		const res = await api("rx_ui.api.insurers.members", { insurer: r.name, txt: s.txt || null, start: more ? s.rows.length : 0 });
		s.rows = more ? [...s.rows, ...res.rows] : res.rows;
		s.more = res.more;
	} catch (e) {
		error.value = errorText(e);
	}
}

async function load() {
	error.value = "";
	try {
		o.value = await api("rx_ui.api.insurers.overview");
	} catch (e) {
		error.value = errorText(e);
	}
}
load();
</script>
