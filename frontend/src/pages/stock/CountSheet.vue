<!-- Counting one session: scan, pick the batch, enter what's on the shelf (in packs if the
     barcode was a pack's), add. The same item on another shelf is another row; rows add up
     (rx_stock). On a blind count the stock isn't shown. Done marks the sheet finished. -->
<template>
	<PageTop :desk="`/app/rx-stock-count-session/${encodeURIComponent(session)}`" :title="s?.title || 'Count'" :subtitle="sub" :crumbs="[{ label: 'Stock count', to: '/count' }]">
		<template v-if="s" #actions>
			<Button variant="subtle" size="sm" icon-left="lucide-list-todo" @click="showLeft = !showLeft">{{ showLeft ? "My count" : "Not counted yet" }}</Button>
			<Button variant="solid" size="sm" icon-left="lucide-check" :disabled="!rows.length" @click="finish">Done</Button>
		</template>
		<template v-if="s" #mobile>
			<Button variant="ghost" size="md" icon="lucide-list-todo" :label="showLeft ? 'My count' : 'Not counted yet'" @click="showLeft = !showLeft" />
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<DetailSkeleton v-if="!s && !error" :heading="false" :fields="0" :figures="3" :lines="5" />
		<template v-if="s">
			<div v-if="finished" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center">
				<div class="mx-auto mb-3 size-12 grid place-items-center rounded-full bg-surface-green-2"><span class="lucide-check size-6 text-ink-green-7" /></div>
				<div class="font-semibold text-ink-gray-9">Your count is in</div>
				<div class="mt-1 text-sm text-ink-gray-6">{{ rows.length }} {{ rows.length === 1 ? "row" : "rows" }} counted. The manager reviews and posts the count.</div>
				<RouterLink to="/count"><Button variant="solid" size="md" class="mt-4" icon-left="lucide-arrow-left">Back to counts</Button></RouterLink>
			</div>
			<template v-else>
				<!-- wide: the area and scanning on the left, the list (mine / not counted yet) on the right;
				     phones show one or the other, as the header button says -->
				<div class="grid items-start gap-x-6 gap-y-5 @3xl:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
					<div class="min-w-0">
					<label v-if="s.by_area" class="mb-3 block">
						<span class="mb-1 block text-xs font-medium text-ink-gray-6">The area you're in</span>
						<Choice
							v-if="!s.area"
							v-model="area"
							:options="areas.map((a) => ({ value: a.name, label: a.area_name, description: a.area_type && a.area_type !== 'General' ? a.area_type : '' }))"
							placeholder="Pick the area you're in"
							label="The area you're in"
							:invalid="!area"
							@change="saveArea"
						/>
						<div v-else class="text-sm text-ink-gray-9">{{ areaName(area) }}</div>
					</label>
						<div :class="showLeft ? 'hidden @3xl:block' : ''">
						<ScanBox ref="scanBox" autofocus placeholder="Scan the item (or its batch), or type its name" @scan="scan" @search="search" />
						<ul v-if="matches.length" class="mt-2 divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
							<li v-for="m in matches" :key="m.item_code">
								<button class="w-full px-4 py-2.5 text-left hover:bg-surface-gray-1" @click="pick(m.item_code)">
									<div class="text-sm text-ink-gray-9">{{ m.item_name }}</div>
									<div class="text-xs text-ink-gray-5">{{ m.item_code }}</div>
								</button>
							</li>
						</ul>

						<section v-if="card" class="mt-3 rounded-6 border border-outline-gray-3 bg-surface-base p-4">
							<div class="text-base font-semibold text-ink-gray-9">{{ card.item_name }}</div>
							<div class="text-xs text-ink-gray-5">
								{{ card.item_code }}<span v-if="card.location"> · shelf {{ card.location }}</span>
								<span v-if="card.stock_qty != null"> · {{ qty(card.stock_qty) }} {{ card.stock_uom }} in the books</span>
							</div>
							<div v-if="card.areas" class="mt-1 text-xs text-ink-gray-5">
								{{ card.areas.length ? `Booked in: ${card.areas.map((a) => a.area_name + (a.qty != null ? ` (${qty(a.qty)})` : "")).join(" · ")}` : "Not booked in any area" }}
							</div>
							<label v-if="card.has_batch_no" class="mt-3 block">
								<span class="mb-1 block text-xs font-medium text-ink-gray-6">Batch</span>
								<Choice
									v-model="card.batch_no"
									:options="card.batches.map((b) => ({ value: b.batch_no, label: `${b.batch_no}${b.expiry_date ? ` · exp ${date(b.expiry_date)}` : ''}${b.stock_qty != null ? ` · ${qty(b.stock_qty)} in books` : ''}` }))"
									placeholder="Pick the batch on the pack"
									label="Batch"
									height="10"
									:invalid="!card.batch_no"
								/>
							</label>
							<div class="mt-3 flex flex-wrap items-end gap-3">
								<label class="block">
									<span class="mb-1 block text-xs font-medium text-ink-gray-6">Counted ({{ card.uom }})</span>
									<input
										ref="qtyBox"
										v-model.number="count"
										type="number"
										inputmode="decimal"
										min="0"
										class="h-11 w-28 rounded-4 border border-outline-gray-2 bg-surface-base px-3 text-lg tabular-nums focus:border-outline-gray-4 focus:outline-none"
										@keydown.enter.prevent="add"
									/>
								</label>
								<div v-if="card.factor > 1" class="pb-3 text-sm text-ink-gray-6">= {{ qty((Number(count) || 0) * card.factor) }} {{ card.stock_uom }}</div>
								<label class="block min-w-0 flex-1 basis-40">
									<span class="mb-1 block text-xs font-medium text-ink-gray-6">Note</span>
									<input v-model="note" class="h-11 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-3 text-sm" placeholder="Optional: where, condition…" />
								</label>
							</div>
							<div class="mt-3 flex gap-2">
								<Button variant="solid" size="md" icon-left="lucide-plus" :loading="adding" :disabled="!canAdd" @click="add">Add to my count</Button>
								<Button variant="ghost" size="md" icon-left="lucide-x" @click="card = null">Cancel</Button>
							</div>
						</section>
						</div>
					</div>
					<div class="min-w-0">
						<template v-if="!showLeft">
						<h2 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">My count · {{ rows.length }}</h2>
						<div v-if="!rows.length" class="rounded-6 border border-dashed border-outline-gray-3 px-4 py-6 text-center text-sm text-ink-gray-5">Nothing counted yet. Scan the first item.</div>
						<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
							<li v-for="r in rows" :key="r.name" class="flex items-center gap-3 px-4 py-2.5">
								<div class="min-w-0 flex-1">
									<div class="truncate text-sm text-ink-gray-9">{{ r.item_name || r.item_code }}</div>
									<div class="truncate text-xs text-ink-gray-5">{{ [r.area ? areaName(r.area) : "", r.batch_no, r.note].filter(Boolean).join(" · ") }}</div>
								</div>
								<div class="text-right">
									<div class="text-sm font-medium tabular-nums text-ink-gray-9">{{ qty(r.qty) }} <span class="text-xs font-normal text-ink-gray-5">{{ r.stock_uom }}</span></div>
									<div v-if="r.stock_qty != null" class="text-xs text-ink-gray-5">{{ qty(r.stock_qty) }} in books</div>
								</div>
								<button class="size-8 grid place-items-center rounded-4 text-ink-gray-4 hover:text-ink-red-7" aria-label="Remove" @click="remove(r)">
									<span class="lucide-trash-2 size-4" />
								</button>
							</li>
						</ul>
						</template>
						<template v-else>
						<h2 class="mb-2 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Not counted yet · {{ left.length }}</h2>
						<div v-if="!left.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-6 text-center text-sm text-ink-gray-5">Everything on this count has been counted.</div>
						<ul v-else class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
							<li v-for="l in left" :key="l.item_code + (l.batch_no || '') + (l.area || '')">
								<button class="flex w-full items-center gap-3 px-4 py-2.5 text-left hover:bg-surface-gray-1" @click="countThis(l)">
									<div class="min-w-0 flex-1">
										<div class="truncate text-sm text-ink-gray-9">{{ l.item_name || l.item_code }}</div>
										<div class="truncate text-xs text-ink-gray-5">{{ [l.location ? `shelf ${l.location}` : "", l.area_name, l.batch_no].filter(Boolean).join(" · ") }}</div>
									</div>
									<span v-if="l.stock_qty != null" class="text-xs tabular-nums text-ink-gray-5">{{ qty(l.stock_qty) }} in books</span>
									<span class="lucide-chevron-right size-4 text-ink-gray-4" />
								</button>
							</li>
						</ul>
						</template>
					</div>
				</div>
			</template>
		</template>
	</div>
	<ActionBar v-if="s && !finished">
		<div class="flex items-center gap-3">
			<div class="min-w-0 flex-1 text-sm">
				<div class="font-medium text-ink-gray-9">{{ rows.length }} counted</div>
				<div class="text-xs text-ink-gray-5">{{ pending }} left on the count</div>
			</div>
			<Button variant="solid" size="md" icon-left="lucide-check" :disabled="!rows.length" @click="finish">Done</Button>
		</div>
	</ActionBar>
