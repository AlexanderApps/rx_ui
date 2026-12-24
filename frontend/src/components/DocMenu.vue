<!-- A document's other actions, for those allowed (rx_ui.api.doc_actions): duplicate (opens
     the copy, unsaved), hold / resume, close / re-open, stop, amend, cancel, delete, under a ⋯ button. Each says what it does
     first; cancel, close, hold and stop take an optional reason (kept as a comment). Emits
     done with the result: { deleted } | { new_name, open } | { docstatus, status }. -->
<template>
	<Dropdown v-if="actions?.length" :options="options" align="end">
		<Button variant="ghost" :size="size" icon="lucide-ellipsis" label="More actions" title="More actions" />
	</Dropdown>
	<Dialog v-model:open="open" :title="picked ? `${picked.label} ${name}?` : ''" size="md">
		<template v-if="picked">
			<p class="text-sm text-ink-gray-7">{{ picked.ask }}</p>
			<label v-if="picked.reason" class="mt-3 block">
				<span class="mb-1 block text-xs font-medium text-ink-gray-6">Why (optional, kept on the document)</span>
				<textarea v-model="reason" rows="2" maxlength="500" class="w-full rounded-4 border border-outline-gray-2 bg-surface-base px-2.5 py-1.5 text-sm" />
			</label>
			<ErrorNote v-if="error" :text="error" class="mt-3" />
		</template>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button variant="ghost" @click="open = false">Not now</Button>
				<Button variant="solid" :theme="picked?.tone === 'red' ? 'red' : 'gray'" :loading="busy" @click="go">{{ picked?.label }}</Button>
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { computed, ref } from "vue";
import { useRouter } from "vue-router";
import { Button, Dialog, Dropdown, toast } from "frappe-ui";
import ErrorNote from "@/components/ErrorNote.vue";
import { api, errorText } from "@/api";

const props = defineProps({ doctype: String, name: String, actions: Array, modified: String, size: { type: String, default: "sm" } });
const emit = defineEmits(["done"]);
const router = useRouter();

// written out in full for Tailwind
const ICONS = {
	hold: "lucide-pause",
	resume: "lucide-play",
	close: "lucide-circle-check-big",
	reopen: "lucide-rotate-ccw",
	stop: "lucide-circle-stop",
	amend: "lucide-copy-plus",
	duplicate: "lucide-copy",
	cancel: "lucide-ban",
	delete: "lucide-trash-2",
};
const DONE = { hold: "held", resume: "resumed", close: "closed", reopen: "re-opened", stop: "stopped", amend: "amended", cancel: "cancelled", delete: "deleted" };

const open = ref(false);
const picked = ref(null);
const reason = ref("");
const busy = ref(false);
const error = ref("");

const options = computed(() =>
	(props.actions || []).map((a) => ({
		label: a.label,
		icon: ICONS[a.key] || "lucide-dot",
		theme: a.tone === "red" ? "red" : "gray",
		onClick: () => {
			if (a.to) return router.push(a.to); // Duplicate: the copy opens unsaved, nothing to confirm
			picked.value = a;
			reason.value = "";
			error.value = "";
			open.value = true;
		},
	})),
);

async function go() {
	busy.value = true;
	error.value = "";
	try {
		const r = await api("rx_ui.api.doc_actions.run", { doctype: props.doctype, name: props.name, action: picked.value.key, reason: reason.value, modified: props.modified });
		open.value = false;
		toast.success(r.new_name ? `${r.new_name} made from ${props.name}` : `${props.name} ${DONE[picked.value.key] || "done"}`);
		emit("done", r);
	} catch (e) {
		error.value = errorText(e);
	} finally {
		busy.value = false;
	}
}
</script>
