<!-- A simple form's documents: search, Draft / Submitted (and the form's own tabs, e.g. a
     sales order's To deliver; ?status= opens one), rows that open the document. Beside a
     document (compact) only the rows scroll: the search and tabs stay at the top, Load more
     and the desk link at the bottom. On its own page the search and tabs stay at the top. -->
<template>
	<!-- on its own (no document beside it): centred, as wide as the other pages -->
	<div class="flex h-full min-h-0 flex-col" :class="{ 'mx-auto w-full max-w-[1000px]': !compact }">
		<div class="flex shrink-0 flex-wrap items-center gap-2 bg-surface-base px-4 pt-3 pb-2" :class="{ 'sticky top-0 z-10 sm:px-5': !compact }">
			<div class="flex h-9 min-w-0 flex-1 basis-40 items-center gap-2 rounded-4 border border-outline-gray-2 bg-surface-base px-3 focus-within:border-outline-gray-4">
				<span class="lucide-search size-4 text-ink-gray-5" />
				<input v-model="txt" class="min-w-0 flex-1 border-0 bg-transparent p-0 text-sm shadow-none focus:outline-none focus:ring-0" placeholder="Search" @input="reload" />
			</div>
			<div class="flex rounded-4 bg-surface-gray-2 p-0.5 text-sm">
				<button
					v-for="t in tabs"
					:key="t"
					class="rounded-3 px-2.5 py-1"
					:class="status === t ? 'bg-surface-base text-ink-gray-9 shadow-sm' : 'text-ink-gray-6'"
					@click="status = t; reload()"
				>{{ t || "All" }}</button>
			</div>
		</div>
		<ErrorNote v-if="error" :text="error" class="mx-4 mb-2" />
		<div class="flex-1 px-4" :class="compact ? 'min-h-0 overflow-y-auto pb-3' : 'pb-4 sm:px-5'">
			<ListSkeleton v-if="loading && !rows.length" :rows="compact ? 8 : 7" />
			<div v-else-if="!rows.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">Nothing yet.</div>
			<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<li v-for="r in rows" :key="r.name">
					<RouterLink
						:to="`/f/${formKey}/${encodeURIComponent(r.name)}`"
						class="flex items-center gap-3 px-4 py-3"
						:class="r.name === active ? 'bg-surface-gray-2' : 'hover:bg-surface-gray-1'"
					>
						<div class="min-w-0 flex-1">
							<div class="truncate text-sm font-medium text-ink-gray-9">{{ (def?.title_field && r[def.title_field]) || r.title || r.name }}</div>
							<div class="truncate text-xs text-ink-gray-5">
								{{ r.name }}<template v-for="f in meta" :key="f.fieldname"><span v-if="cell(r, f)"> · {{ cell(r, f) }}</span></template>
							</div>
						</div>
						<Badge :theme="badge(r).theme" :label="badge(r).label" />
					</RouterLink>
				</li>
			</ul>
			<div v-if="!compact" class="mt-3 flex flex-wrap items-center justify-between gap-2 text-sm">
				<Button v-if="more" variant="ghost" size="sm" icon-left="lucide-chevrons-down" :loading="loading" @click="next">Load more</Button>
				<span v-else />
				<a v-if="deskList" :href="deskList" class="text-ink-gray-6 hover:text-ink-gray-9">Filters, export: the list in the desk →</a>
			</div>
		</div>
		<!-- beside a document: always in view under the rows -->
		<div v-if="compact && (more || deskList)" class="flex shrink-0 flex-wrap items-center justify-between gap-2 border-t border-outline-gray-1 bg-surface-base px-4 py-2 text-sm">
			<Button v-if="more" variant="ghost" size="sm" icon-left="lucide-chevrons-down" :loading="loading" @click="next">Load more</Button>
			<span v-else />
			<a v-if="deskList" :href="deskList" class="text-ink-gray-6 hover:text-ink-gray-9">In the desk →</a>
		</div>
	</div>
</template>

<script setup>
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { computed, ref, watch } from "vue";
import { useRoute } from "vue-router";
import { Badge, Button } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import { api, errorText } from "@/api";
import { date, money } from "@/format";
import { lists } from "@/stores/forms";
import { definitionOf } from "./useForm";

const props = defineProps({ formKey: String, active: String, compact: Boolean });
const def = ref(null);
const rows = ref([]);
const more = ref(false);
const deskList = ref("");
const txt = ref("");
const route = useRoute();
const status = ref(typeof route.query.status === "string" ? route.query.status : "");
const loading = ref(false);
const error = ref("");
const tabs = computed(() => ["", "Draft", "Submitted", ...(def.value?.list_tabs || [])]);
let n = 0;
let timer = null;

const meta = computed(() => (def.value?.list_fields || []).filter((f) => f.fieldname !== "status"));

async function fetchRows(start = 0) {
	const me = ++n;
	loading.value = true;
	error.value = "";
	try {
		def.value = await definitionOf(props.formKey);
		const got = await api("rx_ui.api.forms.list", { key: props.formKey, txt: txt.value, status: status.value, start });
		if (me !== n) return;
		rows.value = start ? rows.value.concat(got.rows) : got.rows;
		more.value = got.more;
		deskList.value = got.desk_list_url;
	} catch (e) {
		error.value = errorText(e);
	} finally {
		if (me === n) loading.value = false;
	}
}

function reload() {
	clearTimeout(timer);
	timer = setTimeout(() => fetchRows(0), 200);
}
const next = () => fetchRows(rows.value.length);

function cell(r, f) {
	const v = r[f.fieldname];
	if (v == null || v === "") return "";
	if (f.type === "date") return date(v);
	if (f.type === "currency") return money(v, r.currency || def.value?.context?.currency);
	return v;
}

// a status's colour, as the desk's lists show it: red stopped / overdue / rejected, amber
// waiting on someone (pending, to receive, unpaid, waiting for approval), green done, gray
// neutral (a draft, a return) or closed (stopped by hand before it was finished)
const TONES = {
	red: ["stopped", "cancelled", "overdue", "rejected", "expired"],
	amber: ["pending", "pending approval", "partially ordered", "partially received", "partly paid", "unpaid", "to receive and bill", "to receive", "to bill", "to deliver", "on hold", "not started", "open"],
	blue: ["approved", "ordered", "in transit", "issued"],
	green: ["transferred", "received", "completed", "paid", "delivered", "manufactured", "done", "submitted"],
	gray: ["draft", "return", "debit note issued", "credit note issued", "internal transfer", "closed"],
};
const toneOf = (status) => Object.keys(TONES).find((t) => TONES[t].includes(String(status || "").toLowerCase())) || "gray";

function badge(r) {
	if (r.docstatus === 2) return { theme: "red", label: "Cancelled" };
	if (r.docstatus === 0) {
		const st = r.workflow_state && r.workflow_state !== "Draft" ? r.workflow_state : "Draft"; // e.g. waiting for approval
		return { theme: toneOf(st), label: st };
	}
	const label = r.status && r.status !== "Submitted" ? r.status : "Done";
	return { theme: toneOf(label), label };
}

watch(() => props.formKey, () => fetchRows(0), { immediate: true });
watch(() => lists.version, () => fetchRows(0));
</script>
