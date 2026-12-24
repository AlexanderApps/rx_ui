<!-- Settings → Profile: the person's name and mobile number (their own User, through
     rx_ui.api.account), who they're signed in as, their branch and company, and, read-only,
     their staff record's role, other roles and branches (set by a manager in Staff). -->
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
		<template v-if="!loaded && !error">
			<LinesSkeleton look="rows" :rows="3" class="mb-6 max-w-lg" />
			<LinesSkeleton look="form" :rows="2" class="max-w-lg" />
		</template>
		<div v-if="staff" class="mb-6 max-w-lg divide-y divide-outline-gray-1 rounded-6 border border-outline-gray-1">
			<div class="flex items-start gap-3 px-4 py-3">
				<span class="w-24 shrink-0 text-sm text-ink-gray-5">Role</span>
				<span class="text-sm font-medium text-ink-gray-9">{{ staff.role || "None" }}</span>
			</div>
			<div class="flex items-start gap-3 px-4 py-3">
				<span class="w-24 shrink-0 text-sm text-ink-gray-5">Other roles</span>
				<span v-if="staff.other_roles.length" class="flex flex-wrap gap-1">
					<Badge v-for="r in staff.other_roles" :key="r" theme="gray" :label="r" />
				</span>
				<span v-else class="text-sm text-ink-gray-5">None</span>
			</div>
			<div class="flex items-start gap-3 px-4 py-3">
				<span class="w-24 shrink-0 text-sm text-ink-gray-5">Branches</span>
				<span class="text-sm text-ink-gray-9">{{ staff.all_branches ? "Every branch" : staff.branches.join(", ") || "None" }}<span v-if="staff.home_branch" class="text-ink-gray-5"> · home {{ staff.home_branch }}</span></span>
			</div>
			<p class="px-4 py-2.5 text-xs text-ink-gray-5">Your role, other roles and branches are set by a manager in Staff.</p>
		</div>
		<form v-if="loaded || error" class="max-w-lg space-y-3" @submit.prevent="save">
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
import { Avatar, Badge, Button, SettingsBody, SettingsHeader, toast } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import LinesSkeleton from "@/components/skeletons/LinesSkeleton.vue";
import { api, errorText } from "@/api";
import { bootNow } from "@/boot";

const emit = defineEmits(["dirty"]);
const b = computed(() => bootNow());
const p = reactive({ first_name: "", last_name: "", mobile_no: "" });
const busy = ref(false);
const error = ref("");
const dirty = ref(false);
const staff = ref(null);
const loaded = ref(false);
watch(dirty, (d) => emit("dirty", d));

(async () => {
	try {
		const u = await api("rx_ui.api.account.get");
		Object.assign(p, { first_name: u.first_name || "", last_name: u.last_name || "", mobile_no: u.mobile_no || "" });
		staff.value = u.staff;
		loaded.value = true;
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
