<!-- My account: name and phone (the person's own User), and a new password (Frappe's own
     password change, through rx_ui.api.account: a wrong current password is a plain error,
     never a sign-out; the site's strength rules). Opened from Me on a
     phone and from the account menu on a computer. tab: "profile" or "password". -->
<template>
	<Dialog v-model:open="open" :title="tab === 'password' ? 'Change password' : 'My account'" size="md">
		<div class="mb-4 flex rounded-4 bg-surface-gray-2 p-0.5 text-sm" role="tablist">
			<button v-for="t in TABS" :key="t.k" role="tab" :aria-selected="tab === t.k" class="flex-1 rounded-3 px-2.5 py-1" :class="tab === t.k ? 'bg-surface-base text-ink-gray-9 shadow-sm' : 'text-ink-gray-6'" @click="tab = t.k">{{ t.l }}</button>
		</div>

		<div v-if="tab === 'profile'" class="space-y-3">
			<div class="grid grid-cols-2 gap-3">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">First name</span>
					<input v-model="p.first_name" autocomplete="given-name" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Last name</span>
					<input v-model="p.last_name" autocomplete="family-name" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" />
				</label>
			</div>
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Mobile number</span>
				<input v-model="p.mobile_no" type="tel" autocomplete="tel" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" />
			</label>
			<div class="text-xs text-ink-gray-5">Signed in as {{ user }}</div>
		</div>

		<form v-else class="space-y-3" @submit.prevent="savePassword">
			<input :value="user" autocomplete="username" class="hidden" aria-hidden="true" tabindex="-1" readonly />
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Current password</span>
				<input v-model="pw.old" type="password" autocomplete="current-password" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" />
			</label>
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">New password</span>
				<input v-model="pw.new" type="password" autocomplete="new-password" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" />
			</label>
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">New password again</span>
				<input v-model="pw.again" type="password" autocomplete="new-password" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" :class="mismatch ? 'border-outline-red-3' : ''" />
			</label>
			<div v-if="mismatch" class="text-xs text-ink-red-7">The two new passwords aren't the same.</div>
		</form>

		<ErrorNote v-if="error" :text="error" class="mt-3" />
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="open = false">Cancel</Button>
				<Button v-if="tab === 'profile'" variant="solid" icon-left="lucide-check" :loading="busy" :disabled="!p.first_name" @click="saveProfile">Save</Button>
				<Button v-else variant="solid" icon-left="lucide-key-round" :loading="busy" :disabled="!pw.old || !pw.new || mismatch || !pw.again" @click="savePassword">Change password</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, reactive, ref, watch } from "vue";
import { Button, Dialog, toast } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import { api, errorText } from "@/api";
import { bootNow } from "@/boot";

const open = defineModel("open", { type: Boolean, default: false });
const props = defineProps({ start: { type: String, default: "profile" } });
const TABS = [
	{ k: "profile", l: "Profile" },
	{ k: "password", l: "Password" },
];
const tab = ref(props.start);
const user = computed(() => bootNow()?.user);
const p = reactive({ first_name: "", last_name: "", mobile_no: "" });
const pw = reactive({ old: "", new: "", again: "" });
const busy = ref(false);
const error = ref("");
const mismatch = computed(() => !!pw.again && pw.new !== pw.again);

watch(open, async (o) => {
	if (!o) return;
	tab.value = props.start;
	error.value = "";
	Object.assign(pw, { old: "", new: "", again: "" });
	try {
		const u = await api("rx_ui.api.account.get");
		Object.assign(p, { first_name: u.first_name || "", last_name: u.last_name || "", mobile_no: u.mobile_no || "" });
	} catch (e) {
		error.value = errorText(e);
	}
});

async function saveProfile() {
	busy.value = true;
	error.value = "";
	try {
		const r = await api("rx_ui.api.account.save", { first_name: p.first_name, last_name: p.last_name, mobile_no: p.mobile_no });
		const b = bootNow();
		if (b) b.full_name = r.full_name;
		toast.success("Saved");
		open.value = false;
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}

async function savePassword() {
	if (!pw.old || !pw.new || mismatch.value) return;
	busy.value = true;
	error.value = "";
	try {
		await api("rx_ui.api.account.change_password", { old_password: pw.old, new_password: pw.new });
		toast.success("Password changed");
		open.value = false;
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}
</script>
