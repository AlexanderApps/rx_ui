<!-- Settings → Advanced → Preview & Apply (rx_ui.api.setup_apply): what Rx Setup would change on
     the system for the whole setup, then applying it. Preview first; problems stop Apply. While it
     runs the steps are polled (no realtime here). New users' passwords are never shown here: the
     panel says how many wait and links to Rx Setup in the desk, which shows them once. -->
<template>
	<SettingsHeader>
		<div class="flex items-start justify-between gap-3 pb-4">
			<div class="min-w-0">
				<h2 class="text-lg font-semibold text-ink-gray-8">Preview &amp; Apply</h2>
				<p class="mt-1 text-base text-ink-gray-6">Puts the setup onto the system: settings marked After Apply, branches, staff, payment methods. Nothing changes until you apply.</p>
			</div>
			<a :href="st?.desk_url || '/app/rx-setup-settings'" class="inline-flex shrink-0 items-center gap-1 text-sm text-ink-gray-6 hover:text-ink-gray-9">Rx Setup in the desk <span class="lucide-external-link size-3.5" /></a>
		</div>
	</SettingsHeader>
	<SettingsBody>
		<LinesSkeleton v-if="!st && !error" look="cards" :rows="3" />
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<template v-if="st">
			<!-- new users' passwords: a count only, collected in the desk -->
			<div v-if="st.passwords_waiting" class="mb-3 flex flex-wrap items-center gap-x-3 gap-y-2 rounded-6 border border-outline-red-2 bg-surface-red-1 px-4 py-3 text-sm text-ink-red-7">
				<span class="lucide-key-round size-4 shrink-0" />
				<span class="min-w-0 flex-1">{{ st.passwords_waiting }} new {{ st.passwords_waiting === 1 ? "user's password is" : "users' passwords are" }} waiting. They're shown once, in Rx Setup in the desk, for 15 minutes after the apply.</span>
				<a :href="st.desk_url" class="ms-auto inline-flex shrink-0 items-center gap-1 font-medium underline">Open Rx Setup <span class="lucide-external-link size-3.5" /></a>
			</div>

			<!-- running: its steps as they finish -->
			<section v-if="st.running" class="mb-3 rounded-6 border border-outline-gray-1 px-4 py-3">
				<div v-if="st.stalled" class="mb-2 flex items-start gap-2 text-sm text-ink-amber-7">
					<span class="lucide-hourglass mt-0.5 size-4 shrink-0" />
					<span><span class="font-medium">Waiting for a background worker.</span> None is running, so this apply hasn't started; it starts as soon as the workers do. Ask your administrator if this lasts.</span>
				</div>
				<div v-else class="mb-2 flex items-center gap-2 text-sm font-medium text-ink-gray-9">
					<span class="lucide-loader-circle size-4 animate-spin text-ink-gray-6" />
					Applying… <span v-if="current" class="font-normal text-ink-gray-6">step {{ current.index }} of {{ current.total }}</span>
				</div>
				<ul class="space-y-1">
					<li v-for="p in st.progress" :key="p.step" class="flex items-center gap-2 text-sm">
						<span :class="[STATE[p.state]?.icon || 'lucide-circle', STATE[p.state]?.cls, 'size-4 shrink-0']" />
						<span class="min-w-0 flex-1 truncate text-ink-gray-8">{{ p.title }}</span>
						<span v-if="p.changes" class="shrink-0 text-xs tabular-nums text-ink-gray-5">{{ p.changes }} {{ p.changes === 1 ? "change" : "changes" }}</span>
					</li>
					<li v-if="!st.progress.length" class="text-sm text-ink-gray-5">Starting…</li>
				</ul>
				<p class="mt-2 text-xs text-ink-gray-5">You can close this: it carries on, and the result shows here and in the desk.</p>
			</section>

			<!-- the last run -->
			<section v-else-if="st.last" class="mb-3 flex flex-wrap items-center gap-x-3 gap-y-1 rounded-6 border border-outline-gray-1 px-4 py-3 text-sm">
				<Badge :theme="st.last.ok ? 'green' : 'red'" :label="st.last.ok ? 'Applied' : 'Stopped'" />
				<span class="min-w-0 flex-1 text-ink-gray-7">
					<span class="text-ink-gray-5">Last {{ st.last.mode === "apply" ? "apply" : "run" }}<template v-if="st.last.finished_at"> · {{ when(st.last.finished_at) }}</template>:</span>
					{{ st.last.ok ? st.last.summary : st.last.error || st.last.summary }}
				</span>
				<a :href="st.last_url" class="ms-auto inline-flex shrink-0 items-center gap-1 text-xs text-ink-gray-6 hover:text-ink-gray-9">{{ st.last.run }} <span class="lucide-external-link size-3" /></a>
				<p v-if="!st.last.ok" class="w-full text-xs text-ink-gray-5">The failing step was rolled back; earlier steps were kept. Put it right and apply again.</p>
			</section>

			<!-- no background worker: Apply can't start (the server refuses it too) -->
			<div v-if="st.no_worker && !st.running" class="mb-3 flex items-start gap-2 rounded-6 border border-outline-amber-2 bg-surface-amber-1 px-4 py-3 text-sm text-ink-amber-7">
				<span class="lucide-triangle-alert mt-0.5 size-4 shrink-0" />
				<span>No background worker is running, so Apply can't start. Preview still works. Start the workers, or ask your administrator.</span>
			</div>

			<div v-if="!st.running" class="mb-4 flex flex-wrap items-center justify-end gap-2">
				<a v-if="st.setup_status" :href="`${st.desk_url}#setup_status`" class="me-auto inline-flex items-center gap-1 text-xs text-ink-gray-5 hover:text-ink-gray-9">Setup status: {{ st.setup_status }} <span class="lucide-external-link size-3" /></a>
				<span v-if="plan && !plan.problems.length && changes" class="text-xs text-ink-gray-5" :class="{ 'me-auto': !st.setup_status }">Previewed {{ when(previewedAt) }}</span>
				<Button :variant="plan ? 'subtle' : 'solid'" icon-left="lucide-eye" :loading="previewing" @click="runPreview">{{ plan ? "Preview again" : "Preview" }}</Button>
				<Button v-if="plan && changes" variant="solid" icon-left="lucide-play" :disabled="!!plan.problems.length || !!plan.error || st.no_worker" :loading="starting" @click="runApply">Apply {{ changes }} {{ changes === 1 ? "change" : "changes" }}</Button>
			</div>

			<!-- the plan -->
			<template v-if="plan && !st.running">
				<ErrorNote v-if="plan.error" :text="plan.error" class="mb-3" />
				<div class="mb-3 flex flex-wrap gap-1.5">
					<Badge v-for="op in OPS.filter((o) => plan.counts[o])" :key="op" :theme="OP[op].theme" :label="count(plan.counts[op], op)" />
				</div>
				<div v-if="plan.problems.length" class="mb-3 rounded-6 border border-outline-red-2 bg-surface-red-1 px-4 py-3 text-sm text-ink-red-7">
					<p class="mb-1 font-medium">Put these right first: Apply is stopped until then.</p>
					<ul class="list-disc space-y-0.5 ps-5">
						<li v-for="(p, i) in plan.problems" :key="i">{{ p }}</li>
					</ul>
				</div>
				<p v-if="!changes && !plan.problems.length && !plan.error" class="mb-3 rounded-6 border border-outline-gray-1 px-4 py-6 text-center text-sm text-ink-gray-5">Nothing to change: the system matches the setup.</p>
				<div class="space-y-2">
					<section v-for="s in shownSteps" :key="s.step" class="overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
						<button type="button" class="flex w-full items-center gap-3 px-4 py-2.5 text-start hover:bg-surface-gray-1" :aria-expanded="!!openSteps[s.step]" @click="openSteps[s.step] = !openSteps[s.step]">
							<span class="lucide-chevron-right size-4 shrink-0 text-ink-gray-5 transition-transform" :class="openSteps[s.step] ? 'rotate-90' : ''" />
							<span class="min-w-0 flex-1 truncate text-sm font-medium text-ink-gray-9">{{ s.title }}</span>
							<span class="flex shrink-0 flex-wrap justify-end gap-1">
								<Badge v-for="op in OPS.filter((o) => o !== 'ok' && tally(s)[o])" :key="op" :theme="OP[op].theme" :label="count(tally(s)[op], op)" />
								<span v-if="!noticed(s).length" class="text-xs text-ink-gray-5">all correct</span>
							</span>
						</button>
						<ul v-if="openSteps[s.step]" class="space-y-1 border-t border-outline-gray-1 px-4 py-2.5">
							<li v-for="(a, i) in lines(s)" :key="i" class="flex items-start gap-2 text-sm">
								<span :class="[OP[a.op]?.icon || 'lucide-dot', OP[a.op]?.cls, 'mt-0.5 size-4 shrink-0']" :title="OP[a.op]?.label" />
								<span class="min-w-0 flex-1 break-words text-ink-gray-7">{{ a.text }}</span>
							</li>
						</ul>
					</section>
				</div>
				<button v-if="plan.counts.ok" type="button" class="mt-3 text-xs font-medium text-ink-gray-6 hover:text-ink-gray-9" @click="showOk = !showOk">
					{{ showOk ? "Hide what's already right" : `Show what's already right (${plan.counts.ok})` }}
				</button>
			</template>
		</template>
	</SettingsBody>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref } from "vue";
