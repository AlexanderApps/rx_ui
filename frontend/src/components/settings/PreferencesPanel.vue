<!-- Settings → Preferences: the branch new work starts at, the workspace Home and + show
     first, and the theme (the desk's own: changing it here changes it there). -->
<template>
	<SettingsHeader title="Preferences" description="How RxPharm Plus works for you on this computer and in the desk." />
	<SettingsBody>
		<div class="divide-y divide-outline-gray-1">
			<SettingsRow v-if="(b?.branches || []).length > 1" title="Working at" description="New work starts at this branch: its stock, its cost center.">
				<select :value="b.branch" class="h-8 rounded-4 border border-outline-gray-2 bg-surface-base px-2 text-sm" aria-label="Working at" :disabled="busy" @change="branch($event.target.value)">
					<option v-for="br in b.branches" :key="br" :value="br">{{ br }}</option>
				</select>
			</SettingsRow>
			<SettingsRow v-if="workspaces.length > 1" title="Workspace" description="What Home and the + button show first. It follows the screen you open.">
				<div class="flex gap-0.5 rounded-4 bg-surface-gray-2 p-0.5" role="radiogroup" aria-label="Workspace">
					<button
						v-for="w in workspaces"
						:key="w.key"
						role="radio"
						:aria-checked="workspace === w.key"
						class="flex items-center gap-1.5 rounded-3 px-2.5 py-1 text-sm"
						:class="workspace === w.key ? 'bg-surface-base text-ink-gray-9 shadow-sm' : 'text-ink-gray-6'"
						@click="setWorkspace(w.key)"
					>
						<span :class="[icon(w.icon), 'size-4']" />{{ w.label }}
					</button>
				</div>
			</SettingsRow>
			<SettingsRow title="Theme" description="The same as the desk's theme: changing it here changes it there.">
				<div class="flex gap-0.5 rounded-4 bg-surface-gray-2 p-0.5" role="radiogroup" aria-label="Theme">
					<button
						v-for="t in THEMES"
						:key="t.value"
						role="radio"
						:aria-checked="theme === t.value"
						class="flex items-center gap-1.5 rounded-3 px-2.5 py-1 text-sm"
						:class="theme === t.value ? 'bg-surface-base text-ink-gray-9 shadow-sm' : 'text-ink-gray-6'"
						@click="run(() => setTheme(t.value))"
					>
						<span :class="[t.icon, 'size-4']" />{{ t.label }}
					</button>
				</div>
			</SettingsRow>
		</div>
	</SettingsBody>
</template>

<script setup>
import { computed, ref } from "vue";
import { SettingsBody, SettingsHeader, SettingsRow, toast } from "frappe-ui";
import { bootNow, setBranch } from "@/boot";
import { icon } from "@/icons";
import { THEMES, setTheme, theme } from "@/theme";
import { setWorkspace, workspace, workspaces } from "@/workspace";

const b = computed(() => bootNow());
const busy = ref(false);
async function run(fn, done) {
	busy.value = true;
	try {
		await fn();
		if (done) toast.success(done);
	} catch (e) {
		toast.error(e.messages?.[0] || e.message);
	} finally {
		busy.value = false;
	}
}
const branch = (br) => b.value.branch !== br && run(() => setBranch(br), `Working at ${br}`);
</script>
