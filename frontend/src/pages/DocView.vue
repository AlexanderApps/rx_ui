<!-- /doc/<doctype>/<name>: a sale, credit note, supplier invoice, delivery received, payment
     or stock movement, read-only (rx_ui.api.docs): who and when, the lines with batches,
     the totals and what's paid or still owed, and the documents it's linked to (each opens
     here too). Print, PDF and the desk for the rest. -->
<template>
	<PageTop :title="d ? `${d.title} ${d.name}` : 'Loading…'" :subtitle="d ? [d.party?.label, date(d.date) + (d.time ? ` ${d.time}` : '')].filter(Boolean).join(' · ') : ''" back="/">
		<template v-if="d" #actions>
			<a :href="d.pdf_url"><Button variant="subtle" size="sm" icon-left="lucide-file-down">PDF</Button></a>
			<a :href="d.print_url" target="_blank" rel="noopener"><Button variant="subtle" size="sm" icon-left="lucide-printer">Print</Button></a>
			<a :href="d.desk_url"><Button variant="ghost" size="sm" icon="lucide-external-link" label="Open in the desk" /></a>
			<DocMenu :doctype="d.doctype" :name="d.name" :actions="d.actions" :modified="d.modified" @done="acted" />
		</template>
		<template v-if="d" #mobile>
			<a :href="d.print_url" target="_blank" rel="noopener"><Button variant="ghost" size="md" icon="lucide-printer" label="Print" /></a>
			<DocMenu size="md" :doctype="d.doctype" :name="d.name" :actions="d.actions" :modified="d.modified" @done="acted" />
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<DetailSkeleton v-if="!d && !error" :heading="false" :fields="4" :lines="4" />
		<template v-else-if="d">
			<section class="mb-4 flex flex-wrap items-center gap-x-4 gap-y-2 rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3">
				<Badge :theme="tone" :label="d.status" />
				<div v-if="d.party" class="text-sm">
					<span class="me-1 text-ink-gray-5">{{ d.party_role }}</span>
					<RouterLink v-if="d.party.to" :to="d.party.to" class="font-medium text-ink-gray-9 hover:underline">{{ d.party.label }}</RouterLink>
					<span v-else class="font-medium text-ink-gray-9">{{ d.party.label }}</span>
				</div>
				<div v-for="x in d.extra" :key="x.label" class="text-sm">
					<span class="me-1 text-ink-gray-5">{{ x.label }}</span><span class="text-ink-gray-8">{{ /^\d{4}-\d\d-\d\d$/.test(x.value) ? date(x.value) : x.value }}</span>
				</div>
			</section>

			<div class="grid items-start gap-5" :class="d.lines.length ? '@3xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]' : ''">
				<section v-if="d.lines.length" class="space-y-2">
					<ItemCount :lines="d.lines" />
					<ul class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
						<li v-for="(l, i) in d.lines" :key="i" class="flex items-start gap-3 px-4 py-2.5">
							<div class="min-w-0 flex-1">
								<RouterLink :to="{ path: '/lookup', query: { item: l.item_code } }" class="block truncate text-sm font-medium text-ink-gray-9 hover:underline">{{ l.item_name }}</RouterLink>
								<div class="truncate text-xs text-ink-gray-5">{{ [l.batch ? `batch ${l.batch}` : null, l.expiry ? `exp ${date(l.expiry)}` : null, move(l), l.rejected ? `${qty(l.rejected)} rejected` : null].filter(Boolean).join(" · ") }}</div>
							</div>
							<div class="shrink-0 text-end">
								<div class="text-sm font-semibold tabular-nums text-ink-gray-9">{{ m(l.amount) }}</div>
								<div class="text-xs tabular-nums text-ink-gray-5">{{ qty(l.qty) }} {{ l.uom }} × {{ m(l.rate) }}</div>
							</div>
						</li>
					</ul>
				</section>

				<section class="space-y-3">
					<div class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-3 text-sm">
						<div v-for="t in d.totals" :key="t.label" class="flex justify-between py-0.5" :class="t.strong ? 'mt-1 border-t border-outline-gray-1 pt-1.5 text-base font-semibold text-ink-gray-9' : 'text-ink-gray-7'">
							<span class="truncate pe-3">{{ t.label }}</span><span class="tabular-nums">{{ m(t.amount) }}</span>
						</div>
						<template v-if="d.payments.length">
							<div class="mt-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Paid</div>
							<div v-for="p in d.payments" :key="p.label" class="flex justify-between py-0.5 text-ink-gray-7"><span>{{ p.label }}</span><span class="tabular-nums">{{ m(p.amount) }}</span></div>
						</template>
						<div v-if="d.outstanding !== null && d.outstanding !== undefined && d.docstatus === 1" class="mt-2 flex justify-between border-t border-outline-gray-1 pt-1.5 font-medium" :class="d.outstanding > 0 ? 'text-ink-amber-7' : d.outstanding < 0 ? 'text-ink-green-7' : 'text-ink-green-7'">
							<span>{{ d.outstanding > 0 ? "Still owed" : d.outstanding < 0 ? "In credit" : "Paid in full" }}</span><span v-if="d.outstanding" class="tabular-nums">{{ m(Math.abs(d.outstanding)) }}</span>
						</div>
					</div>
					<div v-if="d.links.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-2 text-sm">
						<div v-for="l in d.links" :key="l.doctype + l.label" class="flex items-center justify-between gap-3 py-1">
							<span class="text-ink-gray-5">{{ l.role }}</span>
							<RouterLink v-if="l.to" :to="l.to" class="font-medium text-ink-gray-8 hover:underline">{{ l.label }}</RouterLink>
							<a v-else :href="l.href" class="inline-flex items-center gap-1 font-medium text-ink-gray-8 hover:underline">{{ l.label }}<span class="lucide-external-link size-3.5" /></a>
						</div>
					</div>
				</section>
			</div>
		</template>
	</div>
</template>

<script setup>
import ItemCount from "@/components/ItemCount.vue";
import { computed, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { Badge, Button } from "frappe-ui";
import DocMenu from "@/components/DocMenu.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import DetailSkeleton from "@/components/skeletons/DetailSkeleton.vue";
import { api, errorText } from "@/api";
import { date, money, qty } from "@/format";

const props = defineProps({ doctype: String, name: String });
const d = ref(null);
const error = ref("");

const m = (v) => money(v, d.value?.currency);
const short = (w) => (w || "").replace(/ - [^-]+$/, "");
const move = (l) => (l.from && l.to ? `${short(l.from)} → ${short(l.to)}` : l.from ? `from ${short(l.from)}` : null);
const tone = computed(() => {
	const s = (d.value?.status || "").toLowerCase();
	if (/cancel|overdue|return/.test(s)) return "red";
	if (/draft|unpaid|partly/.test(s)) return "amber";
	if (/paid|completed|submitted|closed/.test(s)) return "green";
	return "gray";
});

async function load(dt, n, quiet = false) {
	if (!quiet) d.value = null;
	error.value = "";
	try {
		d.value = await api("rx_ui.api.docs.get", { doctype: dt, name: n });
	} catch (e) {
		error.value = errorText(e);
	}
}
watch(() => [props.doctype, props.name], ([dt, n]) => load(dt, n), { immediate: true });

// cancelled, deleted, amended (DocMenu): as it is now; gone: back where they came from; the
// new draft when amended
const router = useRouter();
function acted(r) {
	if (r.deleted) return window.history.length > 1 ? router.back() : router.replace("/");
	if (r.open?.to) return router.push(r.open.to);
	if (r.open?.href) return (window.location.href = r.open.href);
	load(props.doctype, props.name, true);
}
</script>