import { Badge, Button, SettingsBody, SettingsHeader, toast } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import LinesSkeleton from "@/components/skeletons/LinesSkeleton.vue";
import { api, errorText } from "@/api";
import { confirmAction } from "@/leave";

const OPS = ["create", "update", "remove", "warn", "error", "ok"];
const OP = {
	create: { label: "to create", theme: "green", icon: "lucide-plus", cls: "text-ink-green-7" },
	update: { label: "to update", theme: "blue", icon: "lucide-pencil", cls: "text-ink-blue-7" },
	remove: { label: "to remove", theme: "red", icon: "lucide-minus", cls: "text-ink-red-6" },
	warn: { label: "warnings", one: "warning", theme: "amber", icon: "lucide-triangle-alert", cls: "text-ink-amber-7" },
	error: { label: "errors", one: "error", theme: "red", icon: "lucide-circle-x", cls: "text-ink-red-6" },
	ok: { label: "correct", theme: "gray", icon: "lucide-check", cls: "text-ink-gray-4" },
	check: { label: "check", theme: "gray", icon: "lucide-check", cls: "text-ink-gray-4" },
};
const STATE = {
	running: { icon: "lucide-loader-circle animate-spin", cls: "text-ink-gray-6" },
	done: { icon: "lucide-circle-check", cls: "text-ink-green-7" },
	failed: { icon: "lucide-circle-x", cls: "text-ink-red-6" },
};
const POLL_MS = 2500;

