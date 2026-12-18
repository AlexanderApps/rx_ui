<!-- The orders waiting for the person, oldest first. When they approve both kinds: All /
     Purchase / Sales (kept in ?type=, so Rx Home's tiles open on their kind). -->
<template>
	<div :class="compact ? 'p-3' : 'mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5'">
		<div v-if="data && data.kinds.length > 1" class="mb-3 flex rounded-4 bg-surface-gray-2 p-0.5 text-sm" role="tablist">
			<button
				v-for="t in tabs"
				:key="t.key"
				role="tab"
				:aria-selected="type === t.key"
				class="flex flex-1 items-center justify-center gap-1.5 rounded-3 px-2.5 py-1"
				:class="type === t.key ? 'bg-surface-base text-ink-gray-9 shadow-sm' : 'text-ink-gray-6'"
				@click="setType(t.key)"
			>
				{{ t.label }}
				<span v-if="countOf(t.key)" class="rounded-full bg-surface-gray-3 px-1.5 text-xs tabular-nums">{{ countOf(t.key) }}</span>
			</button>
		</div>
		<ErrorNote v-if="error" :text="error" />
		<RxLoader v-else-if="!data" compact />
		<div v-else-if="!rows.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-10 text-center">
			<div class="mx-auto mb-3 size-12 grid place-items-center rounded-full bg-surface-green-2"><span class="lucide-check size-6 text-ink-green-7" /></div>
			<div class="text-base font-medium text-ink-gray-9">Nothing to approve</div>
			<div class="mt-1 text-sm text-ink-gray-5">Orders sent for approval show up here.</div>
		</div>
		<div v-else class="relative">
			<RxLoader cover :show="loading" compact />
		<ul class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
			<li v-for="r in rows" :key="r.kind + r.name">
				<RouterLink
					:to="{ name: 'approval', params: { kind: r.kind, name: r.name }, query: route.query }"
					class="flex items-start gap-3 px-4 py-3 hover:bg-surface-gray-1"
					:class="active === r.name ? 'bg-surface-gray-2' : ''"
					:aria-current="active === r.name ? 'page' : undefined"
				>
					<div class="min-w-0 flex-1">
						<div class="flex items-center gap-2">
							<span class="truncate text-sm font-medium text-ink-gray-9">{{ r.party_name }}</span>
							<Badge v-if="data.kinds.length > 1" :theme="r.kind === 'po' ? 'orange' : 'green'" :label="r.kind === 'po' ? 'Purchase' : 'Sales'" size="sm" />
						</div>
						<div class="truncate text-xs text-ink-gray-5">
							{{ r.name }} · {{ r.lines }} {{ r.lines === 1 ? "line" : "lines" }} · by {{ r.by }}
						</div>
						<div class="truncate text-xs text-ink-gray-5">Waiting {{ ago(r.waiting_since) }}{{ r.needed_by ? ` · needed ${date(r.needed_by)}` : "" }}</div>
					</div>
					<span class="shrink-0 text-sm font-medium tabular-nums text-ink-gray-9">{{ money(r.total, r.currency) }}</span>
				</RouterLink>
			</li>
		</ul>
		</div>
	</div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Badge } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import RxLoader from "@/components/RxLoader.vue";
import { api, errorText } from "@/api";
import { date, money } from "@/format";

const props = defineProps({ active: String, compact: Boolean, refresh: Number });
const route = useRoute();
const router = useRouter();
const data = ref(null);
const loading = ref(false);
const error = ref("");

const tabs = [
	{ key: "", label: "All" },
	{ key: "po", label: "Purchase" },
	{ key: "so", label: "Sales" },
];
const type = computed(() => (["po", "so"].includes(route.query.type) ? route.query.type : ""));
const rows = computed(() => (data.value?.rows || []).filter((r) => !type.value || r.kind === type.value));
const countOf = (k) => (data.value?.rows || []).filter((r) => !k || r.kind === k).length;
const setType = (k) => router.replace({ query: { ...route.query, type: k || undefined } });

function ago(ts) {
	const mins = Math.max(0, Math.round((Date.now() - new Date(ts.replace(" ", "T")).getTime()) / 60000));
	if (mins < 60) return `${mins} min`;
	if (mins < 1440) return `${Math.round(mins / 60)} h`;
	const d = Math.round(mins / 1440);
	return `${d} ${d === 1 ? "day" : "days"}`;
}

async function load() {
	loading.value = true;
	error.value = "";
	try {
		data.value = await api("rx_ui.api.approvals.pending");
	} catch (e) {
		error.value = errorText(e);
	} finally {
		loading.value = false;
	}
}

onMounted(load);
watch(() => props.refresh, load);
</script>
