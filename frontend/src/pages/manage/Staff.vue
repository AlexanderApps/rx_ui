<!-- /staff: who works here (rx_setup's Rx Staff, through rx_ui.api.staff), as far as this
     person may manage them: role and other roles, branches, signed in or not yet, on / off;
     search, by branch. Add or change someone (Rx Setup makes their login and access), turn
     them off or on, give a new person their first sign-in link (emailed, or copied to pass on). -->
<template>
	<PageTop title="Staff" subtitle="Who works here and what they can do" back="/">
		<template #actions>
			<a href="/app/rx-staff" title="In the desk"><Button variant="ghost" size="sm" icon-left="lucide-external-link">In the desk</Button></a>
			<Button variant="solid" size="sm" icon-left="lucide-user-plus" @click="edit(null)">Add staff</Button>
		</template>
		<template #mobile>
			<a href="/app/rx-staff"><Button variant="ghost" size="md" icon="lucide-external-link" label="In the desk" /></a>
			<Button variant="ghost" size="md" icon="lucide-user-plus" label="Add staff" @click="edit(null)" />
		</template>
	</PageTop>
	<div class="@container mx-auto w-full max-w-[1000px] px-4 py-4 sm:px-5">
		<ErrorNote v-if="error" :text="error" class="mb-3" />
		<ListSkeleton v-if="!o && !error" class="mt-2" />
		<template v-else-if="o">
			<StickyBar>
				<div class="mb-3 flex flex-wrap items-center gap-2">
					<label class="flex h-9 min-w-[12rem] flex-1 items-center gap-2 rounded-4 border border-outline-gray-2 bg-surface-base px-3">
						<span class="lucide-search size-4 shrink-0 text-ink-gray-5" />
						<input v-model="txt" type="search" class="min-w-0 flex-1 border-0 bg-transparent p-0 text-sm shadow-none focus:ring-0" placeholder="Name, email or mobile" aria-label="Find a staff member" @input="later" />
					</label>
					<div v-if="o.branches.length > 1" class="w-48"><Choice v-model="branch" :options="[{ value: '', label: 'Every branch' }, ...o.branches]" label="Branch" @change="load" /></div>
				</div>
				<div class="mb-3 rx-chips flex flex-wrap gap-1.5">
					<button v-for="s in SHOW" :key="s.k" type="button" class="rounded-full border px-2.5 py-0.5 text-xs" :class="show === s.k ? 'border-transparent bg-surface-gray-9 text-ink-gray-1' : 'border-outline-gray-2 text-ink-gray-7'" @click="show = s.k; load()">{{ s.l }}</button>
				</div>
			</StickyBar>
			<div v-if="!o.rows.length" class="rounded-6 border border-outline-gray-1 bg-surface-base px-4 py-8 text-center text-sm text-ink-gray-5">{{ txt || branch || show ? "Nobody here." : "No staff you manage yet." }}</div>
			<ul v-else class="relative divide-y divide-outline-gray-1 overflow-hidden rounded-6 border border-outline-gray-1 bg-surface-base">
				<RxLoader cover :show="loading" compact />
				<li v-for="r in o.rows" :key="r.name" class="flex items-center gap-2 px-4 py-2.5" :class="r.enabled ? '' : 'opacity-60'">
					<button type="button" class="min-w-0 flex-1 text-start" :disabled="r.name === o.me" @click="edit(r)">
						<div class="flex flex-wrap items-center gap-x-2 gap-y-1">
							<span class="truncate text-sm text-ink-gray-9">{{ r.full_name }}</span>
							<Badge v-if="r.name === o.me" theme="gray" label="You" />
							<Badge v-if="!r.enabled" theme="gray" label="Off" />
							<Badge v-else-if="!r.ready" theme="blue" label="Setting up" />
							<Badge v-else-if="!r.signed_in" theme="amber" label="Not signed in yet" />
						</div>
						<div class="truncate text-xs text-ink-gray-5">{{ [[r.role, ...r.additional_roles].join(" + "), r.all_branches ? "All branches" : r.branches.join(", "), r.mobile].filter(Boolean).join(" · ") }}</div>
					</button>
					<Button v-if="r.enabled && r.ready && !r.signed_in && r.name !== o.me" variant="subtle" size="sm" icon-left="lucide-link" @click="linkFor(r)">Sign-in link</Button>
					<span v-else-if="r.last_active" class="hidden shrink-0 text-xs text-ink-gray-5 sm:block">active {{ date(String(r.last_active).slice(0, 10)) }}</span>
				</li>
			</ul>
					</template>
	</div>
	<StaffDialog v-model:open="dlg" :row="editing" :templates="o?.templates || []" :branches="o?.branches || []" :all-ok="!!o?.all_branches_ok" :genders="o?.genders || []" @saved="load" @link="(r) => ((dlg = false), linkFor(r))" />
	<Dialog v-model:open="linkOpen" :title="`First sign-in for ${linkRow?.full_name || ''}`" size="md">
		<div class="space-y-3 text-sm">
			<p class="text-ink-gray-7">They open the link, set their own password, and sign in with <span class="font-medium">{{ linkRow?.email }}</span>. Nobody else sees the password.</p>
			<div v-if="link" class="flex gap-2">
				<input :value="link" readonly class="h-9 min-w-0 flex-1 rounded-4 border border-outline-gray-2 bg-surface-gray-1 px-2.5 font-mono text-xs" aria-label="Sign-in link" @focus="$event.target.select()" />
				<Button variant="solid" size="md" icon-left="lucide-copy" @click="copy">Copy</Button>
			</div>
			<p v-if="link" class="text-xs text-ink-gray-5">Pass it on privately (WhatsApp, SMS). It works once, and stops working after the time set for password links on this site.</p>
			<ErrorNote v-if="linkError" :text="linkError" />
		</div>
		<template #actions>
			<div class="flex flex-wrap justify-end gap-2">
				<Button v-if="o?.can_email && !link" variant="solid" icon-left="lucide-mail" :loading="linkBusy === 'send'" @click="getLink(1)">Email it to them</Button>
				<Button v-if="!link" :variant="o?.can_email ? 'subtle' : 'solid'" icon-left="lucide-link" :loading="linkBusy === 'copy'" @click="getLink(0)">Make a link to copy</Button>
				<Button v-else variant="ghost" @click="linkOpen = false">Done</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import StickyBar from "@/components/StickyBar.vue";
import { ref } from "vue";
import { Badge, Button, Dialog, toast } from "frappe-ui";
import Choice from "@/components/Choice.vue";
import ErrorNote from "@/components/ErrorNote.vue";
import PageTop from "@/components/PageTop.vue";
import RxLoader from "@/components/RxLoader.vue";
import ListSkeleton from "@/components/skeletons/ListSkeleton.vue";
import StaffDialog from "@/components/StaffDialog.vue";
import { api, errorText } from "@/api";
import { date } from "@/format";

const SHOW = [
	{ k: "", l: "Everyone" },
	{ k: "on", l: "On" },
	{ k: "off", l: "Turned off" },
];
const o = ref(null);
const error = ref("");
const loading = ref(false);
const txt = ref("");
const branch = ref("");
const show = ref("");
const dlg = ref(false);
const editing = ref(null);
const linkOpen = ref(false);
const linkRow = ref(null);
const link = ref("");
const linkError = ref("");
const linkBusy = ref("");
let timer = null;

function later() {
	clearTimeout(timer);
	timer = setTimeout(load, 300);
}

async function load() {
	loading.value = true;
	error.value = "";
	try {
		o.value = await api("rx_ui.api.staff.overview", { txt: txt.value || null, branch: branch.value || null, show: show.value || null });
	} catch (e) {
		error.value = errorText(e);
	} finally {
		loading.value = false;
	}
}

function edit(r) {
	editing.value = r;
	dlg.value = true;
}

function linkFor(r) {
	linkRow.value = r;
	link.value = "";
	linkError.value = "";
	linkOpen.value = true;
}

async function getLink(send) {
	linkBusy.value = send ? "send" : "copy";
	linkError.value = "";
	try {
		const r = await api("rx_ui.api.staff.sign_in_link", { name: linkRow.value.name, send });
		if (r.sent) {
			toast.success(`Sign-in link emailed to ${r.email}`);
			linkOpen.value = false;
		} else link.value = r.link;
	} catch (e) {
		linkError.value = errorText(e);
	} finally {
		linkBusy.value = "";
	}
}

async function copy() {
	try {
		await navigator.clipboard.writeText(link.value);
		toast.success("Link copied");
	} catch {
		toast.error("Couldn't copy: select the link and copy it");
	}
}

load();
</script>