const st = ref(null);
const error = ref("");
const plan = ref(null);
const previewedAt = ref(null);
const previewing = ref(false);
const starting = ref(false);
const showOk = ref(false);
const openSteps = reactive({});
let timer = null;

const changes = computed(() => (plan.value ? ["create", "update", "remove"].reduce((n, o) => n + (plan.value.counts[o] || 0), 0) : 0));
const current = computed(() => st.value?.progress.findLast((p) => p.state === "running") || st.value?.progress.at(-1));
const noticed = (s) => s.actions.filter((a) => !["ok", "check"].includes(a.op));
const lines = (s) => (showOk.value ? s.actions : noticed(s));
const shownSteps = computed(() => (plan.value?.steps || []).filter((s) => showOk.value || noticed(s).length));
const count = (n, op) => `${n} ${n === 1 && OP[op].one ? OP[op].one : OP[op].label}`;
const tally = (s) => s.actions.reduce((t, a) => ((t[a.op] = (t[a.op] || 0) + 1), t), {});
const when = (v) => {
	const d = v instanceof Date ? v : new Date(String(v).replace(" ", "T"));
	return isNaN(d) ? "" : d.toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
};

async function load() {
	try {
		const was = st.value?.running;
		st.value = await api("rx_ui.api.setup_apply.state");
		error.value = "";
		if (st.value.running) poll();
		else if (was) finished();
	} catch (e) {
		error.value = errorText(e);
	}
}
function poll() {
	clearTimeout(timer);
	timer = setTimeout(load, POLL_MS);
}
function finished() {
	plan.value = null; // the plan applied: a new preview shows what's left
	const l = st.value.last;
	if (l?.ok) toast.success("Applied. " + (l.summary || ""));
	else toast.error("Apply stopped. " + (l?.error || ""));
}

async function runPreview() {
	previewing.value = true;
	try {
		plan.value = await api("rx_ui.api.setup_apply.preview");
		previewedAt.value = new Date();
		for (const k of Object.keys(openSteps)) delete openSteps[k];
		// the steps with changes open by themselves when there are few
		const busy = plan.value.steps.filter((s) => noticed(s).length);
		if (busy.length <= 3) busy.forEach((s) => (openSteps[s.step] = true));
		error.value = "";
	} catch (e) {
		error.value = errorText(e);
	} finally {
		previewing.value = false;
	}
}

async function runApply() {
	const n = changes.value;
	const ok = await confirmAction("Apply the setup?", `${n} ${n === 1 ? "change" : "changes"} will be made to the system, as previewed. It runs in the background and takes a minute or two.`, "Apply", "gray");
	if (!ok) return;
	starting.value = true;
	try {
		await api("rx_ui.api.setup_apply.apply");
		st.value = { ...st.value, running: true, progress: [] };
		poll();
	} catch (e) {
		toast.error(errorText(e));
	} finally {
		starting.value = false;
	}
}

onMounted(load);
onBeforeUnmount(() => clearTimeout(timer));
</script>