</template>

<script setup>
import Choice from "@/components/Choice.vue";
import DetailSkeleton from "@/components/skeletons/DetailSkeleton.vue";
import { computed, nextTick, onMounted, ref, watch } from "vue";
import { useRoute } from "vue-router";
import { Button, toast } from "frappe-ui";
import ActionBar from "@/components/ActionBar.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import ScanBox from "@/components/ScanBox.vue";
import { api, errorText } from "@/api";
import { refreshCounts } from "@/boot";
import { date, qty } from "@/format";
import { confirmAction } from "@/leave";

const A = "rx_stock.ui_api."; // rx_stock's surface for rx_ui
const route = useRoute();
const session = decodeURIComponent(route.params.session);
const s = ref(null);
const rows = ref([]);
const pending = ref(0);
const areas = ref([]);
const area = ref(null);
const card = ref(null);
const count = ref(null);
const note = ref("");
const matches = ref([]);
const error = ref("");
const adding = ref(false);
const finished = ref(false);
const showLeft = ref(false);
const left = ref([]);
const scanBox = ref(null);
const qtyBox = ref(null);

const sub = computed(() => (s.value ? `${s.value.warehouse} · ${s.value.count_type}${s.value.blind ? " · blind" : ""} · ${pending.value} left` : session));
const areaName = (a) => areas.value.find((x) => x.name === a)?.area_name || a || "";
const canAdd = computed(() => card.value && count.value !== null && count.value !== "" && Number(count.value) >= 0 && (!card.value.has_batch_no || card.value.batch_no) && (!s.value?.by_area || area.value) && !adding.value);

