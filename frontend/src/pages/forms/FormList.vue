<template>
	<AppShell :title="def?.label" back @back="router.push('/')">
		<template #actions>
			<Button v-if="def" variant="solid" size="sm" icon-left="lucide-plus" @click="router.push(`/f/${key}/new`)">{{ def.new_label }}</Button>
		</template>
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<div class="mb-3 flex flex-wrap items-center gap-2">
			<div class="flex h-9 min-w-0 flex-1 basis-48 items-center gap-2 rounded-4 border border-outline-gray-2 bg-surface-base px-3 focus-within:border-outline-gray-4">
				<span class="lucide-search size-4 text-ink-gray-5" />
				<input v-model="txt" class="border-0 p-0 shadow-none focus:ring-0 min-w-0 flex-1 bg-transparent text-sm focus:outline-none" placeholder="Search" @input="reload" />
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

		<div v-if="loading && !rows.length" class="text-sm text-ink-gray-5">Loading…</div>
		<div v-else-if="!rows.length" class="rounded-6 border border-outline-gray-2 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">
			Nothing yet.
		</div>
		<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-2 bg-surface-base">
			<li v-for="r in rows" :key="r.name">
				<RouterLink :to="`/f/${key}/${encodeURIComponent(r.name)}`" class="flex items-center gap-3 px-4 py-3 hover:bg-surface-gray-1">
					<div class="min-w-0 flex-1">
						<div class="truncate text-sm font-medium text-ink-gray-9">{{ r[def.title_field] || r.title || r.name }}</div>
						<div class="truncate text-xs text-ink-gray-5">
							{{ r.name }}<template v-for="f in meta" :key="f.fieldname"><span v-if="cell(r, f)"> · {{ cell(r, f) }}</span></template>
						</div>
					</div>
					<Badge :theme="badge(r).theme" :label="badge(r).label" />
				</RouterLink>
			</li>
		</ul>
		<div class="mt-3 flex items-center justify-between text-sm">
			<Button v-if="more" variant="ghost" size="sm" :loading="loading" @click="next">Load more</Button>
			<span v-else />
			<a v-if="deskList" :href="deskList" class="text-ink-gray-6 hover:text-ink-gray-9">Filters, export: open the list in the desk →</a>
		</div>
	</AppShell>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Badge, Button } from "frappe-ui";
import AppShell from "@/components/AppShell.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import { api, errorText } from "@/api";
import { date, money } from "@/format";
import { definitionOf } from "./useForm";

const route = useRoute();
const router = useRouter();
const key = computed(() => route.params.key);
const def = ref(null);
const rows = ref([]);
const more = ref(false);
const deskList = ref("");
const txt = ref("");
const status = ref("");
const loading = ref(false);
const error = ref("");
const tabs = ["", "Draft", "Submitted"];
let n = 0;
let timer = null;

const meta = computed(() => (def.value?.list_fields || []).filter((f) => f.fieldname !== "status"));

async function fetchRows(start = 0) {
	const me = ++n;
	loading.value = true;
	error.value = "";
	try {
		def.value = await definitionOf(key.value);
		const got = await api("rx_ui.api.forms.list", { key: key.value, txt: txt.value, status: status.value, start });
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

function badge(r) {
	if (r.docstatus === 2) return { theme: "red", label: "Cancelled" };
	if (r.docstatus === 0) return { theme: "orange", label: "Draft" };
	return { theme: "green", label: r.status && r.status !== "Submitted" ? r.status : "Done" };
}

watch(key, () => fetchRows(0), { immediate: true });
</script>
