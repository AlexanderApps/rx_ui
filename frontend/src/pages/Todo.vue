<!-- /todo: what's waiting for the person (rx_ui.api.nav.todo). Work: drafts to finish,
     transfers, counts, expired stock, orders to approve and Rx Home's counts, each opening
     where it's cleared. Assigned to you: the desk's assignments (Done closes one). Then the
     notifications (opening one marks it read). Documents open here when rx_ui has their
     page, else in the desk. -->
<template>
	<PageTop title="To do" subtitle="Work, tasks and notifications for you">
		<!-- a phone has no sidebar: the Calendar is a tap away from To do -->
		<template #mobile>
			<RouterLink :to="{ name: 'calendar' }"><Button variant="ghost" size="md" icon="lucide-calendar-days" label="Calendar" /></RouterLink>
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<ListSkeleton v-if="!d && !error" :rows="6" end="badge" />
		<div v-else-if="d && empty" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-10 text-center">
			<div class="mx-auto mb-3 size-12 grid place-items-center rounded-full bg-surface-green-2"><span class="lucide-check size-6 text-ink-green-7" /></div>
			<div class="text-base font-medium text-ink-gray-9">Nothing waiting</div>
			<div class="mt-1 text-sm text-ink-gray-5">Transfers, counts, orders to approve, tasks given to you and notifications show up here.</div>
		</div>
		<template v-else-if="d">
			<!-- work -->
			<section v-if="d.items.length" class="mb-5">
				<h3 class="mb-1.5 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Work waiting</h3>
				<ul class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
					<li v-for="i in d.items" :key="i.key">
						<component :is="i.to ? 'RouterLink' : 'a'" v-bind="i.to ? { to: i.to } : { href: i.url }" class="flex items-center gap-3 px-4 py-3 hover:bg-surface-gray-1">
							<div class="rx-todo-icon size-9 shrink-0 grid place-items-center rounded-4" :data-tone="i.tone">
								<span :class="[icon(i.icon), 'size-4']" />
							</div>
							<div class="min-w-0 flex-1">
								<div class="truncate text-sm font-medium text-ink-gray-9">{{ i.label }}</div>
								<div v-if="i.title || i.url" class="truncate text-xs text-ink-gray-5">{{ [i.title, i.url ? "Opens in the desk" : null].filter(Boolean).join(" · ") }}</div>
							</div>
							<span class="rx-home-badge" :data-tone="i.tone">{{ i.count > 99 ? "99+" : i.count }}</span>
							<span :class="i.url ? 'lucide-external-link' : 'lucide-chevron-right'" class="size-4 shrink-0 text-ink-gray-4" aria-hidden="true" />
						</component>
					</li>
				</ul>
			</section>

			<!-- assigned -->
			<section v-if="d.assigned.rows.length" class="mb-5">
				<h3 class="mb-1.5 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Assigned to you · {{ d.assigned.count }}</h3>
				<ul class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
					<li v-for="t in d.assigned.rows" :key="t.name" class="flex items-center gap-3 px-4 py-2.5">
						<component :is="t.to ? 'RouterLink' : t.url ? 'a' : 'div'" v-bind="t.to ? { to: t.to } : t.url ? { href: t.url } : {}" class="min-w-0 flex-1">
							<span class="block truncate text-sm text-ink-gray-9">{{ t.text }}</span>
							<span class="block truncate text-xs text-ink-gray-5">
								<span v-if="t.due" :class="t.late ? 'text-ink-red-7' : ''">{{ t.late ? "was due" : "due" }} {{ date(t.due) }} · </span>{{ [t.doc, t.by ? `from ${t.by}` : null, t.url ? "opens in the desk" : null].filter(Boolean).join(" · ") }}
							</span>
						</component>
						<Badge v-if="t.high" theme="red" label="High" />
						<Button variant="subtle" size="sm" icon-left="lucide-check" :loading="busy === t.name" @click="done(t)">Done</Button>
					</li>
				</ul>
				<a v-if="d.assigned.count > d.assigned.rows.length" href="/desk/todo?status=Open" class="mt-2 inline-flex items-center gap-1.5 text-sm text-ink-gray-6 hover:text-ink-gray-9"><span class="lucide-external-link size-4" />All {{ d.assigned.count }} in the desk</a>
			</section>

			<!-- notifications -->
			<section v-if="d.notifications.rows.length">
				<div class="mb-1.5 flex items-center">
					<h3 class="flex-1 text-xs font-medium uppercase tracking-wide text-ink-gray-5">Notifications{{ d.notifications.unread ? ` · ${d.notifications.unread} new` : "" }}</h3>
					<button v-if="d.notifications.unread" class="text-xs text-ink-gray-6 hover:text-ink-gray-9" :disabled="busy === 'all'" @click="readAll">Mark all read</button>
				</div>
				<ul class="divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
					<li v-for="n in d.notifications.rows" :key="n.name">
						<component :is="n.to ? 'RouterLink' : n.url ? 'a' : 'button'" v-bind="n.to ? { to: n.to } : n.url ? { href: n.url } : { type: 'button' }" class="flex w-full items-start gap-3 px-4 py-2.5 text-left hover:bg-surface-gray-1" @click="read(n)">
							<span class="mt-1.5 size-2 shrink-0 rounded-full" :class="n.read ? 'bg-transparent' : 'bg-surface-blue-6'" :aria-label="n.read ? undefined : 'New'" />
							<span class="min-w-0 flex-1">
								<span class="block text-sm" :class="n.read ? 'text-ink-gray-6' : 'text-ink-gray-9'">{{ n.text }}</span>
								<span class="block truncate text-xs text-ink-gray-5">{{ [ago(n.when), n.from, n.url ? "opens in the desk" : null].filter(Boolean).join(" · ") }}</span>
							</span>
						</component>
					</li>
				</ul>
			</section>
		</template>
	</div>
