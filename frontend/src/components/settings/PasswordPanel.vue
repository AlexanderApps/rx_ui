<!-- Settings → Password: Frappe's own password change (rx_ui.api.account.change_password):
     a wrong current password is a plain error, never a sign-out; the site's strength rules. -->
<template>
	<SettingsHeader title="Password" description="Change the password you sign in with." />
	<SettingsBody>
		<form class="max-w-sm space-y-3" @submit.prevent="save">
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
			<ErrorNote v-if="error" :text="error" />
			<Button type="submit" variant="solid" :loading="busy" :disabled="!pw.old || !pw.new || !pw.again || mismatch">Change password</Button>
		</form>
	</SettingsBody>
</template>

<script setup>
import { computed, reactive, ref, watch } from "vue";
import { Button, SettingsBody, SettingsHeader, toast } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import { api, errorText } from "@/api";
import { bootNow } from "@/boot";

const emit = defineEmits(["dirty"]);
const user = computed(() => bootNow()?.user);
const pw = reactive({ old: "", new: "", again: "" });
const busy = ref(false);
const error = ref("");
const mismatch = computed(() => !!pw.again && pw.new !== pw.again);
watch(() => !!(pw.old || pw.new || pw.again), (d) => emit("dirty", d));

async function save() {
	busy.value = true;
	error.value = "";
	try {
		await api("rx_ui.api.account.change_password", { old_password: pw.old, new_password: pw.new });
		Object.assign(pw, { old: "", new: "", again: "" });
		toast.success("Password changed");
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}
</script>