async function call(method, args) {
	error.value = "";
	try {
		return await api(A + method, { session, ...args });
	} catch (e) {
		error.value = errorText(e);
		return null;
	}
}

onMounted(async () => {
	const r = await call("count_start");
	if (!r) return;
	s.value = r.session;
	rows.value = r.rows;
	pending.value = r.session.pending_count;
	if (s.value.by_area) {
		areas.value = (await call("count_areas")) || [];
		let saved = null;
		try {
			saved = localStorage.getItem(`rxc-area-${session}`);
		} catch {
			/* no storage */
		}
		const okArea = (a) => areas.value.some((x) => x.name === a);
		area.value = s.value.area || (okArea(saved) ? saved : areas.value.length === 1 ? areas.value[0].name : null);
	}
});

function saveArea() {
	try {
		localStorage.setItem(`rxc-area-${session}`, area.value || "");
	} catch {
		/* no storage */
	}
}

function show(c) {
	card.value = { ...c, batch_no: c.batch_no || (c.batches?.length === 1 ? c.batches[0].batch_no : null) };
	count.value = null;
	note.value = "";
	matches.value = [];
	nextTick(() => qtyBox.value?.focus());
}

async function scan(code) {
	const r = await call("count_lookup", { code, area: area.value });
	if (!r) return;
	if (r.matches) {
		matches.value = r.matches;
		card.value = null;
	} else if (r.item_code) show(r);
}

async function search(txt) {
	if (!txt) return (matches.value = []);
	await scan(txt);
}

async function pick(item_code) {
	const r = await call("count_item", { item_code, area: area.value });
	if (r) show(r);
}

async function add() {
	if (!canAdd.value) return;
	adding.value = true;
	const c = card.value;
	const r = await call("count_add", { item_code: c.item_code, batch_no: c.batch_no, qty: Number(count.value) * (c.factor || 1), note: note.value, area: area.value });
	adding.value = false;
	if (!r) return;
	rows.value = r.rows;
	pending.value = r.pending;
	toast.success(`Added ${c.item_name}`);
	card.value = null;
	scanBox.value?.reset();
}

async function remove(r) {
	const got = await call("count_remove", { row: r.name });
	if (got) {
		rows.value = got.rows;
		pending.value = got.pending;
	}
}

async function loadLeft() {
	left.value = (await call("count_not_counted", { area: s.value?.by_area ? area.value : undefined })) || [];
}
watch(showLeft, (v) => v && loadLeft());

async function countThis(l) {
	showLeft.value = false;
	const r = await call("count_item", { item_code: l.item_code, area: area.value });
	if (r) show({ ...r, batch_no: l.batch_no || r.batch_no });
}

async function finish() {
	if (!(await confirmAction("Finished counting?", "Your count goes to the manager. You can't add to it after.", "Done", "gray"))) return;
	const r = await call("count_done");
	if (r === null && error.value) return;
	finished.value = true;
	refreshCounts();
}
</script>