</template>

<script setup>
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import { computed, onMounted, ref } from "vue";
import { Badge, Button } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import { api, errorText } from "@/api";
import { bootNow } from "@/boot";
import { date } from "@/format";
import { icon } from "@/icons";

const d = ref(null);
const error = ref("");
const busy = ref("");
const empty = computed(() => d.value && !d.value.items.length && !d.value.assigned.rows.length && !d.value.notifications.rows.length);

function ago(s) {
	const mins = Math.round((Date.now() - new Date(String(s).replace(" ", "T")).getTime()) / 60000);
	if (mins < 1) return "just now";
	if (mins < 60) return `${mins} min ago`;
	if (mins < 60 * 24) return `${Math.round(mins / 60)} h ago`;
	return date(String(s).slice(0, 10));
}

async function load() {
	try {
		const got = await api("rx_ui.api.nav.todo");
		d.value = got;
		const b = bootNow();
		if (b) b.todo = got.count; // the sidebar's number follows what's shown here
	} catch (e) {
		error.value = errorText(e);
	}
}

async function done(t) {
	busy.value = t.name;
	try {
		await api("rx_ui.api.nav.task_done", { name: t.name });
		await load();
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = "";
	}
}

function read(n) {
	if (n.read) return;
	n.read = true;
	d.value.notifications.unread = Math.max(0, d.value.notifications.unread - 1);
	const b = bootNow();
	if (b && b.todo) b.todo -= 1;
	api("rx_ui.api.nav.notifications_read", { name: n.name }).catch(() => {});
}

async function readAll() {
	busy.value = "all";
	try {
		await api("rx_ui.api.nav.notifications_read", {});
		await load();
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = "";
	}
}

onMounted(load);
</script>

<style>
/* the row's icon in its tone (Rx Home's badge colours) */
.rx-todo-icon {
	color: var(--gray-600);
	background: var(--gray-100);
}
.rx-todo-icon[data-tone="red"] {
	color: var(--red-600);
	background: var(--red-50);
}
.rx-todo-icon[data-tone="orange"] {
	color: var(--orange-600);
	background: var(--orange-50);
}
.rx-todo-icon[data-tone="blue"] {
	color: var(--blue-600);
	background: var(--blue-50);
}
.rx-todo-icon[data-tone="green"] {
	color: var(--green-600);
	background: var(--green-50);
}
[data-theme="dark"] .rx-todo-icon {
	background: var(--gray-800);
}
</style>
