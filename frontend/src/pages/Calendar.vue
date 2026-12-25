<!-- /calendar: what's due on which day, and events people schedule (rx_ui.api.calendar), on
     frappe-ui's Calendar (experimental): Month, Week, Day, and an Agenda (a phone opens on it and
     has Month and Agenda only).
       customer requests  still open, on their needed-by day (amber; late ones orange) → the request
       refills            active medication on its next refill day (violet; overdue orange) → the medication
       events             made here: click a day (or a time in Week / Day) to add one, click one to
                          change it, drag to move it. Everyone, a branch (its staff only: rx_setup
                          holds it) or just me (Frappe's Public / Private).
     Chips above show or hide each kind (kept on this device). A request's or a refill's day is
     its record's: dragging one puts it back. -->
<template>
	<PageTop title="Calendar" subtitle="Customer requests, refills due and events" desk="/app/event/view/calendar/default" desk-title="Events in the desk">
		<template #actions>
			<Button v-if="d?.can_add" variant="solid" size="sm" icon-left="lucide-plus" @click="add()">Add event</Button>
		</template>
		<template #mobile>
			<Button v-if="d?.can_add" variant="ghost" size="md" icon="lucide-plus" label="Add event" @click="add()" />
		</template>
	</PageTop>
	<div class="@container mx-auto flex w-full max-w-[1400px] flex-col px-4 py-3 sm:px-5">
		<div class="mb-3 flex flex-wrap items-center gap-2">
			<button
				v-for="k in kinds"
				:key="k.key"
				type="button"
				class="inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs"
				:class="hidden.includes(k.key) ? 'border-outline-gray-2 text-ink-gray-5' : 'border-outline-gray-3 bg-surface-gray-2 text-ink-gray-8'"
				:aria-pressed="!hidden.includes(k.key)"
				@click="toggle(k.key)"
			>
				<span class="size-2 rounded-full" :style="{ background: hidden.includes(k.key) ? 'var(--ink-gray-3)' : `var(--ink-${k.colour}-6)` }" />
				{{ k.label }}<span v-if="counts[k.key]" class="tabular-nums text-ink-gray-5">{{ counts[k.key] }}</span>
			</button>
			<span v-if="loading" class="text-xs text-ink-gray-5">Loading…</span>
		</div>
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<div class="h-[calc(100dvh-11rem)] min-h-[480px] md:h-[calc(100dvh-9.5rem)]">
			<Calendar
				:key="isMobile ? 'phone' : 'desk'"
				:events="shown"
				:loading="loading"
				:config="config"
				:on-click="open"
				:on-dbl-click="open"
				:on-cell-click="cell"
				@range-change="range"
				@update="moved"
				@delete="removed"
			>
				<!-- a phone: the calendar's own header is wider than the screen -->
				<template v-if="isMobile" #header="{ currentMonthYear, activeView, decrement, increment, updateActiveView, setCalendarDate }">
					<div class="mb-2 grid gap-2">
						<div class="flex items-center gap-1">
							<span class="min-w-0 flex-1 truncate text-base font-medium text-ink-gray-8">{{ currentMonthYear }}</span>
							<Button variant="ghost" size="md" icon="lucide-chevron-left" label="Back" @click="decrement()" />
							<Button variant="ghost" size="md" @click="setCalendarDate()">Today</Button>
							<Button variant="ghost" size="md" icon="lucide-chevron-right" label="Forward" @click="increment()" />
						</div>
						<div class="flex w-fit rounded-4 bg-surface-gray-2 p-0.5 text-xs" role="tablist" aria-label="View">
							<button v-for="m in ['Agenda', 'Month']" :key="m" type="button" role="tab" :aria-selected="activeView === m" class="rounded-3 px-3 py-1" :class="activeView === m ? 'bg-surface-base text-ink-gray-9 shadow-sm' : 'text-ink-gray-6'" @click="updateActiveView(m)">{{ m }}</button>
						</div>
					</div>
				</template>
			</Calendar>
		</div>
	</div>

	<!-- an event: new, changed, or (someone else's) just shown -->
	<Dialog v-model:open="dlg" :title="v.name ? (v.can_edit ? 'Change event' : v.subject) : 'New event'" size="md">
		<div v-if="v.name && !v.can_edit" class="space-y-2 text-sm text-ink-gray-8">
			<p>{{ when(v) }}</p>
			<p v-if="v.description" class="whitespace-pre-line text-ink-gray-7">{{ v.description }}</p>
			<p class="text-xs text-ink-gray-5">{{ v.branch ? `For ${v.branch}` : v.everyone ? "Everyone sees it" : "Only its maker sees it" }}. Only whoever made it can change it.</p>
		</div>
		<div v-else class="space-y-3">
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Title <span class="text-ink-red-6">*</span></span>
				<input ref="titleRef" v-model="v.subject" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" placeholder="e.g. Supplier visit, stock count, staff meeting" />
			</label>
			<div>
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Who sees it</span>
				<div class="flex flex-wrap items-center gap-2">
					<div class="flex w-fit rounded-4 bg-surface-gray-2 p-0.5 text-sm" role="radiogroup" aria-label="Who sees it">
						<button v-for="o in whoOptions" :key="o.k" type="button" role="radio" :aria-checked="v.who === o.k" class="rounded-3 px-3 py-1" :class="v.who === o.k ? 'bg-surface-base text-ink-gray-9 shadow-sm' : 'text-ink-gray-6'" @click="pickWho(o.k)">{{ o.l }}</button>
					</div>
					<!-- the branch: a choice when the person has more than one -->
					<Choice v-if="v.who === 'branch' && branches.length > 1" v-model="v.branch" :options="branches" label="Branch" class="min-w-40 flex-1" />
				</div>
				<p class="mt-1 text-xs text-ink-gray-5">{{ v.who === "branch" ? `Only ${v.branch || "the branch"}'s staff see it.` : v.who === "me" ? "Only you see it." : "Everyone sees it." }}</p>
			</div>
			<div class="grid grid-cols-2 gap-3">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Day <span class="text-ink-red-6">*</span></span>
					<DateField v-model="v.date" @update:model-value="(x) => (v.to_date && x && v.to_date < x ? (v.to_date = x) : null)" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Until</span>
					<DateField v-model="v.to_date" :min="v.date || undefined" placeholder="Same day" />
				</label>
			</div>
			<Checkbox v-model="v.all_day" size="sm" label="All day" />
			<div v-if="!v.all_day" class="grid grid-cols-2 gap-3">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">From</span>
					<input v-model="v.from_time" type="time" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm tabular-nums" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">To</span>
					<input v-model="v.to_time" type="time" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm tabular-nums" />
				</label>
			</div>
			<div>
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Colour</span>
				<div class="flex gap-2" role="radiogroup" aria-label="Colour">
					<button v-for="c in COLOURS" :key="c" type="button" role="radio" :aria-checked="v.colour === c" :aria-label="c" class="size-6 rounded-full ring-offset-2 ring-offset-surface-base" :class="v.colour === c ? 'ring-2 ring-outline-gray-4' : ''" :style="{ background: `var(--ink-${c}-6)` }" @click="v.colour = c" />
				</div>
			</div>
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Note</span>
				<textarea v-model="v.description" rows="2" class="w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 py-2 text-sm" />
			</label>
			<p v-if="v.repeats" class="text-xs text-ink-gray-5">This event repeats: how it repeats is changed in the desk.</p>
			<ErrorNote v-if="dlgError" :text="dlgError" />
		</div>
		<template #actions>
			<div class="flex items-center gap-2">
				<Button v-if="v.name && v.can_edit" variant="ghost" theme="red" icon-left="lucide-trash-2" :loading="busy === 'delete'" @click="del">Delete</Button>
				<a v-if="v.desk_url" :href="v.desk_url" class="text-sm text-ink-gray-6 hover:underline">In the desk</a>
				<div class="ms-auto flex gap-2">
					<Button variant="ghost" @click="dlg = false">{{ v.name && !v.can_edit ? "Close" : "Cancel" }}</Button>
					<Button v-if="!v.name || v.can_edit" variant="solid" icon-left="lucide-check" :loading="busy === 'save'" :disabled="!(v.subject || '').trim() || !v.date" @click="save">Save</Button>
				</div>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, nextTick, reactive, ref } from "vue";
import { useRouter } from "vue-router";
import { Button, Checkbox, Dialog, toast } from "frappe-ui";
import { Calendar } from "frappe-ui/experimental";
import Choice from "@/components/Choice.vue";
import DateField from "@/components/DateField.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import { api, errorText } from "@/api";
import { date as fmtDate } from "@/format";
import { isMobile } from "@/screen";

const router = useRouter();
const COLOURS = ["blue", "green", "amber", "orange", "violet", "pink", "cyan"];
const KINDS = { request: { label: "Customer requests", colour: "amber" }, refill: { label: "Refills due", colour: "violet" }, event: { label: "Events", colour: "blue" } };
const STORE = "rx_calendar_hidden";

const d = ref(null);
const loading = ref(false);
const error = ref("");
const hidden = ref(read());
let span = null;
let seq = 0;

function read() {
	try {
		return JSON.parse(localStorage.getItem(STORE) || "[]");
	} catch {
		return [];
	}
}
function toggle(k) {
	hidden.value = hidden.value.includes(k) ? hidden.value.filter((x) => x !== k) : [...hidden.value, k];
	try {
		localStorage.setItem(STORE, JSON.stringify(hidden.value));
	} catch {
		/* private mode: not kept */
	}
}

const kinds = computed(() => (d.value?.kinds || ["event"]).map((k) => ({ key: k, ...KINDS[k] })));
const counts = computed(() => (d.value?.items || []).reduce((t, x) => ((t[x.kind] = (t[x.kind] || 0) + 1), t), {}));
// the calendar's events: requests and refills are whole days; an event keeps its times
const shown = computed(() =>
	(d.value?.items || [])
		.filter((x) => !hidden.value.includes(x.kind))
		.map((x) => ({
			id: x.id,
			title: x.title,
			fromDate: x.date,
			toDate: x.to_date || x.date,
			fromTime: x.all_day ? "00:00" : x.from_time,
			toTime: x.all_day ? "23:59" : x.to_time,
			isFullDay: !!x.all_day,
			color: x.colour,
			participant: x.kind === "request" ? x.status : x.kind === "refill" ? (x.late ? "Overdue" : "Refill") : x.branch || (x.everyone ? "Everyone" : "Just me"),
			item: x,
		})),
);
const config = computed(() => ({
	defaultMode: isMobile.value ? "Agenda" : "Month",
	disableModes: isMobile.value ? ["Day", "Week"] : [], // a phone's header fits two
	isEditMode: true,
	enableShortcuts: !isMobile.value,
	timeFormat: "12h", // its 24h labels carry seconds (09:00:00)
	scrollToHour: 8,
	weekends: ["sunday"],
}));

async function range(p) {
	span = p;
	await load();
}
async function load() {
	if (!span) return;
	const me = ++seq;
	loading.value = true;
	error.value = "";
	try {
		const got = await api("rx_ui.api.calendar.get", { start: span.startDate, end: span.endDate });
		if (me === seq) d.value = got;
	} catch (e) {
		if (me === seq) error.value = errorText(e);
	} finally {
		if (me === seq) loading.value = false;
	}
}

// ---- clicks and drags ----------------------------------------------------------------------
async function open({ calendarEvent }) {
	const x = calendarEvent?.item;
	if (!x) return;
	if (x.kind !== "event") return router.push(x.to);
	try {
		const e = await api("rx_ui.api.calendar.event", { name: x.name });
		fill({ ...e, who: !e.everyone ? "me" : e.branch ? "branch" : "everyone", all_day: !!e.all_day, to_date: e.to_date === e.date ? null : e.to_date });
		dlg.value = true;
	} catch (e) {
		toast.error(errorText(e));
	}
}
function cell({ date, time, isFullDay }) {
	if (!d.value?.can_add) return;
	const day = typeof date === "string" ? date.slice(0, 10) : iso(date);
	add(day, isFullDay || !time ? null : time);
}
async function moved(ev) {
	const x = ev.item;
	if (!x || x.kind !== "event") {
		toast.info(x?.kind === "request" ? "Change the needed-by date on the request" : "The refill date follows the medication's refills");
		return load();
	}
	if (!x.can_edit || x.repeats) {
		toast.info(x.repeats ? "This event repeats: change it from its details" : "Only whoever made this event can move it");
		return load();
	}
	try {
		await api("rx_ui.api.calendar.move_event", { name: x.name, date: ev.fromDate, to_date: ev.toDate, from_time: x.all_day ? null : ev.fromTime, to_time: x.all_day ? null : ev.toTime });
		toast.success("Moved");
	} catch (e) {
		toast.error(errorText(e));
	}
	load();
}
async function removed(id) {
	const x = (d.value?.items || []).find((i) => i.id === id);
	if (!x || x.kind !== "event" || !x.can_edit) return load();
	try {
		await api("rx_ui.api.calendar.delete_event", { name: x.name });
		toast.success("Deleted");
	} catch (e) {
		toast.error(errorText(e));
	}
	load();
}

// ---- the event dialog ----------------------------------------------------------------------
const dlg = ref(false);
const busy = ref("");
const dlgError = ref("");
const titleRef = ref(null);
const v = reactive({});
const iso = (t) => `${t.getFullYear()}-${String(t.getMonth() + 1).padStart(2, "0")}-${String(t.getDate()).padStart(2, "0")}`;
function fill(x) {
	for (const k of Object.keys(v)) delete v[k];
	Object.assign(v, x);
	dlgError.value = "";
}
function add(day = null, time = null) {
	const h = time ? Number(time.slice(0, 2)) : 9;
	const pad = (n) => String(Math.min(n, 23)).padStart(2, "0");
	fill({ subject: "", date: day || d.value?.today || iso(new Date()), to_date: null, all_day: false, from_time: `${pad(h)}:${time ? time.slice(3, 5) : "00"}`, to_time: `${pad(h + 1)}:${time ? time.slice(3, 5) : "00"}`, who: "everyone", branch: d.value?.my_branch || null, colour: "blue", description: "", can_edit: true });
	dlg.value = true;
	nextTick(() => titleRef.value?.focus());
}
// who sees it: everyone, one branch (when the person has branches: rx_setup's Event Branch), just me
const branches = computed(() => d.value?.branches || []);
const whoOptions = computed(() => [{ k: "everyone", l: "Everyone" }, ...(branches.value.length ? [{ k: "branch", l: "My branch" }] : []), { k: "me", l: "Just me" }]);
function pickWho(k) {
	v.who = k;
	if (k === "branch" && !v.branch) v.branch = d.value?.my_branch || branches.value[0] || null;
}
const when = (x) => `${fmtDate(x.date)}${x.to_date && x.to_date !== x.date ? ` – ${fmtDate(x.to_date)}` : ""}${x.all_day ? " · all day" : x.from_time ? ` · ${x.from_time}${x.to_time ? `–${x.to_time}` : ""}` : ""}`;
async function save() {
	busy.value = "save";
	dlgError.value = "";
	try {
		await api("rx_ui.api.calendar.save_event", { values: JSON.stringify({ ...v, all_day: v.all_day ? 1 : 0, branch: v.who === "branch" ? v.branch : null }) });
		toast.success(v.name ? "Saved" : "Event added");
		dlg.value = false;
		load();
	} catch (e) {
		dlgError.value = errorText(e);
	} finally {
		busy.value = "";
	}
}
async function del() {
	busy.value = "delete";
	try {
		await api("rx_ui.api.calendar.delete_event", { name: v.name });
		toast.success("Deleted");
		dlg.value = false;
		load();
	} catch (e) {
		dlgError.value = errorText(e);
	} finally {
		busy.value = "";
	}
}
</script>
