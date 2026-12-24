<!-- Settings → Profile: the person's name and mobile number (their own User, through
     rx_ui.api.account), who they're signed in as, their branch and company. -->
<template>
	<SettingsHeader title="Profile" description="Your name and phone, as the pharmacy sees them." />
	<SettingsBody>
		<div class="flex items-center gap-3 pb-5 pt-1">
			<Avatar :label="b?.full_name" :image="b?.user_image" size="2xl" />
			<div class="min-w-0">
				<div class="truncate text-lg font-semibold text-ink-gray-9">{{ b?.full_name }}</div>
				<div class="truncate text-sm text-ink-gray-5">{{ b?.user }}</div>
				<div class="truncate text-sm text-ink-gray-5">{{ [b?.branch, b?.company].filter(Boolean).join(" · ") }}</div>
			</div>
		</div>
		<form class="max-w-lg space-y-3" @submit.prevent="save">
			<div class="grid grid-cols-2 gap-3">
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">First name</span>
					<input v-model="p.first_name" autocomplete="given-name" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" @input="dirty = true" />
				</label>
				<label class="block">
					<span class="mb-1 block text-xs font-medium text-ink-gray-6">Last name</span>
					<input v-model="p.last_name" autocomplete="family-name" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" @input="dirty = true" />
				</label>
			</div>
			<label class="block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Mobile number</span>
				<input v-model="p.mobile_no" type="tel" autocomplete="tel" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 text-sm" @input="dirty = true" />
			</label>
			<ErrorNote v-if="error" :text="error" />
			<Button type="submit" variant="solid" :loading="busy" :disabled="!dirty || !p.first_name.trim()">Save</Button>
		</form>
	</SettingsBody>
</template>

<script setup>
import { computed, reactive, ref, watch } from "vue";
import { Avatar, Button, SettingsBody, SettingsHeader, toast } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import { api, errorText } from "@/api";
import { bootNow } from "@/boot";

const emit = defineEmits(["dirty"]);
const b = computed(() => bootNow());
const p = reactive({ first_name: "", last_name: "", mobile_no: "" });
const busy = ref(false);
const error = ref("");
const dirty = ref(false);
watch(dirty, (d) => emit("dirty", d));

(async () => {
	try {
		const u = await api("rx_ui.api.account.get");
		Object.assign(p, { first_name: u.first_name || "", last_name: u.last_name || "", mobile_no: u.mobile_no || "" });
	} catch (e) {
		error.value = errorText(e);
	}
})();

async function save() {
	busy.value = true;
	error.value = "";
	try {
		const r = await api("rx_ui.api.account.save", { ...p });
		if (b.value) b.value.full_name = r.full_name;
		dirty.value = false;
		toast.success("Saved");
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}
</script>
