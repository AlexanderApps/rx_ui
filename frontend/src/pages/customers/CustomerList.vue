<!-- Search by name, ID or phone; recently changed customers before anything is typed.
     The search box is kept between visits (going back to the list finds the same people). -->
<template>
	<div :class="compact ? 'p-3' : 'mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5'">
		<StickyBar>
			<label class="flex h-10 items-center gap-2 rounded-4 border border-outline-gray-2 bg-surface-base px-3 focus-within:border-outline-gray-4">
				<span class="lucide-search size-4 shrink-0 text-ink-gray-5" />
				<input
					ref="box"
					v-model="txt"
					type="search"
					class="min-w-0 flex-1 border-0 bg-transparent p-0 text-base shadow-none focus:ring-0 sm:text-sm"
					placeholder="Name or phone number"
					aria-label="Find a customer"
					autocomplete="off"
					@input="later"
					@keydown.enter="openFirst"
				/>
			</label>
		</StickyBar>
		<ErrorNote v-if="error" :text="error" class="mt-3" />
		<ListSkeleton v-if="loading && !rows.length" class="mt-3" avatar end="amount" dense :rows="8" />
		<div v-else-if="!rows.length" class="mt-3 rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">
			{{ txt ? `No customer matches “${txt}”.` : "No customers yet." }}
			<div v-if="canAdd" class="mt-3"><Button variant="subtle" size="sm" icon-left="lucide-user-plus" @click="adding = true">Add {{ txt ? `“${txt}”` : "a customer" }}</Button></div>
		</div>
		<div v-else class="relative mt-3">
			<RxLoader cover :show="loading" compact />
			<div class="mb-1.5 text-xs font-medium uppercase tracking-wide text-ink-gray-5">{{ txt ? "Found" : "Recent" }}</div>
			<ul class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<li v-for="c in rows" :key="c.name">
					<RouterLink
						:to="`/customers/${encodeURIComponent(c.name)}`"
						class="flex items-center gap-3 px-4 py-2.5 hover:bg-surface-gray-1"
						:class="active === c.name ? 'bg-surface-gray-2' : ''"
						:aria-current="active === c.name ? 'page' : undefined"
					>
						<div class="size-8 shrink-0 grid place-items-center rounded-full bg-surface-gray-2 text-xs font-medium text-ink-gray-7">{{ initials(c.customer_name) }}</div>
						<div class="min-w-0 flex-1">
							<div class="truncate text-sm text-ink-gray-9">{{ c.customer_name }}</div>
							<div class="truncate text-xs text-ink-gray-5">{{ c.walk_in ? "Pays at the till" : c.mobile_no || c.customer_group }}</div>
						</div>
						<span v-if="c.owing > 0" class="shrink-0 text-xs font-medium tabular-nums text-ink-amber-7">owes {{ money(c.owing) }}</span>
						<span v-else-if="c.credit > 0" class="shrink-0 text-xs font-medium tabular-nums text-ink-green-7">{{ money(c.credit) }} credit</span>
					</RouterLink>
				</li>
			</ul>
			<ListFoot v-if="txt" :shown="rows.length" :more="more" :loading="loading" @more="load(true)" />
		</div>
	</div>
	<NewCustomerDialog v-if="canAdd" v-model:open="adding" :initial-name="txt" />
</template>

<script setup>
import ListFoot from "@/components/ListFoot.vue";
import StickyBar from "@/components/StickyBar.vue";
import RxLoader from "@/components/RxLoader.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { computed, onMounted, ref } from "vue";
import { Button } from "frappe-ui";
import { useRouter } from "vue-router";
import ErrorNote from "@/components/ErrorNote.vue";
import { api, errorText } from "@/api";
import { money } from "@/format";
import { bootNow } from "@/boot";
import NewCustomerDialog from "@/components/NewCustomerDialog.vue";
import { isMobile } from "@/screen";

defineProps({ active: String, compact: Boolean });
const canAdd = computed(() => !!bootNow()?.can?.customer);
const adding = ref(false);
const router = useRouter();

// kept for the session: back from a card lands on the same results
const kept = (window.__rxCustomers ||= { txt: "" });
const txt = ref(kept.txt);
const rows = ref([]);
const loading = ref(false);
const error = ref("");
const box = ref(null);
let timer = null;
let seq = 0;

const initials = (n) =>
	(n || "?")
		.split(/\s+/)
		.map((w) => w.replace(/^[^\p{L}\p{N}]+/u, "")) // "_Test" → T, "(Kumasi)" → K
		.filter(Boolean)
		.slice(0, 2)
		.map((w) => w[0].toUpperCase())
		.join("") || "?";

// what's typed finds a page at a time (one more asked for, to know there's more)
const PAGE = 20;
const more = ref(false);
async function load(next = false) {
	const mine = ++seq;
	kept.txt = txt.value;
	loading.value = true;
	error.value = "";
	try {
		const start = next ? rows.value.length : 0;
		const got = await api("rx_ui.api.customers.search", { txt: txt.value, start, limit: PAGE + 1 });
		if (mine !== seq) return;
		more.value = !!txt.value.trim() && got.length > PAGE;
		rows.value = [...(next ? rows.value : []), ...got.slice(0, PAGE)];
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

function openFirst() {
	if (rows.value.length) router.push(`/customers/${encodeURIComponent(rows.value[0].name)}`);
}

onMounted(() => {
	load();
	if (!isMobile.value) box.value?.focus();
});
</script>
