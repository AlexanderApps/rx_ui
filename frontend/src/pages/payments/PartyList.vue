<!-- Customers who owe / suppliers who are owed, most first; search by name. -->
<template>
	<div :class="compact ? 'p-3' : 'mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5'">
		<StickyBar>
			<label class="flex h-10 items-center gap-2 rounded-4 border border-outline-gray-2 bg-surface-base px-3 focus-within:border-outline-gray-4">
				<span class="lucide-search size-4 shrink-0 text-ink-gray-5" />
				<input
					v-model="txt"
					type="search"
					class="min-w-0 flex-1 border-0 bg-transparent p-0 text-base shadow-none focus:ring-0 sm:text-sm"
					:placeholder="kind === 'in' ? 'Customer name' : 'Supplier name'"
					:aria-label="kind === 'in' ? 'Find a customer' : 'Find a supplier'"
					autocomplete="off"
					@input="later"
				/>
			</label>
		</StickyBar>
		<ErrorNote v-if="error" :text="error" class="mt-3" />
		<ListSkeleton v-if="loading && !rows.length" class="mt-2" end="amount" />
		<EmptyState v-else-if="!rows.length" class="mt-3" icon="lucide-users">{{ txt ? `Nobody called “${txt}” ${kind === "in" ? "owes anything" : "is owed anything"}.` : kind === "in" ? "No customer owes anything." : "No supplier is owed anything." }}</EmptyState>
		<div v-else class="relative mt-3">
			<RxLoader cover :show="loading" compact />
			<div class="mb-1.5 text-xs font-medium uppercase tracking-wide text-ink-gray-5">{{ kind === "in" ? "Owing" : "Owed" }}</div>
			<ul class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<li v-for="r in rows" :key="r.party">
					<RouterLink
						:to="`/${base}/${encodeURIComponent(r.party)}`"
						class="flex items-center gap-3 px-4 py-2.5 hover:bg-surface-gray-1"
						:class="[active === r.party ? 'bg-surface-gray-2' : '', r.overdue ? 'rx-edge-red' : '']"
						:aria-current="active === r.party ? 'page' : undefined"
					>
						<div class="min-w-0 flex-1">
							<div class="truncate text-sm text-ink-gray-9">{{ r.party_name || r.party }}</div>
							<div class="truncate text-xs" :class="r.overdue ? 'text-ink-red-7' : 'text-ink-gray-5'">
								{{ r.invoices }} {{ r.invoices === 1 ? "invoice" : "invoices" }}{{ r.overdue ? " · overdue" : r.oldest_due ? ` · due ${date(r.oldest_due)}` : "" }}
							</div>
						</div>
						<span class="shrink-0 text-sm font-medium tabular-nums text-ink-gray-9">{{ money(r.owed) }}</span>
					</RouterLink>
				</li>
			</ul>
			<p v-if="kind === 'in'" class="mt-2 text-xs text-ink-gray-5">Insurers are settled in the desk.</p>
		</div>
	</div>
</template>

<script setup>
import EmptyState from "@/components/EmptyState.vue";
import StickyBar from "@/components/StickyBar.vue";
import RxLoader from "@/components/RxLoader.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { computed, onMounted, ref, watch } from "vue";
import ErrorNote from "@/components/ErrorNote.vue";
import { api, errorText } from "@/api";
import { date, money } from "@/format";

const props = defineProps({ kind: String, active: String, compact: Boolean, refresh: Number });
const base = computed(() => (props.kind === "in" ? "pay-in" : "pay-out"));
const txt = ref("");
const rows = ref([]);
const loading = ref(false);
const error = ref("");
let timer = null;
let seq = 0;

async function load() {
	const mine = ++seq;
	loading.value = true;
	error.value = "";
	try {
		const got = await api("rx_ui.api.payments.parties", { kind: props.kind, txt: txt.value });
		if (mine === seq) rows.value = got;
	} catch (e) {
		error.value = errorText(e);
	} finally {
		if (mine === seq) loading.value = false;
	}
}

function later() {
	clearTimeout(timer);
	timer = setTimeout(load, 250);
}

onMounted(load);
watch(() => props.refresh, load);
</script>
