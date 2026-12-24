<!-- Settings → Password: Frappe's own password change (rx_ui.api.account.change_password):
     a wrong current password is a plain error, never a sign-out; the site's strength rules.
     frappe-ui's password fields (show / hide, Ctrl+I). -->
<template>
	<SettingsHeader title="Password" description="Change the password you sign in with." />
	<SettingsBody>
		<form class="max-w-sm space-y-3" @submit.prevent="save">
			<input :value="user" autocomplete="username" class="hidden" aria-hidden="true" tabindex="-1" readonly />
			<FormControl v-model="pw.old" type="password" label="Current password" variant="outline" size="md" autocomplete="current-password" required />
			<FormControl v-model="pw.new" type="password" label="New password" variant="outline" size="md" autocomplete="new-password" required />
			<FormControl
				v-model="pw.again"
				type="password"
				label="New password again"
				variant="outline"
				size="md"
				autocomplete="new-password"
				required
				:error="mismatch ? 'The two new passwords aren\'t the same.' : undefined"
			/>
			<ErrorNote v-if="error" :text="error" />
			<Button type="submit" variant="solid" :loading="busy" :disabled="!pw.old || !pw.new || !pw.again || mismatch">Change password</Button>
		</form>
	</SettingsBody>
</template>

<script setup>
import { computed, reactive, ref, watch } from "vue";
import { Button, FormControl, SettingsBody, SettingsHeader, toast } from "frappe-ui";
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
